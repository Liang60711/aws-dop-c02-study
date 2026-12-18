# CodeCommit

> AWS 託管的 Git 程式碼倉庫。**Regional 服務**，endpoint 在 **VPC 外**。
> 系列筆記：[01 總覽](01-sdlc-automation.md) → [02 服務比較](02-aws-code-services-comparison.md) → **03 CodeCommit** → [04 CodeBuild](04-codebuild.md) → [05 CodeArtifact](05-codeartifact.md) → [06 CodePipeline](06-codepipeline.md) → [07 CodeDeploy](07-codedeploy.md)

## 1. 基本介紹

| 項目 | 說明 |
|---|---|
| **是什麼** | AWS 託管的私有 Git repo，可以想成 AWS 版的 GitHub / Azure Repos |
| **服務等級** | **Regional**：repo 建在某個 Region，**沒有原生跨 Region 複製** |
| **VPC 內或外** | **VPC 外**（AWS 託管的公開 endpoint）；private subnet 要連的話，用 `git-codecommit` / `codecommit` Interface Endpoint 或 NAT |
| **計費方式** | 按**活躍使用者**計費：前 5 位免費，之後 $1/人/月；超過包含的額度時，加收儲存費和 Git 請求費。詳見第 7 節 |
| **服務狀態** | 2024 年 7 月起**不開放新客戶**，既有客戶可繼續使用；考試仍可能出現 |

```mermaid
flowchart LR
    Dev[開發者] -- "git push<br/>(HTTPS / SSH / GRC)" --> CC[(CodeCommit repo)]
    CC -- 事件 --> EB[EventBridge]
    EB --> CP[CodePipeline]
    EB --> L[Lambda / SNS]
    CC -- PR --> AR{Approval rule<br/>核准足夠?}
    AR -- 是 --> M[Merge 到 main]
```

## 2. 對外開放嗎？

| 層面 | 狀態 | 說明 |
|---|---|---|
| **網路** | 公開 | `git-codecommit.<region>.amazonaws.com` 是公開位址，任何有網路的地方都連得到 |
| **存取** | 不公開 | **沒有公開 repo、不支援匿名存取**；每個請求都要通過 IAM 驗證與授權 |

要限制只能從內網存取：
- IAM policy 加 `aws:SourceIp` 條件 → 只允許公司的對外 IP。
- IAM policy 加 `aws:SourceVpce` 條件 → 只允許經過指定的 VPC Endpoint（`git-codecommit`）。
- 地端可走 VPN / Direct Connect → VPC Interface Endpoint；地端 DNS 用 Route 53 Resolver inbound endpoint 解析。

## 3. 驗證方式

**共同前提：三種方式都要在 IAM 授權 CodeCommit 權限**（例如 `codecommit:GitPull`、`codecommit:GitPush`）。沒有 IAM 權限，用哪一種都連不進去。
差別只在 **綁的是哪一種 IAM 身分**、**憑證是長期還是暫時**。

| 方式 | 可用的 IAM 身分 | 憑證類型 | 設定方式 | 適用情境 |
|---|---|---|---|---|
| **HTTPS Git credentials** | **只能 IAM user** | 長期帳號密碼（每個 user 最多 2 組） | IAM console → user → Security credentials → 產生 Git credentials | 一般開發者；只支援帳號密碼的第三方工具 |
| **SSH key** | **只能 IAM user** | 長期 SSH key（每個 user 最多 5 把公鑰） | 上傳公鑰到 IAM user；`~/.ssh/config` 的 `User` 填 **SSH key ID** | 習慣用 SSH 的人 |
| **git-remote-codecommit（GRC）** | IAM user、**IAM role**、**Identity Center（SSO）** | 使用 AWS CLI 的憑證，**可以是暫時憑證** | `pip install git-remote-codecommit`；clone 用 `codecommit://<profile>@<repo>` | **跨帳號、SSO、不想用長期憑證**（AWS 推薦） |

- **root user 不能**使用 Git credentials 或 SSH key。
- 較舊的做法：HTTPS ＋ AWS CLI credential helper（`aws codecommit credential-helper`），也能用 role，但現在建議改用 GRC。

### 跨帳號存取流程（GRC ＋ assume role）

```
帳號 B 的開發者
   │ 1. 有權限 sts:AssumeRole 到帳號 A 的 role
   ▼
帳號 A 的 IAM role（trust policy 信任帳號 B，permission 給 CodeCommit 權限）
   │ 2. AWS CLI profile 設 role_arn ＋ source_profile
   ▼
git clone codecommit://<帳號A的profile>@<repo>   3. GRC 自動用暫時憑證存取
```

## 4. 權限控管

| 需求 | 做法 |
|---|---|
| 快速授權 | AWS 受管 policy：`AWSCodeCommitFullAccess`、`AWSCodeCommitPowerUser`（不能刪 repo）、`AWSCodeCommitReadOnly` |
| **禁止直接 push / merge 到 `main`** | IAM policy `Deny` `GitPush`、`DeleteBranch`、`PutFile`、`Merge*`，條件 `codecommit:References` = `refs/heads/main` |
| **PR 要經過核准才能 merge** | **Approval rule template**：設定需要幾人核准、哪些人（IAM ARN）可核准，再關聯到 repo |
| 限制網路來源 | `aws:SourceIp`、`aws:SourceVpce` 條件 |

