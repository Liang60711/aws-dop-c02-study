# CodePipeline

> CI/CD 的指揮中心：把 source、build、test、deploy、approval 串成一條自動化流程。
> 系列筆記：[01 總覽](01-sdlc-automation.md) → [02 服務比較](02-aws-code-services-comparison.md) → [03 CodeCommit](03-codecommit.md) → [04 CodeBuild](04-codebuild.md) → [05 CodeArtifact](05-codeartifact.md) → **06 CodePipeline** → [07 CodeDeploy](07-codedeploy.md)

## 1. 基本介紹

| 項目 | 說明 |
|---|---|
| **是什麼** | 工作流程編排服務，本身不編譯也不部署，而是**呼叫其他服務**（CodeBuild、CodeDeploy、CloudFormation、ECS…）完成每一步。可以想成 Azure Pipelines 的 stages / jobs 編排 |
| **服務等級** | **Regional**：pipeline 建在某個 Region，**但 action 可以跑在其他 Region**（跨區部署），每個 Region 需要一個 artifact bucket |
| **VPC 內或外** | **VPC 外**，而且**不能放進 VPC**。Pipeline 只是呼叫 AWS API；需要碰 VPC 內資源時，交給 CodeBuild（進 VPC）或 CodeDeploy agent |
| **計費方式** | 依 pipeline 類型不同：**V1 按條數**（每條活躍 pipeline $1/月，每月 1 條免費）；**V2 按 action 執行分鐘數**（$0.002/分鐘，每月 100 分鐘免費） |

- **活躍 pipeline（V1）**：存在超過 30 天、且當月有新的程式碼變更執行過的 pipeline。新建的前 30 天不收費。
- **V2 執行分鐘數**：每個 action 的執行時間加總（**manual approval 和 custom action 不計**）。官方範例：5 個 action × 每個 2 分鐘 × 10 次執行 = 100 分鐘。
- **選哪一種**：執行很頻繁、每次跑很久的 pipeline → V1 可能較便宜；不常執行的 → V2 較便宜。新功能都只在 V2，**新 pipeline 預設就是 V2**。
- 額外成本：S3 artifact 儲存、KMS 請求、跨 Region 的資料傳輸，以及被呼叫的服務本身（CodeBuild 分鐘數等）。

## 2. 結構：Pipeline → Stage → Action

```mermaid
flowchart LR
    subgraph S1[Stage: Source]
      A1[CodeCommit / GitHub<br/>/ S3 / ECR]
    end
    subgraph S2[Stage: Build]
      A2[CodeBuild]
    end
    subgraph S3[Stage: Staging]
      A3[Deploy: CloudFormation] --> A4[Test: CodeBuild<br/>整合測試]
    end
    subgraph S4[Stage: Approval]
      A5[Manual approval<br/>SNS 通知]
    end
    subgraph S5[Stage: Prod]
      A6[Deploy: CodeDeploy / ECS]
    end
    S1 -- SourceArtifact --> S2 -- BuildArtifact --> S3 --> S4 --> S5
```

| 概念 | 說明 |
|---|---|
| **Stage** | 依序執行；**同一時間一個 stage 只會跑一個 execution**（在 SUPERSEDED / QUEUED 模式下） |
| **Action** | Stage 內的工作。**`runOrder` 相同就平行執行**，數字不同就依序執行 |
| **Artifact** | Action 之間傳遞的 zip 檔，**一律放在 artifact store（S3 bucket）**。上一步的 output artifact 是下一步的 input artifact |
| **Transition** | Stage 之間的連接，可以手動 **disable** 讓 pipeline 停在某個 stage 之前 |

### Action 類型

| 類型 | 常見 provider |
|---|---|
| **Source** | CodeCommit、S3、ECR、**CodeConnections**（GitHub、GitLab、Bitbucket） |
| **Build** | CodeBuild、Jenkins |
| **Test** | CodeBuild、Device Farm、第三方工具 |
| **Deploy** | CodeDeploy、CloudFormation（含 StackSets）、ECS、ECS（Blue/Green）、Elastic Beanstalk、S3、EKS、Service Catalog、AppConfig |
| **Approval** | Manual approval |
| **Invoke** | Lambda、Step Functions |
| **Compute** | **Commands action**（V2）：不用建 CodeBuild project，直接在 action 裡寫 shell 指令 |

## 3. 觸發方式

