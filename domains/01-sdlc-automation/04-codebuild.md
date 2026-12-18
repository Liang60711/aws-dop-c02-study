# CodeBuild

> 全託管的建置服務：編譯、跑測試、打包、build Docker image。
> 系列筆記：[01 總覽](01-sdlc-automation.md) → [02 服務比較](02-aws-code-services-comparison.md) → [03 CodeCommit](03-codecommit.md) → **04 CodeBuild** → [05 CodeArtifact](05-codeartifact.md) → [06 CodePipeline](06-codepipeline.md) → [07 CodeDeploy](07-codedeploy.md)

## 1. 基本介紹

| 項目 | 說明 |
|---|---|
| **是什麼** | 用完即丟的建置環境（container 或 VM），依 `buildspec.yml` 執行指令。可以想成 AWS 版的 Azure Pipelines hosted agent |
| **服務等級** | **Regional**：project 建在某個 Region |
| **VPC 內或外** | **預設在 VPC 外**，跑在 AWS 託管的網路，可以直接上網。**也可以設定進你的 VPC**，在 private subnet 建 ENI，用來存取 RDS、內部 API 等資源 |
| **計費方式** | **按建置時間**，單價依 compute type 和規格而定。每月免費 100 分鐘（general1.small）；general1.small 約 $0.005/分鐘 |

### 計費細節

| 模式 | 怎麼算 | 適用 |
|---|---|---|
| **On-demand（EC2 compute）** | 從送出建置算到建置結束，無條件進位到分鐘 | 預設；一般建置 |
| **On-demand（Lambda compute）** | 從送出建置算到建置結束，無條件進位到秒；啟動快 | 15 分鐘內的短小建置，不需要 Docker、VPC、cache |
| **Reserved capacity fleet** | 預先保留機器，**fleet 存在期間持續計費**，不管有沒有在建置 | 建置量大、要求不排隊、要用 macOS 或特定規格 |

容易忽略的額外成本：CloudWatch Logs、S3 artifact 和 cache 的儲存、**進 VPC 後的 NAT / Interface Endpoint 費用**。

```mermaid
flowchart LR
    S["Source<br/>CodeCommit / GitHub / S3"] --> CB
    subgraph CB[CodeBuild 建置環境]
      direction TB
      I[install] --> P[pre_build] --> B[build] --> PB[post_build]
    end
    SM[(Secrets Manager /<br/>Parameter Store)] -. 機密 .-> CB
    CB --> A[(S3 artifact)]
    CB --> E[(ECR image)]
    CB --> R[Test reports]
    CB --> L[CloudWatch Logs / S3 logs]
```

## 2. buildspec.yml

預設放在 **source 根目錄**，檔名 `buildspec.yml`；也可以在 project 指定其他路徑，或直接寫在 project 設定裡。

```yaml
version: 0.2

env:
  variables:              # 一般變數（明文，不要放機密）
    STAGE: prod
  parameter-store:        # 從 SSM Parameter Store 取值
    DB_USER: /myapp/db/user
  secrets-manager:        # 從 Secrets Manager 取值，格式 secret-id:json-key
    DB_PASS: prod/myapp/db:password
  exported-variables:     # 匯出給 CodePipeline 後面的 action 使用
    - IMAGE_TAG

phases:
  install:
    runtime-versions:
      nodejs: 20
    commands:
      - npm ci
  pre_build:
    commands:
      - aws ecr get-login-password | docker login --username AWS --password-stdin $ECR_URI
      - export IMAGE_TAG=$CODEBUILD_RESOLVED_SOURCE_VERSION
  build:
    commands:
      - npm test
      - docker build -t $ECR_URI:$IMAGE_TAG .
  post_build:
    commands:
      - docker push $ECR_URI:$IMAGE_TAG
      - printf '[{"name":"web","imageUri":"%s"}]' $ECR_URI:$IMAGE_TAG > imagedefinitions.json

reports:
  unit-tests:
    files: ['reports/junit.xml']
    file-format: JUNITXML

artifacts:
  files:
    - imagedefinitions.json

cache:
  paths:
    - 'node_modules/**/*'
```

### Phase 順序與失敗時的行為

