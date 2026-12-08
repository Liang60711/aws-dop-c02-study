# Domain 2：Configuration Management and IaC（17%）

> 重點：**CloudFormation 進階功能**、**StackSets 多帳號部署**、**Systems Manager** 全家桶、**Organizations / Control Tower** 帳號治理。

## 1. CloudFormation 進階

| 功能 | 用途 |
|---|---|
| `DeletionPolicy` | 刪除 stack 時保留資源：`Retain`、`Snapshot`（RDS/EBS 等）、`Delete` |
| `UpdateReplacePolicy` | 更新造成資源**替換**時，保留舊資源或留下 snapshot |
| Stack policy | 防止特定資源在 stack update 時被修改或替換 |
| Termination protection | 防止整個 stack 被刪除 |
| `CreationPolicy` + `cfn-signal` | 等 EC2 完成初始化（UserData）後才標記 CREATE_COMPLETE |
| `WaitCondition` | 等待外部訊號（較舊，建議用 CreationPolicy） |
| `UpdatePolicy` | ASG 滾動更新（`AutoScalingRollingUpdate`）或替換（`AutoScalingReplacingUpdate`） |
| `cfn-init` / `cfn-hup` | 依 `AWS::CloudFormation::Init` metadata 安裝與設定；`cfn-hup` 偵測 metadata 變更後重跑 |
| Change sets | 執行前預覽變更 |
| Drift detection | 偵測手動變更；持續監控可用 AWS Config 規則 `cloudformation-stack-drift-detection-check` |
| Custom resources | Lambda-backed，處理 CFN 原生不支援的邏輯 |
| Cross-stack reference | `Outputs.Export` + `Fn::ImportValue`（被引用時無法刪除或修改 export） |
| Dynamic references | `{{resolve:ssm:...}}`、`{{resolve:secretsmanager:...}}` |
| Macros / Transforms | `AWS::Serverless`（SAM）、`AWS::Include` |
| Modules / Nested stacks | 重用元件 |
| CloudFormation Hooks / Guard | 部署前的合規檢查（policy-as-code） |

### StackSets
- **Self-managed permissions**：自行建立 `AWSCloudFormationStackSetAdministrationRole` / `ExecutionRole`。
- **Service-managed permissions**：整合 Organizations，可對 **OU** 部署，並啟用 **automatic deployment**（新帳號加入 OU 時自動部署）。
- 可設定 delegated administrator、並行度（max concurrent）與容錯（failure tolerance）。

## 2. Systems Manager（SSM）

| 功能 | 用途 |
|---|---|
| Run Command | 不需 SSH，批次執行指令 |
| Session Manager | 無 bastion、無開 port 的 shell；session log 送到 S3 / CloudWatch Logs |
| Patch Manager | Patch baseline + patch group + Maintenance Window |
| State Manager | 持續維持期望狀態（association） |
| Automation | Runbook（`AWS-*` 或自訂），常作為 Config remediation 的執行者 |
| Parameter Store | 設定參數；Standard / Advanced（parameter policies 如 expiration） |
| Inventory / Compliance | 軟體清單與合規狀態 |
| Hybrid Activations | 將 on-prem 伺服器納管（`mi-` 開頭的 managed instance） |
| Distributor | 發佈軟體套件 |

> EC2 要被 SSM 管理需要：SSM Agent、instance profile 含 `AmazonSSMManagedInstanceCore`、能連到 SSM endpoint（網際網路或 VPC endpoints：`ssm`、`ssmmessages`、`ec2messages`）。

## 3. 多帳號治理

- **AWS Organizations**：OU、SCP、consolidated billing、delegated administrator。
- **AWS Control Tower**：Landing zone、Account Factory、guardrails（現稱 controls：preventive = SCP、detective = Config、proactive = CFN Hooks）。
- **Account Factory for Terraform (AFT)**：以 Terraform GitOps 方式開帳號並做客製化。
- **Customizations for Control Tower (CfCT)**：以 CloudFormation + SCP 客製化帳號基線。
- **AWS Service Catalog**：提供核可過的產品（CFN 範本）給使用者自助部署，搭配 launch constraint 限制權限。

## 4. 其他

- **AWS AppConfig**：功能旗標、動態設定，具驗證器與漸進式部署及自動回滾。
- **AWS OpsWorks** 已停止服務，若題目選項出現，通常不是正解。
- **AWS CDK**：`cdk synth` 產生 CFN；`cdk diff`；Construct L1/L2/L3。

## 5. 考試關鍵字 → 答案

- 「新帳號加入 OU 時自動部署基線資源」→ StackSets（service-managed）+ automatic deployment
- 「EC2 軟體裝好後才算建立完成」→ CreationPolicy + cfn-signal
- 「刪 stack 時保留 DB」→ `DeletionPolicy: Retain/Snapshot`
- 「更新導致資源替換時保留資料」→ `UpdateReplacePolicy`
- 「混合環境統一打 patch」→ SSM Patch Manager + Hybrid Activations + Maintenance Window
- 「不開 22 port 存取 EC2 並稽核」→ Session Manager + 日誌送 S3/CloudWatch
- 「讓開發者自助部署核可過的架構，但不給 IAM 權限」→ Service Catalog + launch constraint

## 6. 動手實作

- **Lab 2-1**：寫一個含 `CreationPolicy`、`cfn-init`、`DeletionPolicy: Snapshot` 的 EC2 + RDS 範本；手動改 SG 後跑 drift detection。
- **Lab 2-2**：在 Organizations 用 service-managed StackSet 對某個 OU 部署一條 Config rule，再新增帳號觀察自動部署。
- **Lab 2-3**：設定 Patch Manager（patch baseline + maintenance window），並用 Session Manager 連線、把 log 送到 S3。