```mermaid
flowchart LR
    CC[CodeCommit push] -- EventBridge rule --> P[CodePipeline]
    S3[S3 上傳物件] -- "EventBridge<br/>(CloudTrail 或 S3 事件通知)" --> P
    ECR[ECR push image] -- EventBridge rule --> P
    GH[GitHub / GitLab / Bitbucket] -- "CodeConnections<br/>(webhook)" --> P
    M[手動 Release change] --> P
```

| Source | 建議的偵測方式 | 注意 |
|---|---|---|
| **CodeCommit** | EventBridge rule（`referenceUpdated`） | 舊的 polling 已不建議 |
| **S3** | EventBridge ＋ **CloudTrail trail 記錄 S3 data event**；或在 bucket 開 EventBridge 通知（CLI 設定） | **Bucket 必須開 versioning**；console 建立時會自動建 CloudTrail trail |
| **ECR** | EventBridge rule（image push） | 指定 repo 和 tag |
| **GitHub 等** | **CodeConnections** | 舊的 GitHub OAuth（V1 action）已不建議 |

- **V2 觸發篩選**（只限 CodeConnections source）：依 **branch、Git tag、PR 事件、檔案路徑**決定要不要觸發。例如只有 `src/` 有變動才跑、只有打 `v*` tag 才部署。

## 4. 執行模式（Execution mode）

| 模式 | 行為 | 版本 | 適用 |
|---|---|---|---|
| **SUPERSEDED**（預設） | 新的 execution 可以**取代**還在等待的舊 execution；跑到一半的不會被中斷，但舊的會在下一個 stage 前被丟掉 | V1 / V2 | 只在乎部署最新版 |
| **QUEUED** | 依序排隊，**每一個都會跑完** | V2 | 每個 commit 都要部署、要保留順序 |
| **PARALLEL** | 每個 execution 各跑各的，互不等待 | V2 | 每個 feature branch 各自的測試環境；**不支援 stage rollback** |

## 5. 跨帳號、跨 Region 部署（考試重點）

```mermaid
flowchart LR
    subgraph Tools["工具帳號（pipeline 所在）"]
      P[CodePipeline]
      B[(Artifact bucket<br/>bucket policy 允許 Prod 帳號)]
      K[自管 KMS key<br/>key policy 允許 Prod 帳號]
      P --> B
      B -.加密.- K
    end
    subgraph Prod[Prod 帳號]
      R[Cross-account role<br/>trust policy 信任工具帳號]
      CFN[CloudFormation<br/>deployment role]
    end
    P -- "action 設 roleArn，assume" --> R
    R -- 讀 artifact、解密 --> B
    R --> CFN
```

**跨帳號 checklist**：
1. Artifact bucket 用**客戶自管 KMS key**：預設的 `aws/s3` key 無法跨帳號共用。
2. **KMS key policy** 允許目標帳號使用（`kms:Decrypt` 等）。
3. **Artifact bucket policy** 允許目標帳號的 role 讀取。
4. 目標帳號建立 **cross-account role**：trust policy 信任工具帳號，權限可以讀 artifact bucket、使用 KMS key、執行部署。
5. Pipeline 的 action 設定 **`roleArn`** 指向這個 role；pipeline 的 service role 要有 `sts:AssumeRole` 權限。
6. 用 CloudFormation 部署時，另外還有一個 CloudFormation 用的 **deployment role**（`RoleArn` 參數）。

**跨 Region**：
- 每個 action 所在的 Region 都要有一個 **artifact store**（`artifactStores` 設定，每個 Region 一個 bucket ＋ 該 Region 的 KMS key）。
- CodePipeline 會自動把 artifact 複製到其他 Region 的 bucket。
- 要部署到很多帳號和 Region：用 **CloudFormation StackSets** action。

## 6. 常見 action 細節

### Manual approval
- 可以設 **SNS topic** 通知審核者，附上審核用的 URL 和說明。
- 審核者需要 `codepipeline:PutApprovalResult` 權限。
- **7 天內沒有回應，action 自動失敗**。

### CloudFormation deploy action

| Action mode | 用途 |
|---|---|
| `CREATE_UPDATE` | 建立或直接更新 stack |
| `CHANGE_SET_REPLACE` | 建立 change set（不執行） |
| `CHANGE_SET_EXECUTE` | 執行 change set |
| `REPLACE_ON_FAILURE` | stack 失敗時刪掉重建 |
| `DELETE_ONLY` | 刪除 stack |

- **常考模式**：`CHANGE_SET_REPLACE` → **Manual approval**（人工檢查 change set）→ `CHANGE_SET_EXECUTE`。
- 可以用 `TemplateConfiguration` 檔案或 `ParameterOverrides` 依環境傳入不同參數。

### ECS 部署需要的檔案

