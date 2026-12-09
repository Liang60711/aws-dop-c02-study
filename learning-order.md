# 學習順序：讀書 × 工作上的藍綠部署

依照「工作上要做的事」排列 6 個領域的順序，讓讀書進度和在 ECS 上實作藍綠部署同步進行。
每週的細部安排請看 [study-plan.md](study-plan.md)；本檔只說明**先讀哪個、為什麼**。

> 背景：工作環境為 AWS ECS，CI/CD 使用 Azure DevOps（ADO），沒有使用 CodePipeline / CodeDeploy。
> 目標：約 12 週後（2027 年 3 月）參加 DOP-C02，並在工作上完成 ECS 藍綠部署。

## 順序總覽

| 順序 | 領域 | 權重 | 為什麼排這裡 | 對應工作上的藍綠部署 |
|---|---|---|---|---|
| 1 | [Domain 1：SDLC Automation](domains/01-sdlc-automation/01-sdlc-automation.md) | 22% | 權重最高，也是藍綠部署的核心 | 設計部署流程、選擇流量切換方式、設定自動回滾 |
| 2 | [Domain 4：Monitoring and Logging](domains/04-monitoring-logging/04-monitoring-logging.md) | 15% | 自動回滾要靠 CloudWatch alarm 觸發 | 定義「部署失敗」：5xx 比例、延遲、健康檢查 |
| 3 | [Domain 2：Configuration Management and IaC](domains/02-config-management-iac/02-config-management-iac.md) | 17% | 把藍綠架構寫成範本，方便重建與審核 | 用 CloudFormation 管理 target group、listener、ECS service |
| 4 | [Domain 3：Resilient Cloud Solutions](domains/03-resilient-cloud-solutions/03-resilient-cloud-solutions.md) | 15% | Auto Scaling、多 AZ、DR 和部署的可用性相關 | 確認切換時的容量、健康檢查與 grace period |
| 5 | [Domain 5：Incident and Event Response](domains/05-incident-event-response/05-incident-event-response.md) | 14% | EventBridge 自動化與排錯 | 部署失敗時的通知與處理流程 |
| 6 | [Domain 6：Security and Compliance](domains/06-security-compliance/06-security-compliance.md) | 17% | 觀念較獨立，最後集中讀 | 部署用 IAM role 權限最小化 |

讀完前兩個領域，藍綠部署需要的知識就大致齊全。

## 各階段重點

### 階段 1：Domain 1 + Domain 4（第 1–4 週）

**讀書重點**
- CodeDeploy 三種平台（EC2/On-Premises、ECS、Lambda）的部署設定與 lifecycle hooks
- ECS 藍綠部署：兩個 target group、production / test listener、`CODE_DEPLOY` deployment controller
- Canary / Linear / All-at-once 的流量切換設定
- 自動回滾：deployment group 綁定 CloudWatch alarm
- 跨帳號 pipeline：客戶自管 KMS key、artifact bucket policy
- CloudWatch metric、alarm、composite alarm、metric filter

**ADO 使用者容易答錯的地方**
- `ApplicationStop` 執行的是**上一個成功版本**的腳本，且第一次部署不會執行
- CodeBuild 放在 VPC 中不會有 public IP，要用 private subnet + NAT
- AWS 受管 KMS key（`aws/s3`）不能跨帳號使用

**實作**
- [ ] 個人帳號：CodePipeline + CodeBuild + CodeDeploy 部署 ECS，含藍綠部署與 alarm 自動回滾（考試版本）
- [ ] 工作測試環境：ECS 內建藍綠部署，ADO 維持更新 ECS service（工作版本）
- [ ] 定義回滾條件：選定 alarm 指標與門檻，和團隊確認

**刷題**：`python tools/quiz.py --domain 1 --domain 4`

### 階段 2：Domain 2（第 5–6 週）

**讀書重點**
- CloudFormation：`CreationPolicy` + `cfn-signal`、`DeletionPolicy`、`UpdateReplacePolicy`、`UpdatePolicy`
- Change set、drift detection、`ContinueUpdateRollback`
- StackSets（service-managed）+ Organizations
- Systems Manager：Patch Manager、Session Manager、Automation

**實作**
- [ ] 把工作上的藍綠架構（ALB、兩個 target group、ECS service）寫成 CloudFormation 範本

**刷題**：`python tools/quiz.py --domain 2`

### 階段 3：Domain 3 + Domain 5（第 7–8 週）

**讀書重點**
- ASG health check（EC2 vs ELB）、lifecycle hook
- DR 四種策略與 RTO / RPO、Aurora Global Database、DynamoDB Global Tables
- EventBridge 規則、Config 自動修復、AWS Health 事件
- 常見排錯：`CannotPullContainerError`、`UPDATE_ROLLBACK_FAILED`

**實作**
- [ ] 部署失敗時，用 EventBridge 送通知（SNS / Teams / Slack）

**刷題**：`python tools/quiz.py --domain 3 --domain 5`

### 階段 4：Domain 6（第 9 週）

**讀書重點**
- SCP、permissions boundary、`aws:PrincipalOrgID`
- Secrets Manager 輪替、KMS key policy
- Security Hub、GuardDuty、Inspector、Macie 的分工

**實作**
- [ ] 檢查部署用 IAM role，移除不需要的權限

**刷題**：`python tools/quiz.py --domain 6`

### 階段 5：總複習與模擬考（第 10–12 週）

- [ ] 全部題目：`python tools/quiz.py`，錯題：`python tools/quiz.py --wrong`
- [ ] AWS Skill Builder 官方 Practice Question Set
- [ ] 完整模擬考 2–3 次（75 題、180 分鐘）
- [ ] **第 10 週檢查點**：模擬考穩定 ≥ 75% 才照原計畫；未達標就延後 1 個月
- [ ] 模擬考穩定 ≥ 80% 再報名

## 成本分析月會備忘

藍綠部署增加的成本主要只有**部署期間新舊 task 並存**的時間：

| 項目 | 增加的成本 |
|---|---|
| ECS task（Fargate） | 部署期間新舊兩組 task 同時運作，bake time 結束後舊的關閉；以秒計費 |
| ALB | 同一個 ALB 加一個 target group，不另外收費 |
| CodeDeploy（部署到 ECS） | 不收費 |
| ECS 內建藍綠部署 | 不另外收費 |

估算公式：

```
每月增加成本 ≈ 每小時 task 費用 × 每次部署新舊並存時數 × 每月部署次數
```

例：平常 4 個 task，並存 30 分鐘，每月部署 20 次 → 每月多跑 4 個 task 共 10 小時。
實際金額以 Cost Explorer 中該服務的 ECS 費用換算。

可一併說明的效益：部署不停機、出錯時可快速切回舊版、減少故障處理時間。

> 正式環境變更請依公司流程申請與審核，並先在測試環境驗證切換與回滾。
