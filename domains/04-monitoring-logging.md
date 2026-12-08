# Domain 4：Monitoring and Logging（15%）

> 重點：**CloudWatch 全家桶**、**多帳號集中化日誌**、**X-Ray 追蹤**、**CloudTrail**。

## 1. CloudWatch Metrics

- EC2 預設 metrics **不含記憶體與磁碟使用率**，需要安裝 **CloudWatch agent**。
- 細節監控（detailed monitoring）：1 分鐘粒度；高解析度 custom metric：1 秒粒度。
- **Embedded Metric Format (EMF)**：從結構化日誌直接產生 metric（Lambda 常用）。
- **Metric math**、**Metrics Insights**（類 SQL 查詢）。
- **Cross-account observability**：monitoring account + source accounts（OAM sink/link），可集中看 metrics、logs、traces。

## 2. CloudWatch Alarms

| 類型 | 用途 |
|---|---|
| Static threshold | 固定門檻 |
| **Anomaly detection** | 依歷史資料學習的動態區間 |
| **Composite alarm** | 多個 alarm 以 AND/OR 組合，減少告警噪音 |
| Metric math alarm | 以運算結果告警（例如錯誤率 = errors/requests） |

- Alarm actions：SNS、Auto Scaling、EC2 actions（stop/terminate/reboot/recover）、Systems Manager OpsItem / Incident。
- `TreatMissingData`：`missing`、`notBreaching`、`breaching`、`ignore`。

## 3. CloudWatch Logs

- **Metric filter**：從日誌樣式產生 metric（例如計算 `ERROR` 數量）。
- **Subscription filter**：即時串流到 Lambda、Kinesis Data Streams、Data Firehose、OpenSearch。
- **跨帳號集中化**：source 帳號的 subscription filter → central 帳號的 **destination**（背後是 Kinesis Data Streams / Firehose）→ S3 / OpenSearch。
- **Logs Insights**：互動式查詢語言。
- **Export to S3**：批次（非即時，`CreateExportTask`）。
- **Retention**：預設永久保存，應設定 retention 控制成本。
- **Data protection policy**：遮蔽敏感資料（PII）。
- Live Tail：即時查看日誌。

## 4. 追蹤與應用程式監控

- **AWS X-Ray**：service map、trace、segment / subsegment；annotations（可索引）vs metadata（不可索引）；需要 X-Ray daemon 或 **AWS Distro for OpenTelemetry (ADOT)**。
- **CloudWatch Application Signals / ServiceLens**：整合 metrics + traces + logs 的服務視角。
- **CloudWatch Synthetics**：canary 腳本模擬使用者行為。
- **CloudWatch RUM**：前端真實使用者監控。
- **Container Insights**：ECS / EKS 的 cluster、service、task 層級指標。
- **Lambda Insights**：Lambda 執行環境指標。

## 5. CloudTrail

- **Management events**：預設記錄；**Data events**（S3 object、Lambda invoke 等）需要另外啟用。
- **Organization trail**：在 management account（或 delegated admin）建立，自動涵蓋所有成員帳號。
- **Log file integrity validation**：digest 檔驗證日誌是否被竄改。
- **CloudTrail Lake**：以 SQL 查詢事件，可長期保存。
- **CloudTrail Insights**：偵測 API 呼叫量異常。
- 90 天內的 management events 可直接在 Event history 查詢。

## 6. 其他日誌來源

| 來源 | 存放位置 | 查詢方式 |
|---|---|---|
| VPC Flow Logs | CloudWatch Logs / S3 / Firehose | Logs Insights / Athena |
| ALB access logs | S3 | Athena |
| CloudFront logs | S3 / real-time logs → Kinesis | Athena |
| S3 server access logs | S3 | Athena |
| Route 53 query logs | CloudWatch Logs | Logs Insights |

## 7. 考試關鍵字 → 答案

- 「監控 EC2 記憶體」→ CloudWatch agent
- 「計算日誌中 ERROR 的次數並告警」→ Metric filter + Alarm
- 「多帳號日誌近即時集中到 S3」→ Subscription filter → cross-account destination → Firehose → S3
- 「減少告警噪音，同時滿足多個條件才告警」→ Composite alarm
- 「流量有週期性，無法設固定門檻」→ Anomaly detection alarm
- 「微服務延遲瓶頸」→ X-Ray / ADOT
- 「誰刪了 S3 物件」→ CloudTrail **data events**（需事先啟用）
- 「查詢 S3 上的 ALB log」→ Athena

## 8. 動手實作

- **Lab 4-1**：在 EC2 安裝 CloudWatch agent 收集記憶體與應用程式日誌；建立 metric filter + alarm → SNS。
- **Lab 4-2**：建立兩個帳號間的 cross-account log destination（Kinesis Data Streams → Firehose → S3），用 Athena 查詢。
