# 10 週讀書計畫

每週約 8–10 小時。原則：**先讀筆記 → 做 Lab → 刷題 → 整理錯題**。

> 已有日常 IaC / pipeline / 監控經驗的部分可以加速；重點放在 **AWS 原生工具**（CodePipeline、CodeDeploy、CloudFormation、Systems Manager）與 **多帳號治理**。

| 週 | 主題 | 閱讀 | 實作 | 刷題 |
|---|---|---|---|---|
| 1 | CI/CD 基礎：CodeCommit/CodeBuild/CodePipeline/CodeArtifact | [Domain 1](domains/01-sdlc-automation/01-sdlc-automation.md) 前半 | Lab 1-1、1-2 | — |
| 2 | 部署策略：CodeDeploy（EC2/Lambda/ECS）、跨帳號 Pipeline | [Domain 1](domains/01-sdlc-automation/01-sdlc-automation.md) 後半 | Lab 1-3、1-4 | `--domain 1` |
| 3 | CloudFormation 進階、StackSets、Systems Manager、Control Tower | [Domain 2](domains/02-config-management-iac/02-config-management-iac.md) | Lab 2-1 ~ 2-3 | `--domain 2` |
| 4 | 高可用、Auto Scaling、DR 策略、多區域資料庫 | [Domain 3](domains/03-resilient-cloud-solutions/03-resilient-cloud-solutions.md) | Lab 3-1、3-2 | `--domain 3` |
| 5 | CloudWatch（Logs/Metrics/Alarms）、X-Ray、集中化日誌 | [Domain 4](domains/04-monitoring-logging/04-monitoring-logging.md) | Lab 4-1、4-2 | `--domain 4` |
| 6 | EventBridge、Config 自動修復、Incident Manager | [Domain 5](domains/05-incident-event-response/05-incident-event-response.md) | Lab 5-1、5-2 | `--domain 5` |
| 7 | IAM 進階、SCP、Security Hub、GuardDuty、KMS | [Domain 6](domains/06-security-compliance/06-security-compliance.md) | Lab 6-1、6-2 | `--domain 6` |
| 8 | 總複習 | [速查表](cheatsheets/decision-tables.md) | — | `python tools/quiz.py` 全部 + `--wrong` |
| 9 | 模擬考 | Skill Builder Official Practice Exam | — | 限時 180 分鐘 |
| 10 | 弱點補強 → 考試 | 錯題對應的官方文件 | — | `--wrong` 直到清空 |

## 作答技巧

1. **先看最後一句**：題目真正問的是「最少營運負擔」、「最低成本」、「最快 RTO」還是「最安全」。
2. **偏好託管服務**：題目要求 *least operational overhead* 時，通常選 AWS 原生託管方案，而不是自建 EC2 + 腳本。
3. **刪去法**：Pro 題常有兩個選項技術上可行，差別在於是否完全滿足所有條件（跨帳號、自動化、即時性）。
4. **時間分配**：平均每題約 2.4 分鐘；超過 3 分鐘先標記（Flag）跳過。
5. **複選題**：題目會明確寫「Choose TWO / THREE」，必須全對才得分。
