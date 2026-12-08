# Domain 5：Incident and Event Response 練習題

> 先作答，再展開答案。也可以用 `python tools/quiz.py --domain 5` 刷題。

### Q1
資安政策要求：任何 Security Group 若開放 0.0.0.0/0 的 22 port，必須自動移除該規則，且營運負擔最低。應該怎麼做？

- A. 每天執行腳本檢查所有 Security Group
- B. 啟用 AWS Config managed rule `restricted-ssh`，並設定自動修復使用 SSM Automation runbook `AWS-DisableIncomingSSHOnPort22`
- C. 使用 GuardDuty 偵測並手動處理
- D. 使用 NACL 阻擋所有 22 port 流量

<details><summary>答案</summary>

**答案：B**

Config rule 會在 Security Group 變更時評估，搭配自動修復（remediation）直接執行 SSM Automation runbook，是 AWS 原生、全託管的偵測 + 修復流程。

</details>

### Q2
GuardDuty 偵測到某台 EC2 正在與已知的 C2（command and control）伺服器通訊。資安團隊要求自動隔離該執行個體並保留鑑識證據。最合適的做法是？

- A. 建立 EventBridge rule 比對該類 GuardDuty finding，觸發 Lambda（或 Step Functions）將執行個體換成僅允許鑑識存取的隔離 Security Group，並建立 EBS snapshot
- B. 立即終止執行個體
- C. 設定 GuardDuty 自動刪除執行個體
- D. 每天手動檢查 GuardDuty 主控台

<details><summary>答案</summary>

**答案：A**

GuardDuty findings 會送到 EventBridge，可觸發自動化回應。隔離 Security Group 可切斷網路通訊，EBS snapshot 可保留鑑識證據。B 會毀損證據；GuardDuty 本身不提供刪除執行個體的功能。

</details>

### Q3
AWS 通知某些 EC2 執行個體因底層硬體問題將被排程 retirement。公司希望自動化處理這類事件，例如自動停止再啟動執行個體以遷移到新硬體。最合適的事件來源是？

- A. CloudTrail
- B. AWS Health 事件，透過 EventBridge rule 觸發 SSM Automation 或 Lambda
- C. VPC Flow Logs
- D. AWS Trusted Advisor

<details><summary>答案</summary>

**答案：B**

EC2 排程事件（retirement、maintenance）會以 AWS Health 事件發布到 EventBridge，可直接觸發自動化。CloudTrail 只記錄 API 呼叫。

</details>

### Q4
某 EC2 應用程式使用 CodeDeploy 部署。上一個成功部署的 revision 中，`ApplicationStop` 腳本有錯誤（引用了已不存在的路徑），導致之後每次部署都在 `ApplicationStop` 生命週期事件失敗。新版本的腳本已修正。最快的解決方式是？

- A. 重新安裝 CodeDeploy agent
- B. 建立部署時使用 `--ignore-application-stop-failures` 選項
- C. 將 deployment type 改為 blue/green
- D. 刪除 appspec.yml 的 `hooks` 區段

<details><summary>答案</summary>

**答案：B**

`ApplicationStop`（以及 `BeforeBlockTraffic`、`AfterBlockTraffic`）執行的是**上一個成功部署** revision 的腳本，所以在新版本修正腳本沒有用。使用 `--ignore-application-stop-failures` 讓這次部署略過該事件的失敗，部署成功後，下次就會使用已修正的腳本。A、C 無法改變執行舊腳本的行為；D 會移除所有部署邏輯。

> 注意：執行個體在第一次部署前還沒有 AppSpec 檔，所以**第一次部署不會執行 `ApplicationStop`**。

</details>

### Q5
Lambda 函式以非同步方式由 S3 事件觸發。在所有重試都失敗後，團隊希望保留失敗的事件與錯誤資訊，並送到 SQS 以便後續重新處理。最合適的設定是？

- A. 在 Lambda 設定 on-failure destination 為 SQS queue
- B. 將 Lambda timeout 設為 15 分鐘
- C. 啟用 S3 Versioning
- D. 增加 Lambda 的 reserved concurrency

<details><summary>答案</summary>

**答案：A**

非同步呼叫在重試用盡後，on-failure destination 會送出包含原始事件、錯誤與回應的完整紀錄（比 DLQ 多了錯誤資訊）。B、D 無法保留失敗的事件。

</details>

### Q6
公司希望建立正式的事故處理流程：高嚴重度 CloudWatch alarm 觸發時，自動建立事故、依輪值表呼叫 on-call 工程師、若 15 分鐘內未回應則升級給主管，並提供 runbook 與事後分析。最合適的服務是？

- A. Amazon SNS 寄送 email
- B. AWS Systems Manager Incident Manager
- C. AWS Trusted Advisor
- D. Amazon Inspector

<details><summary>答案</summary>

**答案：B**

Incident Manager 提供 response plan、on-call schedule、escalation plan、runbook（SSM Automation）與 post-incident analysis，可由 CloudWatch alarm 或 EventBridge 事件自動建立事故。

> 更新：AWS Systems Manager Incident Manager 自 2025/11/7 起進入 maintenance，不再開放新客戶使用（既有客戶可繼續使用）。考題仍可能出現，但實務上新專案需評估替代方案。

</details>

### Q7
ECS Fargate 服務部署在 private subnet，新的 task 一直處於啟動失敗狀態，`stoppedReason` 顯示 `CannotPullContainerError`。VPC 沒有 NAT Gateway。如何修正？（選兩項）

- A. 為 VPC 建立 `ecr.api` 與 `ecr.dkr` interface endpoints
- B. 為 VPC 建立 S3 gateway endpoint
- C. 增加 task 的記憶體
- D. 將 task role 加上 `AmazonS3FullAccess`
- E. 將服務改為 EC2 launch type

<details><summary>答案</summary>

**答案：A, B**

從 ECR 拉 image 時，private subnet 需能存取 ECR API、Docker registry endpoint，以及存放 image layer 的 S3，因此需要 `ecr.api`、`ecr.dkr` interface endpoints 與 S3 gateway endpoint（若使用 awslogs 也需要 `logs` endpoint）。拉 image 使用的是 task **execution** role，而非 task role。

</details>

### Q8
CloudFormation stack 更新失敗後，在回滾時又失敗，狀態停在 `UPDATE_ROLLBACK_FAILED`。原因是某個資源已在 stack 外被手動刪除。應該怎麼處理？

- A. 刪除整個 stack 重建
- B. 執行 `ContinueUpdateRollback`，必要時以 `--resources-to-skip` 略過無法回滾的資源
- C. 等待 24 小時後自動恢復
- D. 開立支援案件請 AWS 修改 stack 狀態

<details><summary>答案</summary>

**答案：B**

`ContinueUpdateRollback` 可讓 stack 從 `UPDATE_ROLLBACK_FAILED` 繼續回滾；若資源無法回到原狀態，可略過該資源，讓 stack 回到 `UPDATE_ROLLBACK_COMPLETE` 後再修正範本。

</details>
