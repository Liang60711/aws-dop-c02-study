# Domain 4：Monitoring and Logging 練習題

> 先作答，再展開答案。也可以用 `python tools/quiz.py --domain 4` 刷題。

### Q1
公司有 30 個 AWS 帳號，資安團隊要求所有帳號的應用程式日誌（CloudWatch Logs）**近即時**集中到 Log Archive 帳號的 S3 bucket。營運負擔最低的方案是？

- A. 每個帳號每天執行 `CreateExportTask` 匯出到 S3
- B. 在 Log Archive 帳號建立 CloudWatch Logs destination（背後為 Data Firehose → S3），各帳號的 log group 建立 subscription filter 指向該 destination
- C. 在每台 EC2 安裝腳本直接上傳日誌到 S3
- D. 使用 CloudTrail 收集應用程式日誌

<details><summary>答案</summary>

**答案：B**

Subscription filter + cross-account destination 是 CloudWatch Logs 跨帳號近即時串流的標準做法。A 的 export task 為批次作業，非近即時；D 的 CloudTrail 只記錄 API 呼叫。

</details>

### Q2
維運團隊想監控 EC2 執行個體的記憶體使用率與磁碟空間，並在超過 80% 時告警。應該怎麼做？

- A. 啟用 EC2 detailed monitoring
- B. 在執行個體安裝 CloudWatch agent 收集記憶體與磁碟指標，再建立 CloudWatch alarm
- C. 使用 CloudTrail 監控
- D. 使用 VPC Flow Logs

<details><summary>答案</summary>

**答案：B**

EC2 預設（含 detailed monitoring）的指標都來自 hypervisor，無法看到 OS 內的記憶體與檔案系統使用率，必須安裝 CloudWatch agent。

</details>

### Q3
應用程式日誌寫入 CloudWatch Logs。團隊希望當日誌中出現 `ERROR` 的次數在 5 分鐘內超過 10 次時收到通知。最簡單的方式是？

- A. 建立 metric filter 比對 `ERROR` 並產生 custom metric，再建立 CloudWatch alarm 送 SNS
- B. 使用 Lambda 每 5 分鐘以 Logs Insights 查詢並發送通知
- C. 將日誌匯出到 S3 並使用 Athena 查詢
- D. 啟用 CloudWatch Contributor Insights

<details><summary>答案</summary>

**答案：A**

Metric filter 是將日誌樣式轉換成指標的原生功能，搭配 alarm 即可，無需自建程式。B 可行但需要維護程式碼；C 非即時。

</details>

### Q4
值班人員抱怨告警太多：CPU 偏高時常是正常的批次作業。團隊希望**只有**在 CPU 偏高**且** ALB 5xx 錯誤率也偏高時才發出通知。最合適的做法是？

- A. 提高 CPU alarm 的門檻
- B. 建立 composite alarm，規則為兩個既有 alarm 的 AND，只讓 composite alarm 發送 SNS 通知
- C. 刪除 CPU alarm
- D. 使用 anomaly detection 取代 CPU alarm

<details><summary>答案</summary>

**答案：B**

Composite alarm 可以把多個 alarm 以 AND/OR 組合，只在條件同時成立時觸發動作，正是用來降低告警噪音的功能。

</details>

### Q5
某 API 的請求量有明顯的日夜與週末週期，固定門檻的 alarm 常在離峰時漏報、尖峰時誤報。最合適的告警方式是？

- A. 設定兩個不同門檻的 alarm，依時段手動啟用
- B. 使用 CloudWatch anomaly detection 建立 alarm，依學習出的預期範圍告警
- C. 改用 Route 53 health check
- D. 使用 CloudTrail Insights

<details><summary>答案</summary>

**答案：B**

Anomaly detection 以歷史資料建模（含季節性），產生動態的預期範圍，適合有週期性的指標。CloudTrail Insights 偵測的是 API 呼叫量異常，不是應用程式指標。

</details>

### Q6
資安團隊需要調查是誰刪除了某個 S3 bucket 中的特定物件。帳號有一個使用預設設定建立的 CloudTrail trail，但在 trail 寫到 S3 的日誌與 CloudTrail Event history 中都找不到 `DeleteObject` 事件。原因是？

- A. CloudTrail 不記錄 S3 相關操作
- B. `DeleteObject` 屬於 data event，預設不會被記錄，需要在 trail 中啟用 S3 data events
- C. Event history 只保留 7 天
- D. 必須啟用 S3 Transfer Acceleration

<details><summary>答案</summary>

**答案：B**

CloudTrail 預設只記錄 management events（例如 `DeleteBucket`），物件層級操作（`GetObject`、`PutObject`、`DeleteObject`）屬於 data events，必須明確啟用。Event history 保留 90 天的 management events，所以 C 錯誤。

補充兩個常考細節：
- **Event history 只顯示 management events。** 即使 trail 啟用了 data events，`DeleteObject` 也不會出現在 Event history，只會出現在 trail 送到 S3 / CloudWatch Logs 的日誌，或 CloudTrail Lake。
- **Data events 只從啟用後開始記錄**，無法回溯查詢啟用前的刪除操作。

</details>

### Q7
一個由十多個微服務（ECS + Lambda）組成的系統偶爾出現高延遲，團隊無法判斷是哪一段服務造成。最合適的工具是？

- A. VPC Flow Logs
- B. AWS X-Ray（或 AWS Distro for OpenTelemetry）進行分散式追蹤，查看 service map 與 trace
- C. CloudTrail
- D. AWS Config

<details><summary>答案</summary>

**答案：B**

X-Ray / ADOT 可追蹤單一請求在各服務間的路徑與耗時，service map 能直接看出延遲集中在哪一段。

</details>

### Q8
ALB access logs 已啟用並存放於 S3。團隊需要不定期以 SQL 分析特定時段的請求來源 IP 與回應碼，且不想維運任何伺服器。最合適的工具是？

- A. Amazon Athena
- B. 在 EC2 上架設 ELK
- C. CloudWatch Logs Insights
- D. Amazon Redshift 叢集

<details><summary>答案</summary>

**答案：A**

Athena 是無伺服器的查詢服務，可直接以 SQL 查詢 S3 上的 ALB logs，按掃描量計費。ALB access logs 存於 S3 而非 CloudWatch Logs，所以 C 不適用。

</details>