```mermaid
flowchart LR
    SUB[SUBMITTED] --> Q[QUEUED] --> PR[PROVISIONING] --> DS[DOWNLOAD_SOURCE]
    DS --> IN[INSTALL] --> PRE[PRE_BUILD] --> BU[BUILD] --> POST[POST_BUILD]
    POST --> UP[UPLOAD_ARTIFACTS] --> FIN[FINALIZING] --> C[COMPLETED]
    IN -. 失敗 .-> FIN
    PRE -. 失敗 .-> FIN
    BU -. 失敗仍會執行 .-> POST
```

- **`build` 失敗，`post_build` 仍會執行**：可以用 `CODEBUILD_BUILD_SUCCEEDING`（1 = 成功、0 = 失敗）判斷，例如失敗時就不要 push image。
- **`install` 或 `pre_build` 失敗**：直接跳到結束，不跑後面的 phase。
- 每個 phase 可以加 `finally:` 區塊，不管 `commands` 成功或失敗都會執行，適合做清理。
- `on-failure: ABORT | CONTINUE`：指定該 phase 失敗時要中止還是繼續。

### 環境變數的優先順序（高 → 低）

1. **啟動建置時覆寫**（`start-build --environment-variables-override`，或 CodePipeline action 設定）
2. **Project 設定**的環境變數
3. **buildspec** 的 `env` 區塊

常用內建變數：`CODEBUILD_RESOLVED_SOURCE_VERSION`（commit ID）、`CODEBUILD_BUILD_ID`、`CODEBUILD_SRC_DIR`、`CODEBUILD_WEBHOOK_TRIGGER`。

## 3. 建置環境

| 設定 | 選項 | 考試重點 |
|---|---|---|
| **Compute** | EC2（Linux、ARM、Windows、GPU、macOS）、Lambda | Lambda compute（container 版）啟動快，但**不支援 Docker、privileged mode、cache、VPC、root 權限，最長 15 分鐘**；只適合短小的建置 |
| **Image** | AWS 受管 image（`aws/codebuild/standard:x.0`、Amazon Linux）、**自訂 image（ECR / Docker Hub）** | 需要特殊工具時用自訂 image，放 ECR；跨帳號 ECR 要設 repository policy |
| **Privileged mode** | 開 / 關 | **要在建置中 `docker build` 就要開**（Docker-in-Docker） |
| **Service role** | IAM role | CodeBuild 用這個 role 存取 S3、ECR、Logs、Secrets Manager、KMS |
| **Timeout** | 建置 timeout 5 分鐘到 36 小時（預設 60 分鐘）；排隊 timeout 另外設定 | 建置太久被中止 → 調高 timeout |

## 4. VPC 設定

```mermaid
flowchart LR
    subgraph VPC
      subgraph Private[Private subnet]
        ENI[CodeBuild ENI] --> RDS[(RDS)]
      end
      subgraph Public[Public subnet]
        NAT[NAT Gateway]
      end
      ENI --> NAT
      ENI --> VPCE[Interface Endpoints<br/>logs / ecr / ssm ...]
      ENI --> S3GW[S3 Gateway Endpoint]
    end
    NAT --> NET((Internet<br/>GitHub / npm))
```

- **只有在要存取 VPC 內的資源時才設 VPC**，例如整合測試要連 RDS。設了之後會失去預設的對外網路。
- **一定要用 private subnet ＋ NAT**：放在 public subnet 時 ENI 拿不到 public IP，連不出去。
- 不能上網的環境：開 S3 Gateway Endpoint 和建置會用到的 Interface Endpoint（`logs`、`ecr.api`、`ecr.dkr`、`secretsmanager`、`ssm`、`codeartifact.*` 等）。
- Security group 要允許 CodeBuild 連到目標資源（例如 RDS 的 3306/5432）。

## 5. 加速建置：Cache

| 類型 | 存在哪 | 適合 | 注意 |
|---|---|---|---|
| **S3 cache** | 你的 S3 bucket | 跨不同建置主機都要用的 cache（套件目錄） | 上傳和下載要時間，cache 很大時不一定比較快 |
| **Local cache：`LOCAL_SOURCE_CACHE`** | 建置主機本機 | 大型 Git repo，只抓差異 | **只有同一台主機剛好被重用時才有效**，不保證命中 |
| **Local cache：`LOCAL_DOCKER_LAYER_CACHE`** | 建置主機本機 | Docker image 建置 | 需要 privileged mode |
| **Local cache：`LOCAL_CUSTOM_CACHE`** | 建置主機本機 | buildspec `cache.paths` 指定的目錄 | 同上，不保證命中 |

