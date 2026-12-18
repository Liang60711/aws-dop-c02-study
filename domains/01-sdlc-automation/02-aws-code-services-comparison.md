# AWS Code 五大服務比較：地區等級、VPC 位置、成本最佳連線

> 涵蓋 **CodeCommit / CodeBuild / CodeDeploy / CodePipeline / CodeArtifact**。
> 五個都是 **Regional 服務**，也都是 **AWS 託管、位於你的 VPC 外**。唯一的例外是 CodeBuild 可以選擇「跑進」你的 VPC。
> 系列筆記：[01 總覽](01-sdlc-automation.md) → **02 服務比較** → [03 CodeCommit](03-codecommit.md) → [04 CodeBuild](04-codebuild.md) → [05 CodeArtifact](05-codeartifact.md) → [06 CodePipeline](06-codepipeline.md) → [07 CodeDeploy](07-codedeploy.md)
> 本檔只做**橫向比較**；各服務的細節（buildspec、appspec、跨帳號設定等）請看 03～07。

## 1. 總覽比較表

情境：你的資源放在 **private subnet**，要連到這些服務。

| 服務 | 用途 | 地區等級 | 服務在 VPC 內還是外 | 從 private subnet 連過去要開的 Endpoint | 成本最佳的連線方式 | 考試重點 |
|---|---|---|---|---|---|---|
| **CodeCommit** | Git 程式碼倉庫 | Regional | VPC 外 | `git-codecommit`（git push/pull）<br>`codecommit`（API/CLI） | 已有 NAT 就走 NAT；沒有 NAT 就開 Interface Endpoint，不要為了它新建 NAT | ・用 EventBridge 觸發 pipeline<br>・approval rule 要求 PR 核准<br>・IAM 條件禁止直接 push `main`<br>・跨帳號用 assume role |
| **CodeBuild** | 編譯、測試、打包 | Regional | **預設在 VPC 外**，可以設定進 VPC | S3 Gateway ＋ build 會用到的服務（`logs`、`ecr.*`、`ssm` 等） | 不需存取 VPC 內資源就**不要設 VPC**（預設網路免費）；要進 VPC 就放 private subnet ＋ NAT 或 Endpoint | ・buildspec 的 phases<br>・機密放 Secrets Manager / Parameter Store<br>・cache 加速建置<br>・build Docker image 要開 privileged mode |
| **CodeDeploy** | 部署到 EC2 / 地端 / Lambda / ECS | Regional | VPC 外；EC2 上的 agent 主動往外連 | `codedeploy`、`codedeploy-commands-secure` ＋ S3 Gateway | S3 一律走 Gateway（免費）；其他走 NAT 或 Interface Endpoint | ・appspec hook 順序<br>・Canary / Linear 部署<br>・ECS 要兩個 target group<br>・CloudWatch alarm 自動回滾 |
| **CodePipeline** | 串起整條 CI/CD 流程 | Regional（跨區部署時，每區要一個 artifact bucket） | VPC 外，**不能放進 VPC** | 通常不需要；只有從 VPC 內呼叫 API 才要 `codepipeline` | 不需額外設定 | ・跨帳號：artifact bucket 用自管 KMS key ＋ cross-account role<br>・跨區：每區一個 artifact store<br>・manual approval ＋ SNS |
| **CodeArtifact** | 私有套件庫（npm、PyPI、Maven） | Regional | VPC 外 | `codeartifact.api`、`codeartifact.repositories` ＋ S3 Gateway | S3 Gateway（免費）＋ 兩個 Interface Endpoint | ・upstream repo ＋ external connection 連公開 registry<br>・domain 跨帳號共用<br>・auth token 最長 12 小時 |

### 計費方式（us-east-1 參考價，以官方價格頁為準）

> 各服務計費的完整說明見該服務檔的第 1 節「基本介紹」。

| 服務 | 計費單位 | 免費額度（每月） | 參考價 | 容易忽略的額外成本 |
|---|---|---|---|---|
| **CodeCommit** | 活躍使用者人數（**IAM role、CodeBuild / CodePipeline 用的 role 也算**） | 前 5 位使用者 | $1/人/月 | 超量儲存 $0.06/GB、超量 Git 請求 $0.001/次（push、pull 都算） |
| **CodeBuild** | 建置分鐘數（依機器規格） | 100 分鐘（general1.small） | general1.small 約 $0.005/分鐘，規格越大越貴 | 進 VPC 後的 NAT / Endpoint 費、CloudWatch Logs、S3 cache |
| **CodeDeploy** | 地端機器的部署次數 | EC2 / Lambda / ECS **永遠免費** | 地端 $0.02/台/次 | EC2 本身、S3 revision 儲存 |
| **CodePipeline** | V1：每條 pipeline；V2：action 執行分鐘數 | V1：1 條；V2：100 分鐘 | V1 $1/條/月；V2 $0.002/分鐘 | S3 artifact 儲存、KMS 請求、跨區資料傳輸 |
| **CodeArtifact** | 儲存量 ＋ 請求數 | 2 GB、10 萬次請求 | $0.05/GB/月、$0.05/萬次請求 | 對外資料傳輸、Interface Endpoint 費 |

