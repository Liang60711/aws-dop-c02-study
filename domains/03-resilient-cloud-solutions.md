# Domain 3：Resilient Cloud Solutions（15%）

> 重點：**高可用架構**、**Auto Scaling 細節**、**DR 四種策略**、**多區域資料層**。

## 1. DR 策略

| 策略 | RPO / RTO | 成本 | 說明 |
|---|---|---|---|
| Backup & Restore | 小時級 | 最低 | 只保留備份（AWS Backup、S3 CRR），災難時重建 |
| Pilot Light | 數十分鐘 | 低 | 核心資料持續複寫，運算資源關閉或極小，災難時啟動與擴展 |
| Warm Standby | 分鐘級 | 中 | 縮小版完整環境持續運行，災難時擴展 |
| Multi-site Active/Active | 近乎 0 | 最高 | 多區域同時服務流量 |

## 2. 運算層

### Auto Scaling Group
- **Health check type**：預設只看 EC2 status check；搭配 ELB 時應改成 `ELB`，應用程式掛掉才會被替換。
- **Lifecycle hooks**：`Pending:Wait`（啟動前設定）、`Terminating:Wait`（終止前取日誌、drain）；搭配 EventBridge → Lambda / SSM Automation，完成後呼叫 `CompleteLifecycleAction`。
- **Scaling policies**：Target tracking（最常用）、Step、Simple、Scheduled、**Predictive**。
- **Warm pools**：預先初始化的執行個體，縮短擴展時間。
- **Instance refresh**：滾動替換執行個體（換 AMI / launch template），可設 minimum healthy percentage 與 checkpoint。
- **Termination policies**：預設先平衡 AZ，再挑最舊 launch template/configuration 的執行個體。
- 有狀態 session 應外部化到 **ElastiCache / DynamoDB**。

### 負載平衡
- ALB：L7、path/host routing、weighted target groups（可做 blue/green / canary）。
- NLB：L4、固定 IP、極低延遲。
- **Cross-zone load balancing**、**connection draining**（deregistration delay）。

## 3. 資料層

| 服務 | 高可用 / DR 機制 |
|---|---|
| RDS | Multi-AZ（同步、自動 failover）、Read Replica（非同步、可跨區域、可手動 promote） |
| Aurora | 6 份副本 / 3 AZ；Aurora Replicas 自動 failover；**Global Database**（跨區域 RPO 約 1 秒、RTO 約 1 分鐘） |
| DynamoDB | **Global Tables**（多區域 active-active）、PITR、On-demand backup |
| S3 | CRR / SRR（只複寫**新物件**；既有物件要用 **S3 Batch Replication**）、Versioning（複寫的前提）、RTC（15 分鐘 SLA） |
| ElastiCache | Redis/Valkey Multi-AZ 自動 failover、Global Datastore |
| EFS | 跨區域 replication |

## 4. 網路與流量

- **Route 53 routing policy**：Failover（主/備 + health check）、Latency、Weighted、Geolocation、Geoproximity、Multivalue。
- **Health checks**：endpoint、calculated、依 CloudWatch alarm。
- **AWS Global Accelerator**：anycast IP，跨區域快速 failover（不受 DNS TTL 影響）。
- **CloudFront origin failover**：origin group（主/次 origin）。

## 5. 其他

- **AWS Backup**：集中備份政策、跨帳號/跨區域複製、Vault Lock（WORM）。
- **AWS Elastic Disaster Recovery (DRS)**：區塊層級持續複寫，適合 lift-and-shift 的伺服器 DR。
- **AWS Resilience Hub**：評估應用程式是否符合 RTO/RPO。
- **AWS Fault Injection Service (FIS)**：混沌工程實驗。

## 6. 考試關鍵字 → 答案

- 「應用程式掛掉但 EC2 仍在運行，ASG 沒替換」→ health check type 改 `ELB`
- 「終止前要上傳 log」→ Lifecycle hook `Terminating:Wait`
- 「跨區域 DB，RPO 秒級、RTO 分鐘級」→ Aurora Global Database
- 「多區域同時寫入」→ DynamoDB Global Tables
- 「複寫既有 S3 物件」→ S3 Batch Replication
- 「區域故障時 DNS 自動切到備援」→ Route 53 failover routing + health check
- 「RTO 分鐘級但預算有限」→ Warm standby（比 active/active 便宜）

## 7. 動手實作

- **Lab 3-1**：ASG + ALB，health check type 設為 ELB；加一個 `Terminating:Wait` lifecycle hook，用 EventBridge + Lambda 處理後 complete。
- **Lab 3-2**：Route 53 failover routing（primary ALB + S3 靜態站 secondary），停掉 primary 觀察切換。
