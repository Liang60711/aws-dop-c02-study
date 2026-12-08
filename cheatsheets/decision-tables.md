# 情境 → 服務 速查表

考前一天快速翻閱用。

## 部署

| 情境 | 選擇 |
|---|---|
| 零停機 + 秒級回滾 | Blue/Green（CodeDeploy / Elastic Beanstalk swap URL / ALB weighted TG） |
| 先用小流量驗證 | Canary（CodeDeploy Lambda/ECS、API Gateway canary、ALB weighted TG） |
| 在現有執行個體上部署、不能增加執行個體 | In-place（CodeDeploy EC2：AllAtOnce / HalfAtATime / OneAtATime） |
| CodeDeploy 部署 ECS / Lambda | 沒有 In-place：ECS 只能 Blue/Green，Lambda 用 alias 切流量 |
| 不能增加成本 | Rolling |
| 維持滿載容量 | Rolling with additional batch |
| 部署失敗必須不影響現有執行個體 | Immutable |
| 功能旗標 / 動態設定 | AWS AppConfig |
| 依 alarm 自動回滾 | CodeDeploy deployment group alarms + auto rollback |

## 自動化 / 設定

| 情境 | 選擇 |
|---|---|
| 多帳號多區域部署相同資源 | CloudFormation StackSets |
| 等 EC2 初始化完成 | CreationPolicy + cfn-signal |
| 遠端執行指令（無 SSH） | SSM Run Command |
| 互動式 shell（無 bastion） | SSM Session Manager |
| 持續維持設定狀態 | SSM State Manager |
| 打 patch | SSM Patch Manager + Maintenance Window |
| 自助部署核可的範本 | Service Catalog |
| 新帳號自動化 + 基線 | Control Tower Account Factory / AFT |

## 監控

| 情境 | 選擇 |
|---|---|
| EC2 記憶體 / 磁碟 | CloudWatch agent |
| 日誌 → 指標 | Metric filter |
| 日誌即時串流 | Subscription filter |
| 多個條件組合告警 | Composite alarm |
| 無固定門檻 | Anomaly detection |
| 分散式追蹤 | X-Ray / ADOT |
| 模擬使用者流程 | CloudWatch Synthetics |
| 查詢 S3 上的日誌 | Athena |
| API 呼叫稽核 | CloudTrail（物件層級需開 data events） |

## 事件 / 修復

| 情境 | 選擇 |
|---|---|
| 服務事件觸發動作 | EventBridge rule |
| 設定不合規自動修正 | Config rule + SSM Automation remediation |
| 威脅 → 隔離 | GuardDuty → EventBridge → Lambda |
| AWS 排程維護 | AWS Health → EventBridge |
| 事故 on-call / 升級 | SSM Incident Manager |
| 非同步失敗保留 | Lambda Destinations / DLQ |

## 韌性

| 情境 | 選擇 |
|---|---|
| 跨區域 DB 秒級 RPO | Aurora Global Database |
| 多區域 active-active NoSQL | DynamoDB Global Tables |
| 複寫既有 S3 物件 | S3 Batch Replication |
| DNS failover | Route 53 failover + health check |
| 不受 DNS 快取影響的 failover | Global Accelerator |
| 伺服器層級 DR | AWS Elastic Disaster Recovery |
| 集中備份政策 | AWS Backup（跨帳號 / 跨區域複製） |

## 安全

| 情境 | 選擇 |
|---|---|
| 限制整個帳號能做的事 | SCP |
| 限制委派建立的角色權限 | Permissions boundary |
| 秘密自動輪替 | Secrets Manager |
| 彙整安全發現 | Security Hub |
| 敏感資料探索 | Macie |
| 弱點掃描 | Inspector |
| 跨帳號集中管理 WAF / SG | Firewall Manager |
| 限組織內存取 | `aws:PrincipalOrgID` |