- **考試觀念**：CodeDeploy 部署到 AWS 資源免費；CodePipeline V2 按執行時間計費，適合不常執行的 pipeline，V1 適合頻繁執行的。
- **省錢方向**：CodeBuild 選剛好夠用的規格並開 cache 縮短建置時間；S3 一律走免費的 Gateway Endpoint。

### 為什麼需要從 private subnet 連出去？

標準 CI/CD 流程中，前 4 步都是 AWS 服務之間的「推」，跟你的 VPC 無關；只有第 5 步，EC2 上的 agent 要自己「拉」，才需要 NAT 或 Endpoint。

```
開發者電腦 ──git push──> CodeCommit                (1) 走公網，不經過你的 VPC
                           │ EventBridge 事件
                           ▼
                      CodePipeline 啟動            (2) AWS 服務之間互相呼叫
                           │
                           ▼
                      CodeBuild 編譯、打包          (3) 預設在 AWS 託管的網路裡跑
                           │ 產出放到 S3
                           ▼
                      CodeDeploy 建立部署任務       (4) 任務排在 CodeDeploy 那邊等著
                           ▲
                           │ 「有我的任務嗎？」→ 下載 S3 上的程式包
                ┌──────────┴──────────────┐
                │  private subnet          │
                │  EC2 + CodeDeploy agent  │        (5) 只有這一步要從 private subnet 連出去
                └──────────────────────────┘
```

- **CodeDeploy 不會主動連進 EC2**：是 agent 輪詢 CodeDeploy，再到 S3 下載程式包。連不到的話，部署會卡在進行中，最後 timeout。
- **Lambda / ECS 部署沒有 agent**：CodeDeploy 直接呼叫 AWS API 切換版本，不需要從 VPC 連出去。
- **其他需要連出去的情況**：
  - CodeBuild 被設定進 VPC，例如要連 RDS 跑整合測試。
  - 機器從 CodeArtifact 裝套件。
  - EC2 上自架的 Jenkins 要存取 CodeCommit，或要輪詢 CodePipeline 的 custom action。

### CodePipeline 的部署方式（上圖只是其中一種）

| 部署目標 | Deploy action 用什麼 | 實際部署的東西放哪 | 運作方式 |
|---|---|---|---|
| **EC2 / 地端 VM** | CodeDeploy | S3（zip 程式包） | 目標機器上的 agent 拉程式包（上圖） |
| **ECS（滾動更新）** | ECS action | **ECR**（container image） | Pipeline 呼叫 ECS API 更新 task definition，ECS 自己去 ECR 拉 image |
| **ECS（blue/green）** | CodeDeploy | ECR | CodeDeploy 切換兩個 target group 的流量 |
| **Lambda** | CodeDeploy 或 CloudFormation / SAM | S3（程式 zip）或 ECR（image） | 透過 alias 切版本，可做 canary |
| **基礎設施（IaC）** | CloudFormation | S3（template） | 建立或更新 stack，常搭配 change set ＋ 人工核准 |
| **Elastic Beanstalk** | Beanstalk action | S3 | Beanstalk 自己處理部署 |
| **靜態網站** | S3 deploy action | S3 | 直接把檔案解壓到網站 bucket |
| **EKS** | EKS action，或 CodeBuild 跑 `kubectl` / `helm` | ECR | 套用 Kubernetes manifest |
| **自訂部署** | CodeBuild 跑腳本 | 視需要 | 執行 CLI 或腳本，例如 Terraform、Ansible |

**Artifact 都放 S3 嗎？**
- **Pipeline artifact（stage 之間傳遞的東西）一定放 S3**：artifact store 只能是你帳號裡的 S3 bucket，每個 Region 一個。bucket policy、KMS key、跨帳號權限都要自己處理，這是考試重點。
- **真正部署的東西不一定在 S3**：container image 放 **ECR**，S3 裡只放記錄要部署哪個 image 的 `imagedefinitions.json`；npm、Maven 等套件放 **CodeArtifact**。

