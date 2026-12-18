# Domain 1：SDLC Automation（22%）

> 權重最高的領域。核心是 **CodePipeline + CodeBuild + CodeDeploy** 三件套，以及各種部署策略與跨帳號設計。

## 1. 筆記地圖

```mermaid
flowchart LR
    CC[03 CodeCommit<br/>原始碼] --> CP
    subgraph CP[06 CodePipeline 串起整條流程]
      direction LR
      S[Source] --> B[Build<br/>04 CodeBuild] --> D[Deploy<br/>07 CodeDeploy 等]
    end
    CA[05 CodeArtifact<br/>套件庫] -. 建置時安裝套件 .-> B
```

| 檔案 | 內容 |
|---|---|
| **01 總覽**（本檔） | 筆記地圖、其他相關服務、**部署策略**（跨服務）、考試關鍵字、動手實作 |
| [02 服務比較](02-aws-code-services-comparison.md) | 五個 Code 服務**橫向比較**：地區等級、VPC 位置、從 private subnet 連線的成本、計費、部署目標、與 Azure DevOps 的差異 |
| [03 CodeCommit](03-codecommit.md) | 驗證方式（HTTPS / SSH / GRC）、權限控管、approval rule、事件與通知 |
| [04 CodeBuild](04-codebuild.md) | buildspec、phase 順序、環境變數與機密、VPC、cache、batch build、test reports |
| [05 CodeArtifact](05-codeartifact.md) | domain / repo / upstream、auth token、跨帳號、package origin controls |
| [06 CodePipeline](06-codepipeline.md) | stage / action、觸發方式、執行模式、**跨帳號與跨區部署**、CloudFormation action、V2 功能 |
| [07 CodeDeploy](07-codedeploy.md) | deployment config、**appspec hooks 順序**、回滾、agent、Auto Scaling 整合 |

每個服務檔的第 1 節都是「基本介紹」：是什麼、Regional / Global、在 VPC 內或外、計費方式。

### 其他相關服務（沒有獨立檔案）

- **Amazon ECR**：image scanning（basic / enhanced 搭配 Inspector）、lifecycle policy、跨區域 / 跨帳號 replication。
- **AWS SAM / CDK**：SAM 的 `AutoPublishAlias` ＋ `DeploymentPreference` 會在背後建立 CodeDeploy 的 Lambda canary / linear 部署。
- **Elastic Beanstalk 部署策略**：All at once、Rolling、Rolling with additional batch、Immutable、Traffic splitting、Blue/Green（swap CNAME），細節見下一節。
- **CodeConnections**（舊名 CodeStar Connections）：連接 GitHub、GitLab、Bitbucket 等外部 source。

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

### 各策略的進行方式（EC2 / ECS）

**All-at-once**
- **EC2**：CodeDeploy In-place 搭配 `CodeDeployDefault.AllAtOnce`，或 Elastic Beanstalk 的 All at once。所有機器**同時**停掉舊版、安裝新版、再啟動，過程中服務中斷。
- **ECS**：沒有這個選項。效果最接近的是 Rolling update 設 `minimumHealthyPercent = 0`：先停掉所有舊 task，再啟動新 task，過程中服務中斷。

**Rolling**
- **EC2**：CodeDeploy In-place 搭配 `OneAtATime` / `HalfAtATime`，或 EB 的 Rolling。每批機器先從 Target Group 移除，等既有連線排空後更新，通過健康檢查再加回；接著處理下一批。機器總數不變，所以更新期間容量會下降。
- **ECS**：ECS 預設的 Rolling update（deployment controller = `ECS`）。依 `minimumHealthyPercent` / `maximumPercent` 一批批啟動新 task、加入 Target Group，再關閉舊 task。可開啟 **deployment circuit breaker**，失敗時自動回滾。

**Rolling with additional batch**
- **EC2**：EB 專有。先**多開一批**新版機器，再對原有機器做 Rolling，全部完成後終止多開的那批，所以更新期間容量維持不變。
- **ECS**：沒有獨立選項，用 Rolling update 設 `minimumHealthyPercent = 100`、`maximumPercent > 100`（例如 200）即可達到相同效果：先啟動新 task，再關閉舊 task，容量不會下降。

**Immutable**
- **EC2**：EB 的 Immutable。建立**臨時 ASG**，先開 1 台新版機器驗證，再開出與現有數量相同的新機器，掛在同一個 Load Balancer 後面；全部健康後移入原 ASG，終止舊機器並刪除臨時 ASG。同類做法還有 CloudFormation `AutoScalingReplacingUpdate`（建新 ASG 取代舊的）和 ASG **Instance Refresh**。
- **ECS**：沒有獨立選項。task 本來就是不可變的，每次部署一定會啟動新 task，所以 Rolling 和 Blue/Green 本身就符合 Immutable 的精神。

**Blue/Green**
- **EC2**：
  - CodeDeploy Blue/Green：複製原本的 ASG，建立一組新機器（green）並安裝新版；Load Balancer 把流量從舊機器（blue）轉到新機器，等待設定的時間後終止舊機器。
  - EB：clone 出一個新環境並部署新版，再用 **Swap environment URLs** 交換兩個環境的 CNAME。
- **ECS**：CodeDeploy Blue/Green（deployment controller = `CODE_DEPLOY`）。在 green Target Group 啟動新的 **task set**，可先透過 test listener 驗證；接著 production listener 切到 green，等待後終止原本的 task set。ECS 也有原生的 Blue/Green（不經過 CodeDeploy），可用 lifecycle hook 在各階段插入驗證。

**Canary / Linear**
- **EC2**：CodeDeploy 的 EC2 Blue/Green **不支援**依百分比切流量（Canary / Linear 只適用 Lambda 與 ECS）。EC2 要做到依比例切流量，可用 EB 的 **Traffic splitting**、ALB 的 **weighted target group**，或 Route 53 的 weighted routing。
- **ECS**：屬於 Blue/Green 的流量切換方式。CodeDeploy 用 `ECSCanary10Percent5Minutes`（先切 10%，5 分鐘後切剩下的 90%）或 `ECSLinear10PercentEvery1Minutes`（每分鐘多切 10%）；ECS 原生部署也支援 Canary / Linear。可搭配 CloudWatch alarm，觸發時自動切回。

## 3. 考試關鍵字 → 答案

> 這裡只列最常見的幾題，各服務完整的題型整理在 03～07 每個檔案的最後一節。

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
