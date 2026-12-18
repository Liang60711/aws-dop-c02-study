# Prod 使用中的 AWS 服務：等級、VPC 位置、計費方式

> 服務清單來自 **Cost Explorer 2026 年 9～11 月**有產生費用（或用量）的服務，主要 Region 是 **東京 `ap-northeast-1`**。
> 價格會隨 Region 調整，表格只寫**計費單位**；實際單價請看各服務的官方價格頁。

## 0. 先搞懂三種等級和 VPC

```mermaid
flowchart TB
    subgraph G["Global"]
      GS["CloudFront<br/>Route 53<br/>IAM"]
    end
    subgraph R["Region：東京"]
      direction TB
      OUT["VPC 外（Regional）<br/>S3、ECR、KMS<br/>Secrets Manager<br/>CloudWatch"]
      subgraph VPC["VPC（Regional）"]
        direction TB
        ALB["ALB<br/>節點在每個 AZ"]
        subgraph AZa[AZ a]
          A1["NAT Gateway<br/>Fargate task<br/>EC2 ＋ EBS<br/>RDS primary"]
        end
        subgraph AZc[AZ c]
          C1["Fargate task<br/>RDS standby"]
        end
        ALB --> A1
        ALB --> C1
      end
      OUT ~~~ VPC
    end
    GS --> ALB
```

| 等級 | 意思 | 故障影響範圍 | 例子 |
|---|---|---|---|
| **Global** | 不屬於任何 Region，全球共用一份 | 幾乎不會整個掛掉 | CloudFront、Route 53、IAM、WAF（CloudFront 用的） |
| **Regional** | 建在某個 Region，AWS 自動在多個 AZ 間做備援 | 一個 AZ 掛掉不受影響 | S3、ECS、Lambda、ALB、EFS、KMS |
| **AZ** | 資源只存在**單一 AZ** | 那個 AZ 掛掉就跟著掛 | EC2、EBS、NAT Gateway、RDS 單一 instance、subnet |

- **在 VPC 內**：資源有私有 IP、在 subnet 裡、受 security group 管控。
- **在 VPC 外**：AWS 託管的公開 endpoint。從 private subnet 連過去要經過 **NAT Gateway** 或 **VPC Endpoint**，**這段流量也會產生費用**。

## 1. 總表

計費細節見第 2 節，這裡只列等級、VPC 位置，以及帳單上實際出現的收費項目。

### 運算與容器