禁止 push 到 `main` 的 policy 範例：

```json
{
  "Effect": "Deny",
  "Action": ["codecommit:GitPush", "codecommit:DeleteBranch", "codecommit:PutFile", "codecommit:MergeBranchesByFastForward", "codecommit:MergeBranchesBySquash", "codecommit:MergeBranchesByThreeWay", "codecommit:MergePullRequestByFastForward", "codecommit:MergePullRequestBySquash", "codecommit:MergePullRequestByThreeWay"],
  "Resource": "arn:aws:codecommit:*:*:my-repo",
  "Condition": {
    "StringEqualsIfExists": { "codecommit:References": ["refs/heads/main"] },
    "Null": { "codecommit:References": "false" }
  }
}
```

## 5. 事件、通知與整合

| 機制 | 目標 | 用途 |
|---|---|---|
| **EventBridge 事件** | CodePipeline、Lambda、SNS、Step Functions… | **觸發 pipeline 的建議做法**（取代 polling）；也能監聽 PR 建立、merge 等事件 |
| **Notification rules** | SNS、AWS Chatbot（Slack / Teams） | 通知人：PR 建立、留言、核准狀態變化 |
| **Repository triggers**（舊） | SNS、Lambda | 只支援 push、建立/刪除 branch 等 repo 事件 |
| **CodeGuru Reviewer** | 關聯 repo | PR 自動程式碼審查 |

## 6. 其他重點

- **加密**：傳輸中用 HTTPS / SSH；靜態用 KMS 加密（預設 AWS 受管 key，可改用客戶自管 key）。
- **沒有原生跨 Region 複製**：要做 DR 或多區，用 **EventBridge → CodeBuild / Lambda** 執行 `git push --mirror` 到另一個 Region 的 repo。
- **從 GitHub 等遷移**：`git clone --mirror` 舊 repo → `git push --mirror` 到 CodeCommit。
- **不支援 Git LFS**：大型二進位檔建議放 S3。
- **服務狀態**：官方價格頁目前寫著「AWS CodeCommit is no longer available to new customers」（2024 年 7 月起），既有客戶可照常使用。考試仍可能出現 CodeCommit 題目。

## 7. 計費方式（依官方價格頁）

**CodeCommit 不按 GB 收傳輸費，但不是只收儲存費**，會收的有三項：

| 收費項目 | 什麼時候收 | 價格 |
|---|---|---|
| **活躍使用者費** | 超過 5 位活躍使用者時，每多一位收一次。**這是主要費用**，用量沒超過額度時只會收這一項 | 前 5 位免費，之後 $1/人/月（官方範例：6 人 → $1） |
| **超量儲存費** | 儲存量超過使用者包含的額度時 | $0.06/GB/月 |
| **超量 Git 請求費** | push / pull 次數超過額度時 | $0.001/次 |
| ~~傳輸費（每 GB）~~ | **不收**：官方價格頁沒有按 GB 收傳輸費的項目，push、pull 都一樣 | — |

- **活躍使用者 = 當月有存取 CodeCommit 的任何 AWS 身分**：IAM user、**IAM role**、federated user、root 都算，**連 CodeBuild、CodePipeline 使用的 role 也算一位**。當月沒存取的身分不收費。
- **push 和 pull 都算 Git 請求**：有實際傳送檔案才算；本地和遠端已同步、沒有東西要傳時不算。
- **push 不收傳輸費，但不是完全免費**：每次 push 算一次 Git 請求，推上來的資料也會占儲存量。
- **網路路徑的費用另外算**：private subnet 的機器經過 **NAT Gateway** 或 **Interface Endpoint** 去 pull / push 時，這兩種服務會按 GB 收資料處理費，**進、出兩個方向都收**。這筆費用出現在 VPC 帳單，不在 CodeCommit 帳單。
- 使用量是**所有 Region 合併**按月計算；未用完的儲存量和請求數不會累積到下個月。
- 每位使用者包含多少儲存量和請求數，請直接看官方價格頁的表格（https://aws.amazon.com/codecommit/pricing/）。

## 8. 考試常見題型

| 題目情境 | 答案 |
|---|---|
| 跨帳號存取另一個帳號的 repo | **GRC ＋ assume role**（cross-account role） |
| 公司用 IAM Identity Center（SSO），不想建 IAM user | **GRC** |
| 要求不使用長期憑證 | **GRC** |
| 第三方工具只支援帳號密碼 | **HTTPS Git credentials**（需要 IAM user） |
| 禁止開發者直接 push 到 `main` | IAM `Deny` ＋ `codecommit:References` 條件 |
| PR 至少要 2 人核准才能 merge | **Approval rule template** |
| push 後自動觸發 pipeline | **EventBridge rule**（不要用 polling） |
| PR 建立時通知 Slack | **Notification rule → AWS Chatbot** |
| push 後自動跑 Lambda 檢查 | EventBridge rule（或舊的 repository trigger）→ Lambda |
| 只允許從公司內網 / VPC 存取 | IAM 條件 `aws:SourceIp` / `aws:SourceVpce` ＋ VPC Endpoint |
| private subnet 的 EC2 要 clone，但不能連外網 | **`git-codecommit` Interface Endpoint** |
| repo 要備援到另一個 Region | EventBridge → CodeBuild / Lambda `git push --mirror` |
| 自動在 PR 上做程式碼審查 | **CodeGuru Reviewer** |
