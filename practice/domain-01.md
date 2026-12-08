# Domain 1：SDLC Automation 練習題

> 先作答，再展開答案。也可以用 `python tools/quiz.py --domain 1` 刷題。

### Q1
一家公司使用 CodeDeploy 將應用程式部署到 Auto Scaling group 中的 EC2 執行個體。新版本上線後，若應用程式的 5xx 錯誤率超過門檻，必須在**最少人工介入**的情況下自動回到前一版。應該怎麼做？

- A. 建立 EventBridge rule 監聽 CloudWatch alarm，觸發 Lambda 呼叫 `CreateDeployment` 部署上一個 revision
- B. 在 CodeDeploy deployment group 加入 5xx 的 CloudWatch alarm，並啟用「alarm 門檻達到時自動回滾」
- C. 在 appspec.yml 的 `ValidateService` hook 中加入檢查 5xx 的腳本，失敗時 exit 1
- D. 設定 Auto Scaling group 的 health check type 為 ELB

<details><summary>答案</summary>

**答案：B**

CodeDeploy deployment group 原生支援關聯 CloudWatch alarm，並在 alarm 進入 ALARM 狀態時停止部署並自動回滾，人工介入最少。A 可行但需要自建邏輯；C 只在部署當下檢查一次，無法涵蓋部署完成後的持續監控；D 只會替換不健康的執行個體，不會回滾版本。

</details>

### Q2
團隊使用 AWS SAM 部署 Lambda 函式，希望新版本先接收 10% 流量，觀察 5 分鐘無異常後再切換 100% 流量，並在切換前執行整合測試。最適合的設定是？

- A. 在 SAM 範本設定 `DeploymentPreference.Type: Linear10PercentEvery1Minute`，並使用 `PostTraffic` hook
- B. 使用 API Gateway canary release 設定 10% 流量
- C. 在 SAM 範本設定 `DeploymentPreference.Type: Canary10Percent5Minutes`，並設定 `PreTraffic` hook 執行整合測試
- D. 建立兩個 Lambda alias，用 Route 53 weighted routing 分配 10% 流量

<details><summary>答案</summary>

**答案：C**

`Canary10Percent5Minutes` 會先將 10% 流量導到新版本，5 分鐘後切換剩餘 90%。`PreTraffic` hook 在任何流量導入前執行，適合整合測試。A 是每分鐘增加 10% 的線性部署，與需求不符；B 作用在 API stage 層級而非 Lambda 版本；D 的 Route 53 無法直接對 Lambda alias 做權重路由。

</details>

### Q3
公司在 Tools 帳號建立 CodePipeline，要部署 CloudFormation stack 到 Production 帳號。Deploy 階段失敗，錯誤訊息顯示 Production 帳號的角色無法讀取 artifact。artifact bucket 使用預設的 SSE-KMS 金鑰（`aws/s3`）。應該怎麼修正？（選兩項）

- A. 將 artifact bucket 改用客戶自管的 KMS 金鑰，並在 key policy 中授權 Production 帳號
- B. 在 Production 帳號建立同名的 S3 bucket
- C. 在 artifact bucket policy 中允許 Production 帳號的 cross-account role 存取
- D. 將 pipeline 的 service role 加上 `AdministratorAccess`
- E. 關閉 artifact bucket 的加密

<details><summary>答案</summary>

**答案：A, C**

AWS 受管金鑰（`aws/s3`）的 key policy 無法修改，所以無法跨帳號使用；必須改用客戶自管金鑰並在 key policy 中授權目標帳號。同時 S3 bucket policy 也要允許目標帳號的角色讀取。E 不可行，CodePipeline artifact store 一定會加密；B、D 無法解決跨帳號存取問題。

</details>

### Q4
CodeBuild 專案需要在建置期間對位於 private subnet 的 RDS 執行整合測試，並且還需要從網際網路下載套件。應該如何設定？

- A. 將 RDS 改為 publicly accessible
- B. 為 CodeBuild 專案設定 VPC、private subnet 與 Security Group，private subnet 的路由表指向 NAT Gateway，並允許 RDS SG 接受 CodeBuild SG 的連線
- C. 為 CodeBuild 專案設定 VPC 與 public subnet，並讓 CodeBuild 取得 public IP
- D. 在 RDS 前方建立 VPC endpoint 讓 CodeBuild 存取

<details><summary>答案</summary>

**答案：B**

