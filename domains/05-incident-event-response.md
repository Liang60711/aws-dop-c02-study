# Domain 5：Incident and Event Response（14%）

> 重點：**事件驅動自動化**（EventBridge）、**自動修復**（Config + SSM Automation）、**故障排除**。

## 1. Amazon EventBridge

- 事件來源：AWS 服務事件、CloudTrail API 呼叫（`AWS API Call via CloudTrail`）、自訂應用程式、SaaS partner。
- **Rule** = event pattern 或 schedule → target（Lambda、SNS、SQS、Step Functions、SSM Automation、CodePipeline、ECS task……）。
- **跨帳號 / 跨區域**：把事件送到另一個帳號或區域的 event bus（目標 bus 需 resource policy）。
- **Input transformer**：重組送給 target 的內容。
- **Archive & Replay**：保存並重播事件。
- **EventBridge Scheduler**：取代 cron 型 rule，支援時區與一次性排程。
- **EventBridge Pipes**：來源 → filter → enrichment → target 的點對點整合。

## 2. 自動修復模式

```
偵測                  → 路由          → 修復
AWS Config rule       → (內建)        → SSM Automation runbook（auto remediation）
GuardDuty finding     → EventBridge   → Lambda / Step Functions（隔離 EC2、停用金鑰）
Security Hub finding  → EventBridge   → Custom action / Automation rules
AWS Health event      → EventBridge   → Lambda / SNS（排程維護、EC2 retirement）
CloudWatch alarm      → SNS / EC2 action / SSM OpsItem
```

- **AWS Config**：managed / custom rules（Lambda 或 Guard）、conformance packs、**aggregator**（多帳號多區域彙整）、remediation（手動或自動，使用 SSM Automation 文件）。
- **AWS Health**：帳號層級事件（排程維護、服務事件）；組織層級 Health view；透過 EventBridge 自動化處理。

## 3. 事故管理

- **SSM Incident Manager**：response plan、on-call 輪值與升級（escalation）、runbook、post-incident analysis。
- **SSM OpsCenter**：彙整 OpsItems（可由 CloudWatch alarm、EventBridge 建立）。
- **Amazon DevOps Guru**：以 ML 偵測營運異常並提供建議。

## 4. 非同步處理與錯誤處理

- **Lambda async invocation**：重試 2 次 → **Destinations**（on-success / on-failure）或 DLQ。
- **SQS**：visibility timeout、DLQ（`maxReceiveCount`）、redrive。
- **SNS**：subscription 層級 DLQ、message filtering。
- **Step Functions**：`Retry` / `Catch`，適合有補償邏輯的流程。

## 5. 常見故障排除

| 情境 | 排查方向 |
|---|---|
| CodeDeploy 部署失敗 | `/opt/codedeploy-agent/deployment-root/deployment-logs/`、agent 是否運行、instance profile 權限、appspec hook 腳本 exit code |
| 第一次部署 ApplicationStop 失敗 | 舊版本腳本不存在或有錯 → `--ignore-application-stop-failures` |
| ECS task 一直停止 | `describe-tasks` 的 `stoppedReason`、container exit code、awslogs、health check 設定、記憶體不足（OOM） |
| ECS task 無法拉 image | execution role 權限、private subnet 需 NAT 或 ECR VPC endpoints（`ecr.api`、`ecr.dkr`、S3 gateway） |
| CloudFormation `UPDATE_ROLLBACK_FAILED` | 修正造成失敗的資源後 `ContinueUpdateRollback`（必要時 skip resources） |
| Lambda timeout / throttle | CloudWatch `Duration`、`Throttles`；reserved / provisioned concurrency |
| ASG 不斷啟動又終止 | health check grace period 太短、user data 失敗、ELB health check 路徑錯誤 |

## 6. 考試關鍵字 → 答案

- 「EC2 狀態變化時通知」→ EventBridge rule（EC2 state-change notification）→ SNS
- 「發現開放 0.0.0.0/0:22 自動關閉」→ Config rule + SSM Automation auto remediation
- 「GuardDuty 發現被入侵的 EC2，自動隔離」→ EventBridge → Lambda（換成隔離用 SG、建立 EBS snapshot）
- 「得知 AWS 排程維護並自動處理」→ AWS Health events + EventBridge
- 「on-call 升級與事故 runbook」→ SSM Incident Manager
- 「Lambda 非同步呼叫失敗要保留事件」→ Lambda Destinations（on-failure）/ DLQ

## 7. 動手實作

- **Lab 5-1**：Config managed rule `restricted-ssh` + 自動修復 runbook `AWS-DisableIncomingSSHOnPort22`；手動開 22 port 觀察修復。
- **Lab 5-2**：EventBridge rule 捕捉 `AWS API Call via CloudTrail` 的 `DeleteBucket` 事件 → SNS 通知。