其他加速方式：選大一點的 compute（單位時間較貴，但總時間縮短）、用 **batch build** 平行執行、把常用工具預先裝進自訂 image。

## 6. 觸發方式與進階功能

| 功能 | 說明 |
|---|---|
| **CodePipeline Build / Test action** | 最常見，由 pipeline 觸發 |
| **Webhook** | GitHub、GitHub Enterprise、Bitbucket、GitLab 的 push / PR 事件直接觸發；用 **filter group** 篩選分支、檔案路徑、事件類型 |
| **EventBridge** | 定時建置（Scheduler / schedule rule），或其他事件觸發 `StartBuild` |
| **Batch build** | `build-list`（平行跑多個建置）、`build-matrix`（多種環境組合）、`build-graph`（有相依順序） |
| **Test reports** | 測試報告：JUnit XML、NUnit、TestNG、Cucumber JSON、Visual Studio TRX；程式碼覆蓋率：JaCoCo、Cobertura、Clover、SimpleCov、lcov |
| **Session Manager 除錯** | buildspec 加 `codebuild-breakpoint`，建置暫停後用 Session Manager 連進去除錯 |
| **GitHub Actions runner** | CodeBuild 可以當 GitHub Actions 的 self-hosted runner |

## 7. 安全性

- **機密不要放 `env.variables`**：會以明文出現在 console 和 API 回應中。改用 `parameter-store` 或 `secrets-manager`，並讓 service role 有讀取和 KMS decrypt 權限。
- **Artifact 加密**：預設用 AWS 受管 KMS key（`aws/s3`）；**跨帳號要改用客戶自管 KMS key**。
- **Logs**：送到 CloudWatch Logs 和/或 S3，可以用 KMS 加密。
- **存取 private Git repo**：用 CodeConnections 或在 Secrets Manager 存 token；`git-credential-helper: yes` 讓建置中的 git 指令使用 CodeCommit 憑證。

## 8. 監控與通知

| 需求 | 做法 |
|---|---|
| 建置失敗通知 | EventBridge：`CodeBuild Build State Change`，`build-status` = `FAILED` → SNS / Chatbot |
| 也可以用 | Notification rules → SNS / AWS Chatbot |
| 建置次數、時間、失敗率 | CloudWatch metrics（`Builds`、`Duration`、`FailedBuilds`、`SucceededBuilds`） |
| 查看建置輸出 | CloudWatch Logs |

EventBridge pattern 範例：

```json
{
  "source": ["aws.codebuild"],
  "detail-type": ["CodeBuild Build State Change"],
  "detail": {
    "build-status": ["FAILED"],
    "project-name": ["my-project"]
  }
}
```

## 9. 考試常見題型

| 題目情境 | 答案 |
|---|---|
| 建置要用資料庫密碼，不能明文 | buildspec `env.secrets-manager` / `env.parameter-store` |
| 建置中要 `docker build` 失敗 | 開 **privileged mode** |
| 建置要連 private subnet 的 RDS 跑整合測試 | Project 設定 **VPC ＋ private subnet ＋ security group** |
| 設了 VPC 後無法下載套件 | private subnet 要有 **NAT Gateway**（或對應的 VPC Endpoint） |
| 每次建置都重新下載相依套件，太慢 | 開 **cache**（S3 或 local） |
| 建置失敗時不要 push image | 在 `post_build` 檢查 `CODEBUILD_BUILD_SUCCEEDING` |
| 需要特殊工具或版本 | 自訂 Docker image 放 **ECR** |
| 要在 CodeBuild console 看測試結果和覆蓋率 | buildspec 的 **`reports`** 區塊 |
| 同一份程式要測多種 runtime / OS | **Batch build：build-matrix** |
| 建置失敗要通知 Slack | EventBridge `CodeBuild Build State Change` → SNS → Chatbot |
| 要把建置產生的值傳給 pipeline 下一個 action | buildspec **`exported-variables`** ＋ CodePipeline variables |
| GitHub PR 建立時自動建置 | CodeBuild **webhook** ＋ filter group（`PULL_REQUEST_CREATED`） |
| 建置量大、要求不排隊 | **Reserved capacity fleet** |
