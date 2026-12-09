# Domain 6：Security and Compliance（17%）

> 重點：**IAM 權限評估邏輯**、**多帳號安全治理**（SCP、Security Hub、GuardDuty delegated admin）、**機密與加密管理**。

## 1. IAM 進階

- **權限評估**：明確 Deny > SCP / RCP > permissions boundary > session policy > identity policy / resource policy。
- **Permissions boundary**：限制使用者或角色「最多能有的權限」；常見用法是讓開發者可以自行建立角色，但新角色必須附上 boundary。
- **SCP**：限制成員帳號（含 root）能做的事，**不授予權限**；不影響 management account。
- **RCP（Resource Control Policy）**：從資源端限制可存取的主體（例如禁止組織外部存取 S3）。
- **ABAC**：以 tag 控制權限（`aws:PrincipalTag`、`aws:ResourceTag`）。
- **IAM Identity Center**：多帳號 SSO、permission sets。
- **IAM Access Analyzer**：找出對外共享的資源、驗證 policy、依 CloudTrail 產生最小權限 policy、未使用權限分析。
- 常用 condition keys：`aws:SourceIp`、`aws:SourceVpce`、`aws:PrincipalOrgID`、`aws:RequestedRegion`、`aws:MultiFactorAuthPresent`。

## 2. 偵測與彙整

| 服務 | 用途 |
|---|---|
| **GuardDuty** | 威脅偵測（CloudTrail、VPC Flow Logs、DNS、EKS、S3、Runtime、Malware Protection） |
| **Security Hub** | 彙整各服務 findings + 安全標準檢查（FSBP、CIS）；跨區域 aggregation |
| **Inspector** | EC2、ECR image、Lambda 的弱點掃描 |
| **Macie** | S3 中的敏感資料（PII）探索 |
| **Detective** | 調查與關聯分析 |
| **AWS Config** | 資源設定合規、conformance packs |
| **Audit Manager** | 稽核證據收集 |

> 多帳號情境下，這些服務都支援 **Organizations delegated administrator**，並可對新帳號自動啟用。

## 3. 資料保護

- **KMS**：CMK（customer managed）可設 key policy、grants、自動輪替；跨帳號使用需同時設定 key policy 與對方帳號的 IAM policy；multi-Region keys。
- **Secrets Manager**：自動輪替（Lambda），可跨區域複寫；適合 DB 密碼。
- **Parameter Store**：SecureString（KMS 加密），不支援內建自動輪替。
- **ACM**：TLS 憑證，自動續約（DNS 驗證）。
- **EBS encryption by default**：依區域啟用，新建立的 volume 自動加密。
- **S3**：Block Public Access（帳號 / bucket 層級）、預設加密（SSE-S3 / SSE-KMS / DSSE-KMS）、bucket policy 強制 `aws:SecureTransport`、Object Lock。

## 4. 網路安全

- Security Group（stateful）vs NACL（stateless）。
- **AWS WAF**：搭配 ALB、CloudFront、API Gateway；managed rules、rate-based rules。
- **AWS Shield Advanced**：DDoS 防護與 DRT 支援。
- **AWS Firewall Manager**：跨帳號集中管理 WAF、SG、Network Firewall、Shield policy。
- **AWS Network Firewall**：VPC 層級的有狀態防火牆。
- **VPC endpoints**：gateway（S3、DynamoDB）、interface（PrivateLink）；endpoint policy。

## 5. 稽核與合規

- **Organization CloudTrail** + 集中 S3 bucket（log archive 帳號）+ log file validation + S3 Object Lock。
- 用 **SCP** 禁止關閉 CloudTrail、GuardDuty、Config，或離開組織。
- **AWS Artifact**：下載 AWS 的合規報告（SOC、ISO）。

## 6. 考試關鍵字 → 答案

- 「禁止任何成員帳號停用 CloudTrail」→ SCP deny `cloudtrail:StopLogging` / `DeleteTrail`
- 「開發者能自建角色但不能提權」→ Permissions boundary
- 「DB 密碼自動輪替」→ Secrets Manager rotation
- 「集中檢視所有帳號的安全發現」→ Security Hub（delegated admin + cross-region aggregation）
- 「掃描容器映像弱點」→ ECR enhanced scanning（Inspector）
- 「找出 S3 中的 PII」→ Macie
- 「確保所有新的 EBS volume 都加密」→ EBS encryption by default（+ Config rule `encrypted-volumes` 偵測）
- 「只允許組織內帳號存取 S3 bucket」→ bucket policy `aws:PrincipalOrgID`（或 RCP）

## 7. 動手實作

- **Lab 6-1**：建立一個附帶 permissions boundary 的「開發者」角色，驗證它建立的新角色無法超出 boundary。
- **Lab 6-2**：在 Organizations 設定 Security Hub + GuardDuty 的 delegated admin，並寫一條 SCP 禁止停用 GuardDuty。
