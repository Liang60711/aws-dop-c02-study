# Domain 2：Configuration Management and IaC 練習題

> 先作答，再展開答案。也可以用 `python tools/quiz.py --domain 2` 刷題。

### Q1
公司使用 AWS Organizations。資安團隊要求所有在 `Workloads` OU 下的帳號都必須部署一組 IAM role 與 Config rule，且未來新加入此 OU 的帳號也要自動部署。營運負擔最低的做法是？

- A. 在每個帳號手動建立 CloudFormation stack
- B. 使用 CloudFormation StackSets（service-managed permissions）以 `Workloads` OU 為目標，並啟用 automatic deployment
- C. 使用 StackSets（self-managed permissions），每次新增帳號時更新 stack instances
- D. 建立 EventBridge rule 監聽 `CreateAccount`，觸發 Lambda 部署 CloudFormation

<details><summary>答案</summary>

**答案：B**

Service-managed StackSets 整合 Organizations，可以 OU 為部署目標，啟用 automatic deployment 後，帳號加入 OU 時就會自動部署、移出時可自動刪除。C 需要手動維護；D 需自建邏輯。

</details>

### Q2
CloudFormation 範本建立 EC2 執行個體，UserData 會安裝並設定應用程式，耗時約 10 分鐘。目前 stack 在 EC2 啟動後立即顯示 `CREATE_COMPLETE`，但後續依賴資源因應用程式尚未就緒而失敗。應該怎麼做？

- A. 在後續資源加上 `DependsOn` 指向 EC2 執行個體
- B. 在 EC2 資源加上 `CreationPolicy`（ResourceSignal, Timeout PT15M），並在 UserData 最後執行 `cfn-signal`
- C. 在 UserData 最後加上 `sleep 600`
- D. 將 stack 拆成兩個，手動在 10 分鐘後建立第二個

<details><summary>答案</summary>

**答案：B**

`CreationPolicy` 讓 CloudFormation 等待指定數量的成功訊號（`cfn-signal`）才將資源標為 `CREATE_COMPLETE`，逾時或收到失敗訊號就會回滾。A 的 `DependsOn` 只等資源建立完成，不等應用程式就緒。

</details>

### Q3
一個 CloudFormation stack 管理 RDS 資料庫。團隊擔心有人刪除 stack，或是更新某些屬性導致資料庫被替換而遺失資料。要同時防範這兩種情況，應該怎麼設定 RDS 資源？（選兩項）

- A. `DeletionPolicy: Snapshot`
- B. `UpdateReplacePolicy: Snapshot`
- C. `CreationPolicy`
- D. `DependsOn`
- E. `UpdatePolicy: AutoScalingRollingUpdate`

<details><summary>答案</summary>

**答案：A, B**

`DeletionPolicy` 處理資源被從 stack 中移除或 stack 被刪除的情況；`UpdateReplacePolicy` 處理 update 造成資源**替換**時舊資源的去留。兩者都設為 `Snapshot` 就能保留最終快照。C、E 與資料保留無關。

</details>

### Q4
公司有 500 台 EC2（Linux 與 Windows）以及 50 台在地端資料中心的伺服器，要求統一每月在週六凌晨自動安裝安全性更新，並能查看合規狀態。最合適的方案是？

- A. 每台機器設定 cron job / 工作排程器執行 OS 更新
- B. 使用 SSM Patch Manager，地端伺服器透過 Hybrid Activations 註冊為 managed node，設定 patch baseline、patch group 與 Maintenance Window
- C. 使用 Lambda 每月 SSH 到每台機器執行更新
- D. 每月以新 AMI 重建所有機器，包含地端伺服器

<details><summary>答案</summary>

**答案：B**

Patch Manager 支援 EC2 與地端（透過 Hybrid Activations）的 Linux 和 Windows，以 patch baseline 定義核可的修補，以 Maintenance Window 排程，並在 Compliance 中呈現狀態。D 不適用於地端伺服器。

</details>

### Q5
資安政策禁止 EC2 開放 SSH（22 port），也禁止使用 bastion host，但維運人員仍需互動式 shell 存取，且所有操作都必須被記錄。最合適的方式是？

- A. 使用 EC2 Instance Connect，並開放 22 port 給公司 IP
- B. 使用 SSM Session Manager，將 session log 送到 S3 與 CloudWatch Logs，並以 IAM 控制誰能開啟 session
- C. 在 EC2 上安裝 VNC 伺服器
- D. 使用 Run Command 執行每一條指令

<details><summary>答案</summary>

**答案：B**

Session Manager 不需要開放任何 inbound port 也不需要 bastion，透過 IAM 控制存取，並可將完整 session 記錄送到 S3 / CloudWatch Logs，CloudTrail 也會記錄 `StartSession`。D 不是互動式 shell。

</details>

### Q6
團隊希望持續偵測 CloudFormation 管理的資源是否被手動修改（drift），並在發生時通知，且營運負擔最低。應該怎麼做？

- A. 每天由工程師手動在主控台執行 drift detection
- B. 啟用 AWS Config managed rule `cloudformation-stack-drift-detection-check`，搭配 EventBridge 將不合規事件送到 SNS
- C. 使用 CloudTrail 比對所有 API 呼叫
- D. 每天重新部署所有 stack

<details><summary>答案</summary>

**答案：B**

此 Config managed rule 會定期對 stack 執行 drift detection，並將結果作為合規狀態，透過 EventBridge 可在不合規時發送通知，屬全託管的方案。

</details>

### Q7
公司希望讓各產品團隊自行部署「經資安核可」的標準架構（例如 VPC + ECS 範本），但團隊成員本身不應具有建立 IAM role 或 VPC 的權限。最合適的服務是？

- A. 將 CloudFormation 範本放在 S3，給團隊 `AdministratorAccess` 部署
- B. AWS Service Catalog，以 portfolio 發佈產品並設定 launch constraint 指定部署用的 IAM role
- C. AWS CodePipeline，讓團隊各自建立 pipeline
- D. AWS Config conformance pack

<details><summary>答案</summary>

**答案：B**

Service Catalog 的 launch constraint 讓產品以指定的 IAM role 部署，終端使用者只需要 Service Catalog 的權限，不需要底層資源權限，符合自助服務 + 治理的需求。

</details>

### Q8
公司要大量建立新 AWS 帳號，每個帳號都需要符合公司的安全基線（集中化 CloudTrail、Config、SSO 存取、guardrails），且團隊已經習慣以 Terraform 與 GitOps 管理基礎設施。最合適的方案是？

- A. 使用 AWS Control Tower，搭配 Account Factory for Terraform (AFT) 以 Git 管理帳號請求與客製化
- B. 撰寫腳本呼叫 Organizations `CreateAccount` API，再手動設定基線
- C. 每個帳號都手動在主控台設定
- D. 使用 AWS Service Catalog 部署 EC2 範本

<details><summary>答案</summary>

**答案：A**

Control Tower 提供 landing zone（log archive、audit 帳號、guardrails/controls、IAM Identity Center），AFT 則以 Terraform + Git pipeline 的方式處理帳號請求與帳號客製化，符合團隊既有的 GitOps 流程。

</details>
