# CodeArtifact

> 私有套件庫（artifact repository），同時能代理和快取公開 registry（npmjs、PyPI、Maven Central…）。
> 系列筆記：[01 總覽](01-sdlc-automation.md) → [02 服務比較](02-aws-code-services-comparison.md) → [03 CodeCommit](03-codecommit.md) → [04 CodeBuild](04-codebuild.md) → **05 CodeArtifact** → [06 CodePipeline](06-codepipeline.md) → [07 CodeDeploy](07-codedeploy.md)

## 1. 基本介紹

| 項目 | 說明 |
|---|---|
| **是什麼** | 存放公司內部套件和第三方套件的套件庫，可以想成 AWS 版的 Azure Artifacts / JFrog Artifactory / Nexus |
| **支援格式** | npm、PyPI、Maven（Gradle）、NuGet、Swift、Ruby、generic 等 |
| **服務等級** | **Regional**：domain 和 repo 都建在某個 Region |
| **VPC 內或外** | **VPC 外**（AWS 託管的 endpoint）。private subnet 要連的話，開 `codeartifact.api`、`codeartifact.repositories` 兩個 Interface Endpoint，**加上 S3 Gateway Endpoint**（套件實際存在 S3） |
| **計費方式** | 按**儲存量 ＋ 請求數 ＋ 對外資料傳輸**計費。每月免費 2 GB 儲存、10 萬次請求；之後約 $0.05/GB/月、$0.05/每萬次請求 |

- **沒有按使用者人數收費**，和 CodeCommit 不同。
- 同一個 domain 裡的相同套件只存一份（**去重複**），多個 repo 引用同一個套件不會重複收儲存費。
- 對外資料傳輸費：套件被下載到 AWS 以外（例如開發者電腦）或跨 Region 時才收。

## 2. 架構：Domain、Repository、Upstream

```mermaid
flowchart TB
    subgraph Domain["Domain: my-company（一個組織通常只建一個）"]
      direction TB
      TeamA[Repo: team-a] --> Shared[Repo: shared-upstream]
      TeamB[Repo: team-b] --> Shared
      Shared --> NPM[Repo: npm-store]
      Shared --> PYPI[Repo: pypi-store]
    end
    NPM -- external connection --> npmjs((public:npmjs))
    PYPI -- external connection --> pypi((public:pypi))
    Dev[開發者 / CodeBuild] -- "npm install / pip install" --> TeamA
```

| 元件 | 說明 |
|---|---|
| **Domain** | 最上層的容器。**KMS 加密、套件去重複都在 domain 層級**；可以設 domain policy 給其他帳號使用。通常一個組織建一個 domain，放在共用帳號 |
| **Repository** | 實際存放套件的地方，開發者連的是 repo。可以設 repository policy 控制誰能讀、誰能發布 |
| **Upstream repository** | repo 找不到套件時，往上游 repo 找。**一個 repo 最多 10 個 upstream**，依設定的順序搜尋 |
| **External connection** | 連到公開 registry（`public:npmjs`、`public:pypi`、`public:maven-central` 等）。**一個 repo 只能有一個 external connection** |

### 套件請求的流程

```mermaid
sequenceDiagram
    participant D as 開發者
    participant R as team-a repo
    participant U as upstream repo
    participant P as 公開 registry
    D->>R: npm install lodash
    alt team-a 已有
        R-->>D: 直接回傳
    else 沒有
        R->>U: 往 upstream 找
        alt upstream 已有
            U-->>R: 回傳
        else 都沒有
            U->>P: 透過 external connection 下載
            P-->>U: 回傳並快取在 upstream
        end
        R-->>D: 回傳（並保留在 team-a）
    end
```

- 從公開 registry 下載過的套件會**快取**下來。之後就算公開 registry 刪掉或掛掉，仍然可以安裝。
- 想讓多個 repo 共用公開套件的快取：建一個有 external connection 的 repo，讓其他 repo 把它設成 upstream。

## 3. 驗證與連線

CodeArtifact 不吃 IAM 簽章，套件工具（npm、pip、mvn）要用 **authorization token** 連線。

```bash
# 一行設定好 npm / pip / twine / dotnet / nuget / swift 的連線（token 預設 12 小時）
aws codeartifact login --tool npm --domain my-company --domain-owner 111122223333 --repository team-a

# Maven / Gradle 等工具：自己拿 token，放進設定檔或環境變數
export CODEARTIFACT_AUTH_TOKEN=$(aws codeartifact get-authorization-token \
  --domain my-company --domain-owner 111122223333 --query authorizationToken --output text)
```

