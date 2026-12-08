# Domain 6：Security and Compliance 練習題

> 先作答，再展開答案。也可以用 `python tools/quiz.py --domain 6` 刷題。

### Q1
公司使用 AWS Organizations，要求任何成員帳號（包含其 root user 與管理員）都不能停用或刪除 CloudTrail。最有效的做法是？

- A. 在每個帳號的 IAM 管理員角色加上 Deny policy
- B. 建立 SCP 拒絕 `cloudtrail:StopLogging`、`cloudtrail:DeleteTrail`、`cloudtrail:UpdateTrail`，並附加到 root 或相關 OU
- C. 啟用 CloudTrail log file validation
- D. 使用 AWS Config 偵測 CloudTrail 是否被停用

<details><summary>答案</summary>

**答案：B**

SCP 會限制成員帳號中所有主體（包含 root user）的最大權限，是唯一能「預防」帳號管理員自行停用的機制。A 可被帳號管理員自行移除；C 只驗證完整性；D 屬偵測而非預防。

</details>

### Q2
平台團隊想讓開發者能自行為 Lambda 建立 IAM role，但不能讓開發者透過建立高權限角色來提權。最合適的做法是？

- A. 給開發者 `IAMFullAccess`
- B. 建立 permissions boundary，並在開發者的 policy 中以 condition `iam:PermissionsBoundary` 要求所有新建角色必須附加該 boundary
- C. 由平台團隊代為建立所有角色
- D. 使用 SCP 禁止 `iam:CreateRole`

<details><summary>答案</summary>

**答案：B**

Permissions boundary 限制角色最多能擁有的權限。搭配條件要求新角色必須附上 boundary（並禁止修改或移除 boundary），開發者就能自助建立角色而無法提權。C 營運負擔大；D 完全禁止，不符需求。

</details>

### Q3
應用程式使用 RDS MySQL，資安要求資料庫密碼每 30 天自動輪替，且應用程式不需修改設定檔。最合適的方案是？

- A. 將密碼存放在 Parameter Store SecureString，每 30 天手動更新
- B. 將密碼存放在 Secrets Manager 並啟用自動輪替，應用程式在執行時呼叫 `GetSecretValue` 取得密碼
- C. 將密碼寫在環境變數
- D. 使用 KMS 加密密碼並存放在 S3

<details><summary>答案</summary>

**答案：B**

Secrets Manager 對 RDS 提供原生的自動輪替（Lambda 輪替函式），應用程式在執行時取得最新密碼即可。Parameter Store 沒有內建輪替功能。

</details>

### Q4
公司有 50 個帳號、使用多個區域。資安團隊想在單一位置檢視所有帳號與區域的 GuardDuty、Inspector、Macie 發現，以及 CIS / AWS Foundational Security Best Practices 標準的合規狀態。最合適的方案是？

- A. 在每個帳號登入主控台查看
- B. 在 Security 帳號將 Security Hub 設為 Organizations delegated administrator，啟用 cross-region aggregation 並自動啟用新帳號
- C. 將所有 findings 匯出到 S3 再用 Athena 查詢
- D. 使用 AWS Trusted Advisor

<details><summary>答案</summary>

**答案：B**

Security Hub 原生彙整 GuardDuty、Inspector、Macie 等服務的 findings，並執行安全標準檢查；搭配 delegated admin 與 cross-region aggregation，即可在一個帳號、一個區域檢視全組織的安全狀態。

</details>

### Q5
DevOps 團隊希望在映像推送到 Amazon ECR 時自動掃描作業系統與程式語言套件的弱點，並在映像持續存放期間，若有新的 CVE 公布也能重新評估。最合適的設定是？

- A. 啟用 ECR basic scanning 的 scan on push
- B. 啟用 ECR enhanced scanning（由 Amazon Inspector 提供）並設定 continuous scanning
- C. 在 CodeBuild 中安裝開源掃描工具
- D. 使用 Amazon Macie 掃描 ECR

<details><summary>答案</summary>

**答案：B**

Enhanced scanning 由 Inspector 提供，涵蓋 OS 與程式語言套件，並支援 continuous scanning，在新 CVE 公布時自動重新評估。Basic scanning 只在推送時或手動觸發時掃描，且僅涵蓋 OS 套件。Macie 用於 S3 敏感資料。

</details>

### Q6
法遵要求找出公司所有 S3 bucket 中是否存放了信用卡號、身分證號等個人資料，並持續監控。最合適的服務是？

- A. Amazon GuardDuty
- B. Amazon Macie
- C. AWS Config
- D. Amazon Inspector

<details><summary>答案</summary>

**答案：B**

Macie 使用 managed data identifiers 與自訂規則探索 S3 中的敏感資料（PII、金融資料），並可透過 automated sensitive data discovery 持續評估。

</details>

### Q7
公司希望確保某個區域中**所有新建立**的 EBS volume 都自動加密，即使開發者忘記指定也一樣。最簡單的做法是？

- A. 在該區域啟用 EBS encryption by default
- B. 建立 Config rule `encrypted-volumes`
- C. 建立 Lambda 監聽 `CreateVolume` 事件，刪除未加密的 volume
- D. 要求所有開發者在 CloudFormation 範本中設定 `Encrypted: true`

<details><summary>答案</summary>

**答案：A**

EBS encryption by default 為帳號層級、依區域的設定，啟用後所有新建 volume 與 snapshot 複本都會自動加密。B 只能偵測；C 屬事後補救且具破壞性；D 依賴人工。

</details>

### Q8
一個 S3 bucket 存放共用的建置產出物，必須只允許公司 AWS Organization 內的帳號存取，且未來新增帳號時不需要修改 policy。最合適的做法是？

- A. 在 bucket policy 中逐一列出所有帳號 ID
- B. 在 bucket policy 中使用 `aws:PrincipalOrgID` 條件，只允許組織 ID 內的主體存取
- C. 將 bucket 設為公開但使用不容易猜到的名稱
- D. 對每個帳號建立 presigned URL

<details><summary>答案</summary>

**答案：B**

`aws:PrincipalOrgID` 條件會比對請求者所屬的組織 ID，新帳號加入組織後自動符合條件，不需修改 policy。

</details>