### 與 Azure DevOps 的差異

| 項目 | Azure DevOps | AWS CodePipeline |
|---|---|---|
| 產品形態 | 一個產品包辦（Repos、Pipelines、Artifacts） | 拆成五個服務，由 CodePipeline 串起來 |
| Artifact 儲存 | ADO 自己管理（Pipeline Artifacts），看不到底層儲存 | **你帳號裡的 S3 bucket**，要自己管權限和加密 |
| 誰執行部署 | Agent（Microsoft-hosted 或 self-hosted）跑 task，可直接推到目標（`az` CLI、SSH、WinRM） | 交給各部署服務（CodeDeploy、ECS、CloudFormation），每種目標各有做法 |
| 部署到 VM | Deployment group / Environment：VM 上裝 agent，**也是 agent 主動連出去拉** | CodeDeploy agent 主動拉，概念一樣 |
| 部署進私有網路 | 在 VNet 裡放 self-hosted agent，由它推送部署 | 目標機器上的 agent 拉，或讓 CodeBuild 進 VPC 跑腳本推送 |

- **相同**：部署到 VM 時，兩邊都是「目標機器上的 agent 主動連出去拉」，只需要對外 HTTPS 443。
- **不同**：ADO 習慣讓一個 agent 跑腳本，把東西推到各個目標；AWS 習慣每種部署目標用一個專門的服務，artifact 統一放在你自己的 S3。

## 2. 連線方式成本對照（us-east-1 參考價，各 Region 略有差異）

| 連線方式 | 固定費 | 資料處理費 | 適用 |
|---|---|---|---|
| **S3 / DynamoDB Gateway Endpoint** | **免費** | **免費** | 只要有 S3 流量（artifact、revision、套件）**一律先加** |
| **Interface Endpoint（PrivateLink）** | 約 $0.01 /小時/**每個 AZ**（約 $7.3/月/AZ） | 約 $0.01 /GB | 沒有 NAT、要求流量不出 AWS 網路、需要用 endpoint policy 管控時 |
| **NAT Gateway** | 約 $0.045 /小時（約 $32.9/月/個） | 約 $0.045 /GB | 已經有 NAT 且要連的服務很多；或需要連 Internet（GitHub、npm 公開 registry） |
| **Internet Gateway（public subnet）** | 免費 | 進入 AWS 免費，出站依資料傳輸計價 | 最便宜，但機器要有 public IP，通常不符合安全要求 |

### 判斷口訣
1. **S3 流量 → Gateway Endpoint**（免費，永遠是正解）。
2. **大流量** → Interface Endpoint 每 GB 比 NAT 便宜約 4.5 倍。
3. **要連很多服務且已有 NAT** → 沿用 NAT，比較划算（每多開一個 Interface Endpoint × 每個 AZ 都要多付固定費）。
4. **題目出現「no internet access」或「traffic must not traverse the internet」** → Interface Endpoint ＋ S3 Gateway Endpoint。
5. **CodeBuild 不需要存取 VPC 內資源** → 不要設定 VPC（設定後會失去預設的對外網路，反而得多付 NAT 費）。

## 3. 考試常見陷阱

- **沒有一個是 Global 服務**。跨 Region 需求，例如 CodeCommit repo 複製、多 Region 部署，要自己設計：CodePipeline 跨區 action ＋ 各 Region 的 artifact bucket（加 KMS key）。
- **CodeCommit / CodeDeploy / CodeArtifact 都沒有 Gateway Endpoint**，只有 Interface Endpoint。Gateway Endpoint 只有 S3 和 DynamoDB。
- **CodeDeploy agent 需要 S3**：沒開 S3 Gateway Endpoint（或 NAT）時，agent 會下載 revision 失敗。
- **CodeArtifact 也需要 S3 Gateway Endpoint**：只開 `codeartifact.*` 兩個 Interface Endpoint，套件仍然下載不了。
- **CodeBuild 進 VPC 必須用 private subnet ＋ NAT**。放在 public subnet 時，ENI 拿不到 public IP，無法對外連線。
- **地端連線**：VPN / Direct Connect → VPC Interface Endpoint；地端 DNS 要透過 **Route 53 Resolver inbound endpoint** 解析成私有 IP。
- GitHub / Bitbucket 等外部 source 透過 **CodeConnections**（舊名 CodeStar Connections）連接，也是 Regional 資源。