| 服務 | 等級 | VPC 內或外 | 帳單上的收費項目 |
|---|---|---|---|
| [ECS（Fargate）](#ecsfargate) | Regional（task 落在某個 AZ 的 subnet） | **VPC 內**：每個 task 有自己的 ENI（awsvpc 模式） | `Fargate-vCPU-Hours`、`Fargate-GB-Hours`（**prod 最大的一筆**） |
| [EC2](#ec2) | **AZ** | **VPC 內** | `BoxUsage:t3.large`、`t3.micro` |
| [EBS](#ebs)（帳單在 *EC2 - Other*） | **AZ**（volume 只能掛同 AZ 的 EC2）；snapshot 是 Regional | 不是 VPC 資源，但掛在 VPC 內的 EC2 上 | `EBS:VolumeUsage.gp3`、`EBS:SnapshotUsage` |
| [Lambda](#lambda) | Regional | **預設 VPC 外**，可設定進 VPC | `Lambda-GB-Second`（台北 `ap-east-2`） |
| [ECR](#ecr) | Regional | VPC 外 | Image 儲存（東京、`us-east-1`、台北）、跨 Region 傳輸 |

### 網路與流量入口

| 服務 | 等級 | VPC 內或外 | 帳單上的收費項目 |
|---|---|---|---|
| [VPC](#vpc) | Regional（subnet 是 AZ 等級） | 就是 VPC 本身 | `PublicIPv4:InUseAddress`、`PublicIPv4:IdleAddress` |
| [NAT Gateway](#nat-gateway)（帳單在 *EC2 - Other*） | **AZ** | **VPC 內**（放在 public subnet） | `NatGateway-Hours`、`NatGateway-Bytes` |
| [資料傳輸](#資料傳輸) | — | — | `DataTransfer-Regional-Bytes`（跨 AZ）、`DataTransfer-Out-Bytes` |
| [ALB](#albelastic-load-balancing) | Regional（節點分佈在啟用的每個 AZ） | **VPC 內** | `LoadBalancerUsage`、`LCUUsage`、對外資料傳輸 |
| [CloudFront](#cloudfront) | **Global**（edge location） | VPC 外 | 傳到使用者和 origin 的流量、HTTPS 請求 |
| [WAF](#waf) | 掛 ALB 的是 **Regional**；掛 CloudFront 的是 **Global** | VPC 外 | `WebACLV2`、`RuleV2`、`RequestV2`（東京、Global 各一組） |
| [Route 53](#route-53) | **Global** | VPC 外（private hosted zone 可關聯 VPC） | Hosted zone、查詢 |
| [ACM](#acm) | Regional（**給 CloudFront 的憑證必須在 `us-east-1`**） | VPC 外 | 免費 |
| [API Gateway](#api-gateway) | Regional | VPC 外（可用 VPC Link 連進 VPC） | 極少量 |

### 資料庫與儲存

| 服務 | 等級 | VPC 內或外 | 帳單上的收費項目 |
|---|---|---|---|
| [RDS（MySQL）](#rdsmysql) | **AZ**（單一 instance）；Multi-AZ 跨兩個 AZ | **VPC 內** | `db.t3.medium`、`db.t3.small`、`RDS:GP3-Storage`、`ChargedBackupUsage`、**`ExtendedSupport:MySQL8.0`** |
| [EFS](#efs) | Regional（Standard 跨多 AZ）；One Zone 是 AZ | **VPC 內**（每個 AZ 一個 mount target） | Standard、IA、Archive 儲存、存取費、Elastic throughput |
| [S3](#s3) | Regional（bucket 名稱全球唯一） | VPC 外（從 VPC 連用免費的 Gateway Endpoint） | 儲存、請求、對外傳輸（金額小） |
| [AWS Backup](#aws-backup) | Regional | VPC 外 | EFS 備份（東京 ＋ 複製到 `us-east-1`） |

### 安全、監控與管理

| 服務 | 等級 | VPC 內或外 | 帳單上的收費項目 |
|---|---|---|---|
| [KMS](#kms) | Regional（可建 multi-Region key） | VPC 外 | Key 月費 |
| [Secrets Manager](#secrets-manager) | Regional | VPC 外 | Secret 數量 |
| [CloudWatch](#cloudwatch) | Regional | VPC 外 | Logs 寫入、儲存、Insights 查詢、alarm |
| [CloudTrail](#cloudtrail) | Regional（trail 可設 multi-Region） | VPC 外 | 免費 |
| [EventBridge](#eventbridge) | Regional | VPC 外 | 免費 |
| [SNS](#sns) | Regional | VPC 外 | 極少量 |
| [SES](#ses) | Regional | VPC 外 | 少量 |
| [Step Functions](#step-functions) | Regional | VPC 外 | 極少量 |
| [X-Ray](#x-ray) | Regional | VPC 外 | 免費額度內 |
| [Cost Explorer](#cost-explorer) | Global | VPC 外 | API 呼叫 |

> - 不收費、所以不在 Cost Explorer 清單上的 Global 服務：**IAM、Organizations、IAM Identity Center**。
> - 帳單上的 **Tax** 不是服務，是所有服務費用外加的稅。

## 2. 計費明細

標 ✅ 的是我們帳單上**實際有出現**的收費項目。價格以官方價格頁為準，東京 Region 通常比 `us-east-1` 貴一些。

### 運算與容器

#### ECS（Fargate）
- **ECS 本身**：cluster、service、task definition 都**免費**。
- ✅ **vCPU**：依 task 設定的 vCPU 數 × 執行時間，**按秒計費，最少 1 分鐘**。
- ✅ **記憶體**：依 task 設定的 GB 數 × 執行時間，按秒計費。
- **Ephemeral storage**：每個 task 預設 20 GB 免費，超過的部分依 GB × 時間計費。
- **CPU 架構和 OS**：ARM（Graviton）比 x86 便宜約 20%；Windows 另收 OS 授權費。
- **Fargate Spot**：最多便宜約 70%，但可能被中斷，適合非 prod 或可重試的工作。
- **折扣**：Compute Savings Plans 適用於 Fargate。
- **相關但算在別的服務**：ALB、NAT Gateway、ECR、CloudWatch Logs（容器 log）、Container Insights（CloudWatch metrics）、task 的 public IP（VPC）。

#### EC2
- ✅ **Instance 執行時間**：依 instance type，Linux **按秒計費（最少 60 秒）**。**停止（stopped）後不收 instance 費**，但 EBS 和 Elastic IP 照收。
- **T 系列超用 CPU**：T3 預設是 **unlimited 模式**，CPU credit 用完後繼續超用的部分另外收費。
- **折扣**：Reserved Instances、Savings Plans、Spot。
- **Detailed monitoring**：1 分鐘粒度的 metrics，依 CloudWatch 自訂 metric 計費。
- **相關但算在別的服務**：EBS、public IPv4（VPC）、資料傳輸。

#### EBS
- ✅ **Volume 容量**：依**配置的 GB 數**（不是實際用量）× 月，依類型（gp3、gp2、io2、st1、sc1）不同價。**沒掛在任何 EC2 上的 volume 也照收**。
- **gp3 額外效能**：超過基本的 3,000 IOPS、125 MB/s 的部分另外收費。
- **io1 / io2**：另外依配置的 IOPS 收費。
- ✅ **Snapshot**：依實際佔用的 GB × 月（增量備份，只存變動的 block）。
- **Snapshot Archive**：儲存較便宜，但**還原時依 GB 收費**，且最少保存 90 天。
- **Fast Snapshot Restore**：每個 snapshot、每個 AZ 按小時收費。

#### Lambda
- **請求次數**：每百萬次請求計費；每月前 100 萬次免費。
- ✅ **執行時間**：**記憶體（GB）× 執行時間（秒）= GB-秒**，按毫秒計；每月前 40 萬 GB-秒免費。ARM 較便宜。
- **Ephemeral storage**：超過 512 MB 的部分依 GB-秒計費。
- **Provisioned concurrency**：預先保留的執行環境，**不管有沒有被呼叫都按時間收費**。
- **進 VPC**：本身不另外收費，但要連外網時需要 NAT Gateway。

#### ECR
- ✅ **儲存**：依 image 佔用的 GB × 月。舊 image 不清會一直累積，用 **lifecycle policy** 自動刪除。
- **資料傳輸**：**同 Region 拉 image 到 ECS / EC2 免費**；跨 Region、傳到 Internet 收費。
- ✅ **Replication / 跨 Region**：帳單上東京之外，`us-east-1`、台北 `ap-east-2` 也有 image 儲存，並有東京 → `us-east-1` 的傳輸費（`APN1-USE1-AWS-Out-Bytes`）。跨 Region 複製會產生傳輸費，每個目的 Region 也多一份儲存費。
- **Image scanning**：basic scanning 免費；**enhanced scanning（Inspector）依掃描的 image 數收費**。
- **間接費用**：private subnet 經過 NAT Gateway 拉 image 時，會收 NAT 的每 GB 處理費。

### 網路與流量入口

#### VPC
- **免費**：VPC、subnet、route table、Internet Gateway、security group、NACL。
- ✅ **Public IPv4**：**每個 public IPv4 每小時收費**（約 $0.005/小時，約 $3.6/月）。使用中、閒置都收，包括 EC2、NAT Gateway、ALB、有 public IP 的 Fargate task。
  - ✅ `InUseAddress`：有掛在資源上的 IP。
  - ✅ `IdleAddress`：**沒掛在任何資源上的 Elastic IP**，純浪費，可以直接釋放。
- **Interface Endpoint（PrivateLink）**：每個 endpoint、**每個 AZ** 按小時收費，加上每 GB 處理費。
- **Gateway Endpoint**（S3、DynamoDB）：**免費**。
- **VPC Flow Logs**：依送到 CloudWatch Logs 或 S3 的資料量計費。

#### NAT Gateway
- ✅ **每小時固定費**：每個 NAT Gateway 都收，**沒有流量也收**。每個 AZ 各放一個時，費用要乘以 AZ 數。
- ✅ **資料處理費**：經過 NAT 的每 GB 都收，**進出兩個方向都算**。
- **相關費用**：NAT 的 Elastic IP 算 public IPv4 費；流量出 Internet 另收資料傳輸費；從別的 AZ 走到 NAT 會再收跨 AZ 費。

#### 資料傳輸
- **進入 AWS（Internet → AWS）**：免費。
- **同 AZ、用私有 IP**：免費。
- ✅ **跨 AZ**：每 GB 收費，**兩邊各收一次**（出去的 AZ、進來的 AZ）。常見來源：ALB 到別的 AZ 的 task、task 連到別的 AZ 的 RDS。
- **同 Region 內用 public IP 通訊**：就算在同一個 AZ，也照跨 AZ 費率收。
- **跨 Region**：每 GB 收費（從來源 Region 收）。
- ✅ **傳到 Internet**：每 GB 階梯計價；每月前 100 GB 免費（整個帳號合計）。
- **AWS 服務 → CloudFront**：免費，所以靜態內容和 API 經過 CloudFront 出去，通常比直接從 ALB 出去便宜。

#### ALB（Elastic Load Balancing）
- ✅ **每小時固定費**：每個 ALB 都收，沒有流量也收。
- ✅ **LCU（Load Balancer Capacity Unit）**：依以下四個維度中**最高的一項**計算：
  - 每秒新連線數
  - 活躍連線數
  - 處理的流量（GB）
  - 規則評估次數（前 10 條規則免費）
- **Public IPv4**：internet-facing ALB 每個 AZ 的節點都有 public IP，算在 VPC 的 public IPv4 費用。
- ✅ **資料傳輸**：ALB 回應給 Internet 使用者的流量，依資料傳輸費率計費。
- **Access logs**：存到 S3，依 S3 儲存計費。

#### CloudFront
- ✅ **傳到使用者的流量**：每 GB 計費，依使用者所在地區不同價（亞洲比北美貴）。
- ✅ **請求數**：每萬次 HTTP / HTTPS 請求計費（HTTPS 較貴）。
- **永久免費額度**：每月 1 TB 流量、1,000 萬次請求。
- **回源（origin → CloudFront）**：origin 是 AWS 服務（ALB、S3）時**免費**。
- ✅ **傳到 origin 的流量（CloudFront → origin）**：使用者上傳（POST、PUT）的資料轉送給 origin 時，每 GB 收費（`DataTransfer-Out-OBytes`）。
- **Invalidation**：每月前 1,000 個路徑免費，之後每個路徑收費（`/*` 算一個路徑）。
- **CloudFront Functions / Lambda@Edge**：依呼叫次數（Lambda@Edge 再加執行時間）。
- **其他**：real-time logs、Origin Shield、dedicated IP 自訂 SSL 憑證（SNI 免費）。

#### WAF
- ✅ **Web ACL**：每個 **$5/月**。
- ✅ **Rule**：每條 rule（或每個 rule group）**$1/月**。
- ✅ **請求數**：每百萬次請求 $0.60。
- **進階 managed rule**：Bot Control、Fraud Control（帳號接管、帳號建立防護）另收訂閱費 ＋ 請求費；Marketplace 的 rule group 另收訂閱費。
- **WCU 超過 1,500**：每個請求另外加價。
- **CAPTCHA / Challenge**：依嘗試次數收費。
- **Logging**：依送到 CloudWatch Logs、S3、Firehose 的量計費。
- 注意：**Regional（掛 ALB）和 Global（掛 CloudFront）是兩組 web ACL，各自收費**。

#### Route 53
- ✅ **Hosted zone**：每個 $0.50/月（前 25 個）；建立後 12 小時內刪除不收費。
- ✅ **DNS 查詢**：每百萬次查詢計費；latency、geolocation 等進階路由較貴。**Alias 記錄指向 AWS 資源（ALB、CloudFront、S3）的查詢免費**。
- **Health check**：每個每月收費，HTTPS、字串比對等進階選項另加價。
- **網域註冊**：每年續約費，依頂級網域（`.com`、`.tw`）不同。
- **Resolver endpoint / DNS Firewall / 查詢 log**：用到才收。

#### ACM
- **Public 憑證**：搭配 ALB、CloudFront、API Gateway 使用時**免費**。
- **可匯出的 public 憑證**：要把憑證匯出到 AWS 以外使用時，依憑證收費。
- **Private CA**：每個 CA 按月收費 ＋ 每張憑證收費。

#### API Gateway
- **請求數**：每百萬次計費；HTTP API 比 REST API 便宜很多。
- **WebSocket**：依訊息數 ＋ 連線分鐘數。
- **Cache**：REST API 開啟快取時，依快取大小按小時收費。
- **資料傳輸**：傳到 Internet 依資料傳輸計費。

### 資料庫與儲存

#### RDS（MySQL）
- ✅ **Instance 執行時間**：依 instance class 按小時計費（按秒計，最少 10 分鐘）。**Multi-AZ 約兩倍**。停止後不收 instance 費，但**最多停 7 天就會自動啟動**。
- ✅ **儲存**：依配置的 GB × 月；gp3 超過基本 IOPS / throughput 的部分另計。
- ✅ **備份儲存**：自動備份和 snapshot 的總量**在 DB 配置容量以內免費**，超過的部分依 GB × 月收費。**刪除 DB 後保留的手動 snapshot 照收**。
- ✅ **Extended Support**：引擎版本過了 RDS 標準支援期後，**依 vCPU × 小時加收**，而且第 3 年起單價更高。升級到標準支援內的版本就不收。
- **資料傳輸**：應用程式和 DB 在不同 AZ 時收跨 AZ 費；**Multi-AZ 之間的同步複製免費**。
- **其他**：RDS Proxy（依 vCPU × 小時）、Performance Insights 延長保存、Enhanced Monitoring（算在 CloudWatch Logs）、snapshot 匯出到 S3。

#### EFS
- ✅ **儲存**：依**實際使用**的 GB × 月（不用預先配置），依儲存類別不同價：Standard > Infrequent Access > Archive。我們三種類別都有使用（有設 lifecycle 自動搬移）。
- ✅ **IA / Archive 存取費**：讀取或搬移到這些類別時，每 GB 另外收費。
- ✅ **小檔案**：IA、Archive 類別中小於 128 KB 的檔案，**以 128 KB 計費**（`SmallFiles`）。
- ✅ **Throughput**：Elastic 模式依讀寫的 GB 計費；Provisioned 模式依配置的 MB/s × 月計費。
- **跨 AZ 存取**：EC2 / task 掛載**不同 AZ** 的 mount target 時，收跨 AZ 資料傳輸費。
- **Replication**：複製到另一個 Region 時收傳輸費和目的地的儲存費。

#### S3
- ✅ **儲存**：依 GB × 月，依儲存類別不同價。**開了 versioning 時，舊版本也算儲存量**；未完成的 multipart upload 也會佔空間。
- ✅ **請求數**：PUT / COPY / POST / LIST 每千次較貴，GET 每千次較便宜。
- **取回費**：IA、Glacier 類別讀取時每 GB 收費。
- **最低保存期限 / 最小物件大小**：IA 類別提早刪除仍收滿最低天數（30 天），小於 128 KB 的物件以 128 KB 計。
- **Lifecycle 轉換**：每千次轉換收費。
- **資料傳輸**：傳到 Internet 收費；**傳到 CloudFront、同 Region 的 AWS 服務免費**。
- **其他**：Replication、Inventory、Storage Lens 進階、S3 Object Lambda。

#### AWS Backup
- ✅ **備份儲存**：依 GB × 月，價格依資源類型（EBS、RDS、EFS…）不同。我們目前是備份 **EFS**，東京和 `us-east-1` 各有一份。
- **Cold storage**：較便宜，但最少保存 90 天。
- **還原**：部分資源類型（例如 EFS、DynamoDB）依還原的 GB 收費。
- ✅ **跨 Region / 跨帳號複製**：收傳輸費，目的地另收儲存費（我們有把 EFS 備份複製到 `us-east-1`）。

### 安全、監控與管理

#### KMS
- ✅ **客戶自管 key**：每把 **$1/月**（依小時比例計）。multi-Region key 的每個 replica 各算一把；開啟自動輪替時，前兩次輪替各加 $1/月。
- **API 請求**：每 1 萬次計費，每月前 2 萬次免費（我們目前在免費額度內）。S3、EBS 等服務背後呼叫 KMS 也算。S3 開 **Bucket Key** 可以大幅降低請求數。
- **AWS 受管 key**（`aws/s3` 等）：**不收月費**，只收請求費。

#### Secrets Manager
- ✅ **Secret**：每個 **$0.40/月**（依小時比例計）。跨 Region replica 每個也算一個。
- **API 請求**：每 1 萬次 $0.05（我們目前金額很小）。應用程式每次啟動都去拿 secret 時，請求數會累積；用快取（caching client）可以減少。
- **自動輪替**：輪替用的 Lambda 依 Lambda 計費。

#### CloudWatch
- ✅ **Logs 寫入**：每 GB 計費，**通常是 CloudWatch 最大的費用**。Infrequent Access log class 寫入較便宜，但功能較少。
- ✅ **Logs 儲存**：依壓縮後的 GB × 月。**預設永久保存**，設定 log group 的保留天數可以省錢。
- ✅ **Logs Insights 查詢**：依掃描的 GB 計費。
- **Live Tail**：依使用分鐘數計費。
- **自訂 metric**：每個 metric 每月計費（依小時比例），Container Insights、detailed monitoring 也算自訂 metric。AWS 服務的預設 metric 免費。
- ✅ **Alarm**：每個 alarm 每月計費；高解析度、composite、anomaly detection 較貴。
- **Dashboard**：超過 3 個後每個每月收費。
- **API 請求**：`GetMetricData` 等依請求數或 metric 數收費（外部監控工具常呼叫）。
- **其他**：Synthetics canary（依執行次數）、RUM、Contributor Insights。
- **免費額度**：每月 5 GB logs、10 個 metric、10 個 alarm、3 個 dashboard。

#### CloudTrail
- **管理事件第一份**：每個 Region 第一個 trail 的管理事件**免費**（存到 S3 的儲存費另計）。
- **Event history**：最近 90 天的管理事件，console 查詢**免費**。
- **額外的 trail**：同一份管理事件再送到第二個 trail 時，每 10 萬筆收費。
- **Data events**：S3 物件存取、Lambda 呼叫等，每 10 萬筆收費。
- **Insights**：依分析的事件數收費。
- **CloudTrail Lake**：依寫入、儲存、查詢的量收費。

#### EventBridge
- **AWS 服務事件**：送到 default event bus **免費**。
- **自訂事件 / 第三方事件**：每百萬筆收費。
- **跨帳號 / 跨 Region 傳送**：每百萬筆收費。
- **Scheduler**：每月前 1,400 萬次免費，之後每百萬次收費。
- **其他**：Pipes、Archive & Replay、API destinations。

#### SNS
- **發布請求**：每月前 100 萬次免費，之後每百萬次收費（每 64 KB 算一次）。
- **推送**：依目標類型不同價：送到 SQS、Lambda 免費；HTTP、email 每 10 萬次收費；**SMS 依國家每則收費，最貴**。

#### SES
- ✅ **寄出 email**：依**收件人數**每 1,000 位計費（`Recipients-EC2`：從 EC2 / ECS 寄出）。
- **附件**：依附件的 GB 計費。
- **收信**：每 1,000 封 ＋ 依信件大小計費。
- **其他**：dedicated IP（每月）、Virtual Deliverability Manager。

#### Step Functions
- **Standard workflow**：依**狀態轉換次數**，每月前 4,000 次免費。
- **Express workflow**：依執行次數 ＋ 執行時間 × 記憶體。
- 被呼叫的服務（Lambda、ECS 等）另外計費。

#### X-Ray
- **記錄 trace**：每月前 10 萬筆免費，之後每百萬筆收費。
- **讀取 / 掃描 trace**：每月前 100 萬筆免費，之後每百萬筆收費。

#### Cost Explorer
- **Console**：免費。
- ✅ **API**：**每次請求 $0.01**（腳本、第三方成本工具、AI 工具查詢都算）。
- **每小時粒度資料**：開啟後依每月的用量記錄數收費。

## 3. 從帳單看到的重點

| 觀察 | 說明 | 可以怎麼做 |
|---|---|---|
| **Fargate 是最大宗** | vCPU 費用遠高於記憶體費用 | 檢查 task 的 CPU 使用率是否過度配置；評估 **Compute Savings Plans**、ARM（Graviton）、非 prod 用 Fargate Spot |
| **RDS MySQL 8.0 在收 Extended Support 費** | MySQL 8.0 已過 RDS 標準支援期，每個 vCPU 每小時多收一筆 | **升級到 MySQL 8.4** 就不用付這筆費用 |
| **閒置的 public IPv4** | `PublicIPv4:IdleAddress` 表示有 Elastic IP 沒掛在任何資源上 | 找出並釋放閒置的 Elastic IP |
| **NAT Gateway 固定費** | 每個 NAT 每小時都收，不管有沒有流量 | 拉 ECR image、存取 S3 的流量改走 **VPC Endpoint**（S3 Gateway 免費），可以降低 NAT 處理費 |
| **跨 AZ 流量** | `DataTransfer-Regional-Bytes` | 正常的多 AZ 架構一定會有；量大時檢查是否有不必要的跨 AZ 呼叫 |
| **EBS Snapshot** | 快照只會越積越多 | 用 **Data Lifecycle Manager** 或 AWS Backup 設保留期限 |
| **WAF 兩組各自收費** | Regional（ALB）和 Global（CloudFront）各一組 web ACL | 如果所有流量都經過 CloudFront，**且 ALB 只允許 CloudFront 連入**（例如 security group 用 CloudFront 的 managed prefix list），可以評估只保留 CloudFront 那組 |
