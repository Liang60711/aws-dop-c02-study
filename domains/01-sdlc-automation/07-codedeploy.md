# CodeDeploy

> 自動化部署服務：把新版本部署到 EC2、地端主機、Lambda、ECS，並控制流量切換和回滾。
> 系列筆記：[01 總覽](01-sdlc-automation.md) → [02 服務比較](02-aws-code-services-comparison.md) → [03 CodeCommit](03-codecommit.md) → [04 CodeBuild](04-codebuild.md) → [05 CodeArtifact](05-codeartifact.md) → [06 CodePipeline](06-codepipeline.md) → **07 CodeDeploy**

## 1. 基本介紹

| 項目 | 說明 |
|---|---|
| **是什麼** | 部署引擎：決定**部署到哪些目標、一次部署多少、流量怎麼切、失敗怎麼回滾**。可以想成 Azure Pipelines 的 deployment group / environment ＋ 部署策略 |
| **支援平台** | **EC2 / 地端主機**（需要 agent）、**Lambda**、**ECS** |
| **服務等級** | **Regional**：application 和 deployment group 建在某個 Region，只能部署到同一個 Region 的資源 |
| **VPC 內或外** | 服務本身在 **VPC 外**。EC2 / 地端主機上的 **agent 主動往外連** CodeDeploy 和 S3，所以 private subnet 需要 NAT 或 Endpoint（`codedeploy`、`codedeploy-commands-secure` ＋ S3 Gateway）。Lambda / ECS 部署沒有 agent，不需要 |
| **計費方式** | **部署到 EC2、Lambda、ECS 完全免費**；部署到**地端主機**每台每次 $0.02。只付底層資源（EC2、S3 等）的費用 |

```mermaid
flowchart LR
    subgraph CD[CodeDeploy]
      APP[Application] --> DG[Deployment group<br/>目標 ＋ 設定]
      DG --> CFG[Deployment config<br/>一次部署多少 / 流量怎麼切]
    end
    REV[(Revision<br/>S3 zip / GitHub /<br/>appspec)] --> CD
    DG --> EC2[EC2 / 地端<br/>agent 拉取]
    DG --> LAM[Lambda<br/>alias 切流量]
    DG --> ECS[ECS<br/>target group 切流量]
    CW[CloudWatch alarm] -. 觸發回滾 .-> DG
```

## 2. 核心元件

| 元件 | 說明 |
|---|---|
| **Application** | 容器，指定平台（EC2/On-premises、Lambda、ECS） |
| **Deployment group** | 部署目標和設定：EC2 用 **tag** 或 **Auto Scaling group** 選機器；ECS 指定 service 和 load balancer；另外設定 service role、deployment config、alarm、回滾、觸發通知 |
| **Deployment configuration** | 一次部署多少台，或流量切換的方式 |
| **Revision** | 要部署的內容：EC2 是 **S3 上的 zip（或 GitHub）** ＋ `appspec.yml`；Lambda / ECS 主要就是 `appspec` |
| **Service role** | CodeDeploy 用來操作 EC2、ASG、ELB、ECS、Lambda 的 IAM role |
| **Instance profile** | EC2 上的 role，讓 **agent 能從 S3 下載 revision** |

## 3. 部署類型與 Deployment config