| 重點 | 說明 |
|---|---|
| **Token 有效期** | 預設 **12 小時，也是上限**；可以設 15 分鐘到 12 小時。過期要重新 `login` |
| **需要的權限** | `codeartifact:GetAuthorizationToken` **加上 `sts:GetServiceBearerToken`**（考試常考漏掉後者） |
| **限制 token 期間** | IAM policy 用 `sts:DurationSeconds` 條件 |
| **CodeBuild 裡使用** | 在 `pre_build` 執行 `aws codeartifact login`，service role 要有上面兩個權限 |

## 4. 跨帳號共用

```mermaid
flowchart LR
    subgraph Shared[共用帳號 111122223333]
      DOM[Domain policy<br/>允許組織內帳號]
      REPO[Repository policy<br/>允許讀取 / 發布]
    end
    subgraph App[應用帳號]
      CB[CodeBuild role<br/>IAM policy 允許 codeartifact:*、<br/>sts:GetServiceBearerToken]
    end
    CB -- "1. GetAuthorizationToken（看 domain policy）" --> DOM
    CB -- "2. 讀取 / 發布套件（看 repository policy）" --> REPO
```

- **兩邊都要允許**：對方帳號的 IAM policy ＋ 共用帳號的 domain policy 和 repository policy。
- Domain policy 常用 `aws:PrincipalOrgID` 條件，一次允許整個 AWS Organization。
- **KMS**：domain 若用客戶自管 KMS key，key policy 也要允許對方帳號。

## 5. 安全性：Package origin controls

用來防範 **dependency confusion（依賴混淆）攻擊**：攻擊者在公開 registry 上發布一個和你內部套件同名、版本號更高的惡意套件。

| 設定 | 選項 | 用途 |
|---|---|---|
| **publish** | ALLOW / BLOCK | 是否允許直接發布這個套件到這個 repo |
| **upstream** | ALLOW / BLOCK | 是否允許從 upstream / 公開 registry 取得這個套件的版本 |

- **內部套件**：`upstream = BLOCK`，確保永遠不會從公開 registry 抓到同名套件。
- 預設行為：套件第一次**直接發布**到 repo 時，自動設成 `publish = ALLOW`、`upstream = BLOCK`；第一次**從 upstream 取得**時，自動設成 `publish = BLOCK`、`upstream = ALLOW`。所以同一個套件不會兩邊混用。

## 6. 套件版本狀態與事件

| 狀態 | 說明 |
|---|---|
| **Published** | 正常可用 |
| **Unfinished** | 上傳未完成（例如 Maven 只傳了一部分檔案） |
| **Unlisted** | 還能下載，但不會出現在版本清單（npm、PyPI 等） |
| **Archived** | 不能下載，但保留記錄 |
| **Disposed** | 檔案已刪除，只保留 metadata |

**EventBridge 事件**：套件版本被發布、修改或刪除時，會送出 `CodeArtifact Package Version State Change` 事件，可以用來觸發 CodePipeline、Lambda 或 SNS。

```json
{
  "source": ["aws.codeartifact"],
  "detail-type": ["CodeArtifact Package Version State Change"],
  "detail": {
    "domainName": ["my-company"],
    "repositoryName": ["team-a"],
    "packageName": ["my-lib"]
  }
}
```

## 7. 考試常見題型

| 題目情境 | 答案 |
|---|---|
| 建置不能連 Internet，但要安裝公開套件 | CodeArtifact repo ＋ **external connection**；VPC 開 `codeartifact.api`、`codeartifact.repositories` Interface Endpoint ＋ **S3 Gateway Endpoint** |
| 只開了兩個 codeartifact endpoint，仍然下載失敗 | **少了 S3 Gateway Endpoint** |
| 公開 registry 掛掉或套件被刪，建置仍要能跑 | CodeArtifact 會**快取**已下載過的公開套件 |
| 多個帳號共用同一套內部套件 | 共用帳號建 domain ＋ **domain policy / repository policy** 允許其他帳號（`aws:PrincipalOrgID`） |
| 設好 IAM 卻無法取得 token | 漏了 **`sts:GetServiceBearerToken`** |
| CI 一陣子後出現 401 | token 過期（最長 **12 小時**），在每次建置開始時重新 `login` |
| 防止內部套件被公開同名套件取代 | **Package origin controls**：內部套件設 `upstream = BLOCK` |
| 新版套件發布後自動觸發下游建置 | EventBridge `CodeArtifact Package Version State Change` → CodePipeline |
| 多個團隊 repo 共用一份公開套件快取 | 建一個帶 external connection 的共用 repo，其他 repo 設為 **upstream** |
| 要求套件用自管 KMS key 加密 | **建立 domain 時**指定客戶自管 KMS key（domain 層級，建立後不能改） |