| Action | 需要的檔案 |
|---|---|
| **ECS（滾動更新）** | `imagedefinitions.json`（container 名稱 ＋ image URI） |
| **ECS（Blue/Green，CodeDeploy）** | `imageDetail.json`、`taskdef.json`、`appspec.yaml` |

### Lambda invoke action
- Lambda 執行完**一定要呼叫 `PutJobSuccessResult` 或 `PutJobFailureResult`**，否則 action 會一直等到 timeout。

## 7. Variables

| 類型 | 寫法 | 說明 |
|---|---|---|
| **Action 輸出變數** | `#{SourceVariables.CommitId}` | Action 設定 namespace 後，後面的 action 可以引用，例如 commit ID、CodeBuild 的 `exported-variables` |
| **Pipeline-level variables**（V2） | `#{variables.ENV}` | 啟動 pipeline 時傳入值，例如指定要部署的環境 |

## 8. 失敗處理與 V2 進階功能

| 功能 | 說明 |
|---|---|
| **Retry** | Stage 失敗後，可以手動重試失敗的 action 或整個 stage |
| **自動重試**（V2） | Stage 設定失敗時自動 retry |
| **Stage rollback**（V2） | 失敗時把 stage 回復到**上一次成功的 source revision**；可手動或用失敗條件自動觸發 |
| **Stage conditions**（V2） | **Entry**（進入前檢查，例如 CloudWatch alarm、時間窗）、**On Failure**（失敗時 rollback / retry）、**On Success**（成功後再檢查，例如部署後監控 alarm，有問題就 rollback） |
| **Source revision override**（V2） | 手動執行時指定要用哪個 commit / 版本 |
| **Disable transition** | 暫停 pipeline 往下一個 stage 前進 |

## 9. 監控與通知

| 需求 | 做法 |
|---|---|
| Pipeline 失敗通知 | EventBridge：`CodePipeline Pipeline Execution State Change`，`state` = `FAILED` → SNS / Chatbot |
| 個別 stage / action 狀態 | `CodePipeline Stage Execution State Change`、`CodePipeline Action Execution State Change` |
| 也可以用 | Notification rules → SNS / AWS Chatbot |
| 誰改了 pipeline 設定 | CloudTrail |

```json
{
  "source": ["aws.codepipeline"],
  "detail-type": ["CodePipeline Pipeline Execution State Change"],
  "detail": {
    "state": ["FAILED"],
    "pipeline": ["my-pipeline"]
  }
}
```

## 10. 考試常見題型

| 題目情境 | 答案 |
|---|---|
| 部署到另一個帳號失敗，存取 artifact 被拒 | Artifact bucket 改用**客戶自管 KMS key** ＋ key policy ＋ bucket policy 允許目標帳號 |
| 從工具帳號部署到多個帳號 | 目標帳號建 **cross-account role**，action 設 `roleArn` |
| 要部署到另一個 Region | 在該 Region 建 **artifact store**（S3 ＋ KMS key） |
| 部署到多帳號、多 Region 的同一份 template | **CloudFormation StackSets** action |
| 上 prod 之前要人工核准 | **Manual approval action** ＋ SNS |
| 先看到 CloudFormation 會改什麼，核准後才執行 | `CHANGE_SET_REPLACE` → Manual approval → `CHANGE_SET_EXECUTE` |
| 用 S3 當 source 但 pipeline 沒有被觸發 | Bucket 開 **versioning**；**CloudTrail trail 記錄 data event** ＋ EventBridge rule |
| 只有打 Git tag 才部署 / 只有某個目錄變動才觸發 | **V2 trigger 篩選**（CodeConnections source） |
| 每個 commit 都必須依序部署，不能被跳過 | **QUEUED** 執行模式 |
| 每個 feature branch 要同時跑各自的 pipeline | **PARALLEL** 執行模式 |
| Lambda invoke action 卡住直到 timeout | Lambda 沒呼叫 **`PutJobSuccessResult` / `PutJobFailureResult`** |
| 同一個 stage 的單元測試和安全掃描要同時跑 | 兩個 action 設相同的 **`runOrder`** |
| 部署後 CloudWatch alarm 觸發就自動回復 | V2 **stage conditions（On Success / On Failure）＋ rollback**，或 CodeDeploy 的 alarm 自動回滾 |
| 把建置產生的值（如 image tag）傳給後面的 action | CodeBuild `exported-variables` ＋ action namespace 變數 |
| Pipeline 失敗通知團隊 | EventBridge `Pipeline Execution State Change` → SNS |
| 暫時停止部署到 prod | **Disable transition** |
