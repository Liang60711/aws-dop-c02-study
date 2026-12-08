# Domain 3：Resilient Cloud Solutions 練習題

> 先作答，再展開答案。也可以用 `python tools/quiz.py --domain 3` 刷題。

### Q1
一個全球性電商使用 Aurora MySQL 於 us-east-1。業務要求區域性災難時 RPO 小於 1 秒、RTO 小於 1 分鐘，並且希望在其他區域提供低延遲讀取。應該採用哪個方案？

- A. Aurora 跨區域 read replica（binlog replication）
- B. Aurora Global Database，於次要區域建立 secondary cluster
- C. 每小時建立 snapshot 並複製到其他區域
- D. 使用 AWS DMS 持續複寫到另一個區域的 RDS MySQL

<details><summary>答案</summary>

**答案：B**

Aurora Global Database 使用儲存層級複寫，典型延遲小於 1 秒，次要區域可在約 1 分鐘內被 promote，同時提供次要區域的本地讀取。A 與 D 的複寫延遲與 failover 時間較長，C 的 RPO 是小時級。

</details>

### Q2
一個應用程式在 ALB 後方的 Auto Scaling group 中執行。有時應用程式程序卡住、對 HTTP 請求無回應，但 EC2 執行個體本身仍正常運行，ASG 沒有替換它。應該怎麼解決？

- A. 增加 ASG 的最小容量
- B. 將 ASG 的 health check type 從 EC2 改為 ELB，並設定合適的 health check grace period
- C. 建立 CloudWatch alarm 監控 CPU，觸發 reboot
- D. 啟用 ALB 的 cross-zone load balancing

<details><summary>答案</summary>

**答案：B**

ASG 預設只依 EC2 status check 判斷健康，應用程式層故障不會被偵測。改為 ELB health check 後，target 被 ALB 判定不健康時，ASG 就會替換該執行個體。

</details>

### Q3
Auto Scaling group 縮容時，執行個體上尚未上傳的應用程式日誌會隨之遺失。團隊希望在執行個體終止前把日誌上傳到 S3。最合適的做法是？

- A. 在 ASG 加上 `autoscaling:EC2_INSTANCE_TERMINATING` lifecycle hook，透過 EventBridge 觸發 SSM Automation（或 Run Command）上傳日誌，完成後呼叫 `CompleteLifecycleAction`
- B. 停用 ASG 的 scale-in
- C. 設定 EC2 的 shutdown behavior 為 stop
- D. 在 crontab 每小時上傳日誌

<details><summary>答案</summary>

**答案：A**

Terminating lifecycle hook 會讓執行個體停在 `Terminating:Wait`，給予時間執行清理工作，完成後回報繼續終止。D 仍會遺失最後一小時的日誌；C 對 ASG 終止無效。

</details>

### Q4
公司要為核心應用程式建立 DR 方案。要求 RTO 約 10 分鐘、RPO 數分鐘以內，但希望成本盡量低於 active/active。最適合哪種 DR 策略？

- A. Backup & Restore
- B. Pilot Light
- C. Warm Standby
- D. Multi-site active/active

<details><summary>答案</summary>

**答案：C**

Warm Standby 在 DR 區域持續運行一個縮小版的完整環境，災難時只需擴展與切換流量，RTO 可達分鐘級。Pilot Light 需要先啟動運算資源，RTO 通常為數十分鐘以上；Backup & Restore 為小時級；Active/active 成本最高。

</details>

### Q5
網站主要部署在 ap-northeast-1，備援站台在 ap-southeast-1。主區域不可用時，必須自動將使用者導到備援站台。最合適的做法是？

- A. Route 53 weighted routing，各 50%
- B. Route 53 failover routing，primary 記錄關聯 health check，secondary 記錄指向備援站台
- C. Route 53 latency routing，不設定 health check
- D. 手動修改 DNS 記錄

<details><summary>答案</summary>

**答案：B**

Failover routing 搭配 health check，在 primary 不健康時自動回應 secondary 記錄。A、C 沒有主備語意，C 缺少 health check 也無法避開故障區域。

</details>

### Q6
公司已在 S3 bucket 中存放數百萬個物件，現在新增了跨區域複寫（CRR）規則，發現只有新上傳的物件會被複寫。要將既有物件也複寫到目的區域，最有效率的方式是？

- A. 寫腳本逐一複製物件
- B. 使用 S3 Batch Replication 複寫既有物件
- C. 刪除再重新建立 CRR 規則
- D. 啟用 S3 Transfer Acceleration

<details><summary>答案</summary>

**答案：B**

CRR 只會複寫規則建立後的新物件。S3 Batch Replication 可以複寫既有物件、先前複寫失敗的物件，或複寫到新增的目的地。

</details>

### Q7
一個 Web 應用程式在 ASG 中執行，使用者 session 存放於執行個體的記憶體。每次 scale-in 或替換執行個體時，部分使用者會被登出。下列哪兩個方案**各自都能**解決此問題？（選兩項）

- A. 將 session 外部化到 ElastiCache（Redis/Valkey）
- B. 將 session 外部化到 DynamoDB
- C. 啟用 ALB sticky session 並關閉 Auto Scaling
- D. 將 session 存放在 EBS volume
- E. 增加執行個體大小

<details><summary>答案</summary>

**答案：A, B**

將 session 狀態移出執行個體（ElastiCache 或 DynamoDB）後，應用程式就變成無狀態，任何執行個體終止都不影響使用者。A 與 B 是兩個可替代的方案，擇一即可，不需要同時採用。C 的 sticky session 在執行個體終止時仍會遺失 session，且關閉 Auto Scaling 違反彈性需求。

</details>

### Q8
行動遊戲後端使用 DynamoDB，需要在美國、歐洲、亞洲三個區域讓玩家就近**讀寫**，並在任一區域故障時仍可服務。最合適的方案是？

- A. DynamoDB Global Tables
- B. DynamoDB Streams + Lambda 自行複寫到其他區域
- C. 每個區域各自獨立的 table，由應用程式決定寫入位置
- D. DynamoDB Accelerator (DAX) 部署於三個區域

<details><summary>答案</summary>

**答案：A**

Global Tables 提供全託管的多區域、多主（multi-active）複寫，任一區域都可讀寫。B 需自行處理衝突與維運；D 只是快取，不負責跨區域複寫。

</details>