在 VPC 中執行的 CodeBuild 不會被分配 public IP，即使放在 public subnet 也無法連到網際網路，因此必須使用 private subnet + NAT Gateway；CodeBuild 位於同一 VPC 後即可直接連線 RDS。D 的 VPC endpoint 是用來存取 AWS 服務 API，不是資料庫連線；A 則違反安全最佳實務。

</details>

### Q5
開發團隊在 `buildspec.yml` 中以 `env.variables` 明文寫入第三方 API 金鑰。資安團隊要求金鑰必須加密存放，並在 CodeBuild 主控台與日誌中不可見，且**改動最少**。應該怎麼做？

- A. 將金鑰存在 S3 加密物件中，於 `pre_build` 下載
- B. 將金鑰存在 Secrets Manager，於 buildspec 的 `env.secrets-manager` 參照，並授權 CodeBuild service role 讀取
- C. 將金鑰寫入 Docker image 中
- D. 將金鑰以環境變數形式設定在 CodeBuild 專案上（類型 Plaintext）

<details><summary>答案</summary>

**答案：B**

`env.secrets-manager`（或 `env.parameter-store` 搭配 SecureString）會在建置時解析機密，值不會以明文出現在專案設定中，CodeBuild 也會遮蔽日誌中的值。只需修改 buildspec 並調整 IAM 權限，改動最少。

</details>

### Q6
團隊要將 ECS Fargate 服務改為使用 CodeDeploy 進行 blue/green 部署。下列哪些是必要條件？（選兩項）

- A. 使用 Application Load Balancer 或 Network Load Balancer，並建立兩個 target group
- B. 服務的 deployment controller 設為 `CODE_DEPLOY`
- C. 每個 task 都必須安裝 CodeDeploy agent
- D. 必須使用 Classic Load Balancer
- E. 必須使用 EC2 launch type

<details><summary>答案</summary>

**答案：A, B**

ECS 的 CodeDeploy blue/green 部署需要 ALB 或 NLB 及兩個 target group（blue/green），且 ECS service 的 deployment controller 必須是 `CODE_DEPLOY`。ECS 平台不需要 CodeDeploy agent，Fargate 與 EC2 launch type 都支援，CLB 不支援。

> 更新：2025 年 7 月起，ECS 也提供**內建**的 blue/green（之後加入 linear、canary）部署，deployment controller 維持 `ECS` 即可，不需要 CodeDeploy，並支援 lifecycle hooks（Lambda）、bake time 與快速回滾，可搭配 ALB、NLB 或 Service Connect。本題情境明確指定使用 CodeDeploy，所以答案仍是 A、B。

</details>

### Q7
公司的建置環境位於沒有網際網路連線的 VPC 中，但需要安裝 npm 公開套件，且資安要求快取套件以避免上游套件被刪除時影響建置。最適合的做法是？

- A. 在 VPC 中自建 Nexus 於 EC2，並開放網際網路
- B. 建立 CodeArtifact repository，設定 upstream repository 與連到 npmjs 的 external connection，並在 VPC 建立 CodeArtifact 與 S3 的 VPC endpoints
- C. 將所有套件預先打包進 CodeBuild 自訂 image
- D. 將 `node_modules` 存放於 S3，建置時下載

<details><summary>答案</summary>

**答案：B**

CodeArtifact 透過 external connection 從 npmjs 拉取並快取套件，套件一旦被拉取就會保留在 repository 中。VPC 內透過 `codeartifact.api`、`codeartifact.repositories` interface endpoints 與 S3 gateway endpoint 存取，無需網際網路，也是託管方案中營運負擔最低的。

</details>

### Q8
發布到 Production 前，需要由 QA 主管核准，且核准請求必須主動通知 QA 主管並附上測試環境 URL。最簡單的做法是？

- A. 在 CodePipeline 的 Production deploy 前加入 Manual approval action，設定 SNS topic 與 review URL
- B. 在 CodeBuild 中加入 `sleep` 等待 QA 主管手動停止建置
- C. 使用 Step Functions 實作核准流程，再由 Lambda 觸發 pipeline
- D. 將 Production 部署拆成獨立 pipeline，QA 主管手動執行

<details><summary>答案</summary>

**答案：A**

CodePipeline 的 Manual approval action 原生支援 SNS 通知與 `ExternalEntityLink`（review URL），核准後 pipeline 才繼續，是最簡單且符合需求的做法。

</details>
