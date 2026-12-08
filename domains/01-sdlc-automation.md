# Domain 1：SDLC Automation（22%）

> 權重最高的領域。核心是 **CodePipeline + CodeBuild + CodeDeploy** 三件套，以及各種部署策略與跨帳號設計。

## 1. 核心服務

### CodePipeline
- Stage → Action（Source / Build / Test / Deploy / Approval / Invoke）。
- **Manual approval action**：可搭配 SNS 通知審核者。
- **跨帳號部署**：
  - Artifact bucket 必須使用 **客戶自管 KMS 金鑰（CMK）**，預設 `aws/s3` 金鑰無法跨帳號共用。
  - 目標帳號建立 **cross-account IAM role**，pipeline 的 action 以 `roleArn` assume。
  - Artifact bucket policy 與 KMS key policy 都要允許目標帳號。
- **跨區域**：每個 action 所在區域都需要一個 artifact store。
- 觸發方式：EventBridge 事件（建議）、Webhook、Polling（舊式）。V2 pipeline 支援 git tag / branch / file path 篩選觸發。

### CodeBuild
- `buildspec.yml` phases：`install` → `pre_build` → `build` → `post_build`；另有 `reports`、`artifacts`、`cache`。
- **機密**：`env.parameter-store` / `env.secrets-manager`，不要寫在明文 `variables`。
- **VPC 存取**：設定 VPC、private subnet、Security Group；需要對外連線時，subnet 要走 NAT Gateway。
- **Cache**：S3 cache 或 local cache（Docker layer / source / custom），用來加速建置。
- **Test reports**：支援 JUnit、Cucumber 等格式，並顯示 code coverage。

### CodeDeploy
| 平台 | 部署類型 | 重點 |
|---|---|---|
| EC2 / On-prem | In-place、Blue/Green | 需要 CodeDeploy agent；`appspec.yml` hooks |
| Lambda | Canary、Linear、All-at-once | 以 alias 切流量；`BeforeAllowTraffic` / `AfterAllowTraffic` hooks |
| ECS | Blue/Green（Canary / Linear / All-at-once） | 需要 ALB/NLB + **兩個 target group**、production listener（可選 test listener） |

- **EC2 in-place hooks 順序**：`ApplicationStop` → `DownloadBundle` → `BeforeInstall` → `Install` → `AfterInstall` → `ApplicationStart` → `ValidateService`（掛在 LB 後方時另有 `BeforeBlockTraffic`/`AfterBlockTraffic`/`BeforeAllowTraffic`/`AfterAllowTraffic`）。
- **自動回滾**：deployment group 設定「deployment 失敗時」或「CloudWatch alarm 觸發時」自動回滾。
- **Deployment config**：`CodeDeployDefault.OneAtATime`、`HalfAtATime`、`AllAtOnce`，或自訂 minimum healthy hosts。
- ECS 現在也提供原生 blue/green 部署（不必經過 CodeDeploy），作答時以題目描述的工具為準。

### CodeArtifact
- 套件代理/快取（npm、PyPI、Maven、NuGet……）。
- **Upstream repository** + **external connection** 連到公開 registry。
- 無網際網路的 VPC：使用 `codeartifact.api`、`codeartifact.repositories` 與 S3 gateway 的 **VPC endpoints**。

### 其他
- **Amazon ECR**：image scanning（basic / enhanced 搭配 Inspector）、lifecycle policy、跨區域/跨帳號 replication。
- **AWS SAM / CDK**：SAM 的 `DeploymentPreference` 會在背後建立 CodeDeploy 的 Lambda canary/linear 部署。
- **Elastic Beanstalk 部署策略**：All at once、Rolling、Rolling with additional batch、Immutable、Traffic splitting、Blue/Green（swap CNAME）。

## 2. 部署策略速查

### In-place 與 Replacement：兩大類部署方式

所有部署策略可以先分成兩大類，差別在於**新版本跑在原本的機器上，還是新的機器上**。

| 類別 | 做法 | 包含的策略 | 失敗時 |
|---|---|---|---|
| **In-place（原地更新）** | 在**原本的機器**上停掉舊版、安裝並啟動新版 | All-at-once、Rolling | 機器已被改動，要重新部署舊版才能回滾 |
| **Replacement（替換）** | **開新的機器 / task** 跑新版，確認後再關掉舊的 | Rolling with additional batch、Immutable、Blue/Green（含 Canary / Linear） | 舊的機器沒動過，丟掉新的或把流量切回即可 |