> In-place、Rolling、Immutable、Blue/Green 等策略的觀念和比較（含 Elastic Beanstalk、ECS），見 [01 總覽的部署策略速查](01-sdlc-automation.md#2-部署策略速查)。

### EC2 / 地端

| 類型 | 做法 |
|---|---|
| **In-place** | 在原本的機器上停舊版、裝新版。可以搭配 LB，部署時先把機器移出 LB |
| **Blue/Green**（只限 EC2） | 建一批新機器（**複製 ASG** 或手動指定）→ 部署 → LB 切到新機器 → 舊機器**等一段時間後終止**（預設 1 小時）或保留 |

| Deployment config | 意思 |
|---|---|
| `CodeDeployDefault.AllAtOnce` | 一次全部部署（最快，可能停機） |
| `CodeDeployDefault.HalfAtATime` | 一次部署一半 |
| `CodeDeployDefault.OneAtATime` | 一次一台（最慢、最安全） |
| 自訂 | 指定 **minimum healthy hosts**（台數或百分比） |

### Lambda 和 ECS（都是 Blue/Green 流量切換）

| 方式 | Lambda 範例 | ECS 範例 | 行為 |
|---|---|---|---|
| **Canary** | `LambdaCanary10Percent5Minutes` | `ECSCanary10Percent5Minutes` | 先切 10%，等 5 分鐘沒問題，再切剩下 90% |
| **Linear** | `LambdaLinear10PercentEvery1Minute` | `ECSLinear10PercentEvery1Minutes` | 每 1 分鐘多切 10%，10 次切完 |
| **All-at-once** | `LambdaAllAtOnce` | `ECSAllAtOnce` | 一次切 100%（**不停機**，只是沒有漸進） |

```mermaid
flowchart LR
    subgraph Canary
      C1[v1 90% / v2 10%] -- 等 5 分鐘 --> C2[v2 100%]
    end
    subgraph Linear
      L1[v2 10%] --> L2[v2 20%] --> L3[...] --> L4[v2 100%]
    end
```

- **Lambda**：透過 **alias** 的加權路由切流量，例如 `live` alias 90% 指向 v1、10% 指向 v2。
- **ECS**：需要 **ALB / NLB ＋ 兩個 target group（blue / green）＋ production listener**，可選 test listener 先對新版做測試。
- **SAM**：在 template 寫 `AutoPublishAlias` ＋ `DeploymentPreference`，背後自動建立 CodeDeploy 的 Lambda canary / linear 部署。
- ECS 現在也有**原生 blue/green**（不經過 CodeDeploy），題目寫哪個工具就以哪個為準。

## 4. appspec 與 Lifecycle hooks（考試最愛考順序）

### EC2 / 地端：`appspec.yml`

```yaml
version: 0.0
os: linux
files:
  - source: /
    destination: /var/www/myapp
hooks:
  ApplicationStop:
    - location: scripts/stop.sh
      timeout: 60
  BeforeInstall:
    - location: scripts/install_deps.sh
  AfterInstall:
    - location: scripts/config.sh
  ApplicationStart:
    - location: scripts/start.sh
  ValidateService:
    - location: scripts/health_check.sh
```

```mermaid
flowchart TB
    subgraph LB1[有 LB 時：先移出]
      BBT[BeforeBlockTraffic] --> BT[BlockTraffic*] --> ABT[AfterBlockTraffic]
    end
    subgraph Main[部署主流程]
      AS[ApplicationStop] --> DB[DownloadBundle*] --> BI[BeforeInstall] --> IN[Install*] --> AI[AfterInstall] --> AST[ApplicationStart] --> VS[ValidateService]
    end
    subgraph LB2[有 LB 時：再加回]
      BAT[BeforeAllowTraffic] --> AT[AllowTraffic*] --> AAT[AfterAllowTraffic]
    end
    LB1 --> Main --> LB2
```

標 `*` 的是 CodeDeploy 自己執行的步驟，**不能掛腳本**。

| 重點 | 說明 |
|---|---|
| **`ApplicationStop` 跑的是上一版的腳本** | 用的是**目前已部署的舊 revision** 裡的腳本。舊版腳本壞掉會導致部署失敗 → 部署時設 **`--ignore-application-stop-failures`** |
| **`ValidateService`** | 最後驗證，腳本回傳非 0 → 部署失敗 → 可觸發回滾 |
| **第一次部署** | 沒有舊版，所以不會執行 `ApplicationStop` |

### Lambda：`appspec.yml`

```yaml
version: 0.0
Resources:
  - myFunction:
      Type: AWS::Lambda::Function
      Properties:
        Name: my-function
        Alias: live
        CurrentVersion: "1"
        TargetVersion: "2"
Hooks:
  - BeforeAllowTraffic: "PreTrafficCheckFn"   # 切流量前驗證
  - AfterAllowTraffic: "PostTrafficCheckFn"   # 切完後驗證
```

Hook 是 **Lambda function**，執行完要呼叫 `PutLifecycleEventHookExecutionStatus` 回報成功或失敗。

### ECS hooks 順序

`BeforeInstall` → `Install*` → `AfterInstall` → `AllowTestTraffic*` → **`AfterAllowTestTraffic`**（用 test listener 測新版）→ `BeforeAllowTraffic` → `AllowTraffic*` → `AfterAllowTraffic`

## 5. 回滾（Rollback）

| 觸發方式 | 設定 |
|---|---|
| **部署失敗時** | Deployment group 勾選 *Roll back when a deployment fails* |
| **CloudWatch alarm 觸發時** | Deployment group 關聯 alarm（例如 5xx 錯誤率、Lambda Errors），勾選 *Roll back when alarm thresholds are met* |
| **手動** | 停止部署，或重新部署上一個 revision |

- **回滾 = 用上一個成功的 revision 建立一個新的部署**（會有新的 deployment ID），不是「還原」。
- EC2 in-place 回滾時，機器上的檔案可能有殘留；若新版新增了舊版沒有的檔案，要注意 `file_exists_behavior`（`DISALLOW` / `OVERWRITE` / `RETAIN`）。
- Lambda / ECS 回滾很快：直接把流量切回舊版。

## 6. EC2 Agent 與 Auto Scaling

### Agent

- EC2 / 地端主機要安裝 **CodeDeploy agent**（可以用 **SSM Distributor / State Manager** 自動安裝和更新）。
- Agent 用 **instance profile**（地端用 IAM user 或 IAM role session）存取 CodeDeploy 和 S3。
- 地端主機註冊：`register-on-premises-instance`，並加上 tag 讓 deployment group 選到。
- 除錯 log：
  - Agent log：`/var/log/aws/codedeploy-agent/codedeploy-agent.log`
  - 腳本輸出：`/opt/codedeploy-agent/deployment-root/deployment-logs/codedeploy-agent-deployments.log`

### 和 Auto Scaling group 整合

```mermaid
sequenceDiagram
    participant ASG as Auto Scaling group
    participant CD as CodeDeploy
    participant EC2 as 新的 EC2
    ASG->>EC2: Scale out 啟動新機器
    ASG->>CD: Lifecycle hook 通知（機器停在 Pending:Wait）
    CD->>EC2: 部署「最後一次成功的 revision」
    EC2-->>CD: 部署成功
    CD->>ASG: 完成 lifecycle hook，機器進入 InService
```

- CodeDeploy 會在 ASG 上建立 **lifecycle hook**，新機器啟動時自動部署**最後一次成功的 revision**。
- **部署期間剛好 scale out**：新機器拿到的是舊版 → CodeDeploy 會在部署結束後**自動再部署一次**給這些機器；也可以在部署期間**暫停 ASG 的 scaling**。
- EC2 Blue/Green 可以選擇**複製原本的 ASG** 建立 green 環境。

## 7. 監控與通知

| 需求 | 做法 |
|---|---|
| 部署成功 / 失敗通知 | EventBridge：`CodeDeploy Deployment State-change Notification`；或 deployment group 的 **trigger → SNS** |
| 單台機器部署狀態 | EventBridge：`CodeDeploy Instance State-change Notification` |
| 部署後指標變差自動回滾 | Deployment group 關聯 **CloudWatch alarm** |
| 查看哪個 hook 失敗 | Console 的部署事件頁面 ＋ 機器上的 agent log |

## 8. 考試常見題型

| 題目情境 | 答案 |
|---|---|
| 部署後錯誤率上升要自動回復 | Deployment group 關聯 **CloudWatch alarm** ＋ 開啟 alarm 回滾 |
| Lambda 先導 10% 流量觀察 5 分鐘 | `LambdaCanary10Percent5Minutes` |
| 每分鐘增加 10% 流量 | **Linear** config |
| ECS blue/green 需要哪些資源 | ALB / NLB ＋ **兩個 target group** ＋ production listener（可選 test listener） |
| 用 SAM 做 Lambda 漸進部署 | `AutoPublishAlias` ＋ `DeploymentPreference` |
| 切流量前先跑測試 | Lambda：`BeforeAllowTraffic` hook；ECS：`AfterAllowTestTraffic`（test listener） |
| 部署一直失敗在 `ApplicationStop` | 舊版的停止腳本壞掉 → `--ignore-application-stop-failures` |
| 部署卡在進行中，最後 timeout | Agent 沒裝、沒啟動，或連不到 CodeDeploy / **S3**（private subnet 缺 NAT 或 Endpoint；instance profile 沒 S3 權限） |
| 部署期間 scale out 的機器跑舊版 | CodeDeploy 會自動補部署；或部署時**暫停 ASG scaling** |
| 部署時至少要有 75% 機器可用 | 自訂 deployment config：**minimum healthy hosts 75%** |
| 部署到 EC2 要省錢 | CodeDeploy 部署到 EC2 **免費**，只有地端主機收費 |
| 零停機、能快速回滾的 EC2 部署 | **Blue/Green**（搭配 LB） |
| 大量 EC2 要安裝和更新 agent | **SSM**（Distributor ＋ State Manager） |
| 部署失敗要找原因 | 機器上的 `codedeploy-agent.log` 和 deployment logs |