- In-place 依「一次換幾台」再細分：全部一起換 = **All-at-once**（會停機）；一次換一部分 = **Rolling**（不停機，但容量暫時下降）。
- **Canary / Linear 不是獨立策略**，而是 Blue/Green 的**流量切換方式**：一次切 100% = All-at-once（例如 `ECSAllAtOnce`，不停機）；先切一小部分 = Canary；每隔固定時間切等量 = Linear。
- 注意兩種「All-at-once」意思不同：In-place 的 All-at-once **會停機**；Blue/Green 裡的 `ECSAllAtOnce` / `LambdaAllAtOnce` 只是一次切換全部流量，**不停機**。

**CodeDeploy 部署到 EC2** 時，第一步就要選 In-place 或 Blue/Green；選 In-place 再用 deployment config 決定一次換幾台：

| deployment config | 意思 | 對應的策略 |
|---|---|---|
| `CodeDeployDefault.AllAtOnce` | 所有執行個體同時更新 | All-at-once |
| `CodeDeployDefault.HalfAtATime` | 一次更新一半 | Rolling |
| `CodeDeployDefault.OneAtATime` | 一次更新一台 | Rolling |

**為什麼容器（ECS）沒有 In-place**：task 啟動後內容就固定，換版本只能用新 image 啟動新 task 再關掉舊的。因此：
- **CodeDeploy → ECS 只能用 Blue/Green**（可搭配 Canary / Linear / AllAtOnce 切流量）。
- ECS 本身的 **Rolling update** 雖然叫 Rolling，實際是一批批啟動新 task、關閉舊 task，本質上屬於 Replacement。
- **CodeDeploy → Lambda** 也沒有 In-place，靠 alias 權重在兩個版本間切換流量。

**考試判斷**
- 「在**現有執行個體**上部署」「**不能增加**執行個體 / 成本」→ In-place（All-at-once 或 Rolling）
- 「部署失敗**不能影響現有執行個體**」「要能**快速回滾**」→ Replacement（Immutable 或 Blue/Green）

### 各策略比較

| 策略 | 類別 | 停機 | 回滾速度 | 成本 | 關鍵字 |
|---|---|---|---|---|---|
| All-at-once | In-place | 有 | 慢（需重新部署） | 低 | 最快完成、可接受停機 |
| Rolling | In-place | 無（容量下降） | 慢 | 低 | 不增加成本 |
| Rolling with additional batch | Replacement（部分） | 無（維持容量） | 慢 | 中 | 維持滿載容量 |
| Immutable | Replacement | 無 | 快（終止新 ASG） | 高 | 新機器、失敗不影響現有機器 |
| Blue/Green | Replacement | 無 | 最快（切回） | 最高 | 立即回滾、零停機 |
| Canary / Linear | Replacement（Blue/Green 的流量切換方式） | 無 | 快 | 中 | 小比例流量驗證 |

## 3. 考試關鍵字 → 答案

- 「部署失敗時自動回滾 + 依 CloudWatch alarm」→ CodeDeploy deployment group 啟用 alarm-based automatic rollback
- 「Lambda 先導 10% 流量 5 分鐘」→ `LambdaCanary10Percent5Minutes`
- 「跨帳號 pipeline 失敗：AccessDenied 於 artifact」→ 檢查 KMS CMK + key policy + bucket policy
- 「Build 需要連私有 RDS」→ CodeBuild VPC 設定
- 「Build 中使用密碼」→ buildspec `secrets-manager` / `parameter-store`
- 「部署前需要人工核准並通知」→ Manual approval action + SNS

## 4. 動手實作

- **Lab 1-1**：建立 CodePipeline（GitHub/CodeCommit → CodeBuild → S3），在 buildspec 用 `parameter-store` 讀取參數。
- **Lab 1-2**：CodeBuild 產出 JUnit test report 並啟用 S3 cache，比較建置時間。
- **Lab 1-3**：用 SAM 部署 Lambda，設定 `Canary10Percent5Minutes` + CloudWatch alarm 回滾，故意部署錯誤版本觀察回滾。
- **Lab 1-4**：ECS Fargate + CodeDeploy blue/green（兩個 target group + test listener），觀察流量切換。
