# AWS Certified DevOps Engineer – Professional (DOP-C02) 學習庫

為準備 **AWS Certified DevOps Engineer – Professional (DOP-C02)** 建立的學習架構與練習題庫。

## 考試概要

| 項目 | 內容 |
|---|---|
| 考試代碼 | DOP-C02 |
| 題數 | 75 題（65 題計分 + 10 題不計分） |
| 時間 | 180 分鐘 |
| 題型 | 單選、複選 |
| 及格分數 | 750 / 1000 |
| 費用 | USD 300 |
| 有效期 | 3 年 |

> 考試細節可能異動，報名前請以 [AWS 官方 exam guide](https://aws.amazon.com/certification/certified-devops-engineer-professional/) 為準。

## 考試領域與權重

| # | 領域 | 權重 | 筆記 | 練習題 |
|---|---|---|---|---|
| 1 | SDLC Automation | 22% | [notes](domains/01-sdlc-automation/01-sdlc-automation.md) | [quiz](practice/domain-01.md) |
| 2 | Configuration Management and IaC | 17% | [notes](domains/02-config-management-iac/02-config-management-iac.md) | [quiz](practice/domain-02.md) |
| 3 | Resilient Cloud Solutions | 15% | [notes](domains/03-resilient-cloud-solutions/03-resilient-cloud-solutions.md) | [quiz](practice/domain-03.md) |
| 4 | Monitoring and Logging | 15% | [notes](domains/04-monitoring-logging/04-monitoring-logging.md) | [quiz](practice/domain-04.md) |
| 5 | Incident and Event Response | 14% | [notes](domains/05-incident-event-response/05-incident-event-response.md) | [quiz](practice/domain-05.md) |
| 6 | Security and Compliance | 17% | [notes](domains/06-security-compliance/06-security-compliance.md) | [quiz](practice/domain-06.md) |

## 目錄結構

```
.
├── README.md                 # 本檔：總覽與進度追蹤
├── study-plan.md             # 10 週讀書計畫
├── learning-order.md         # 領域學習順序（對應工作上的藍綠部署）
├── cheatsheets/
│   └── decision-tables.md    # 情境 → 服務 對照速查表
├── domains/                  # 六大領域重點筆記 + 動手實作 (Lab)
├── practice/                 # 各領域練習題（含答案與解析）
└── tools/
    └── quiz.py               # 命令列刷題工具
```

## 使用方式

### 1. 閱讀筆記
先看 [learning-order.md](learning-order.md) 決定領域順序，再依 [study-plan.md](study-plan.md) 的週次，讀 `domains/` 下對應筆記並完成 Lab。

### 2. 在 GitHub 上直接做題
`practice/*.md` 中每題答案都收在可展開的 `<details>` 區塊，先作答再展開。

### 3. 命令列刷題
```bash
python tools/quiz.py                 # 全部題目隨機
python tools/quiz.py --domain 1      # 只練 Domain 1
python tools/quiz.py --count 20      # 隨機 20 題
python tools/quiz.py --wrong         # 只複習先前答錯的題目
python tools/quiz.py --list          # 列出各領域題數
```
答錯的題目會記錄在 `.quiz-wrong.json`（已加入 .gitignore）。

### 4. 新增題目
在 `practice/domain-XX.md` 依既有格式新增即可，`quiz.py` 會自動讀取：

```markdown
### Q9
題目內容（複選題請註明「選兩項」）

- A. 選項
- B. 選項
- C. 選項
- D. 選項

<details><summary>答案</summary>

**答案：B**

解析……

</details>
```

## 進度追蹤

- [ ] Week 1–2：Domain 1 SDLC Automation
- [ ] Week 3：Domain 2 Configuration Management and IaC
- [ ] Week 4：Domain 3 Resilient Cloud Solutions
- [ ] Week 5：Domain 4 Monitoring and Logging
- [ ] Week 6：Domain 5 Incident and Event Response
- [ ] Week 7：Domain 6 Security and Compliance
- [ ] Week 8：總複習 + 錯題整理
- [ ] Week 9：官方 Practice Exam / 模擬考（目標 ≥ 80%）
- [ ] Week 10：弱點補強 → 考試

## 推薦資源

- [官方 Exam Guide (PDF)](https://aws.amazon.com/certification/certified-devops-engineer-professional/)
- [AWS Skill Builder](https://skillbuilder.aws/)：官方 Practice Question Set / Official Practice Exam
- [AWS Well-Architected Framework](https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html)：特別是 Operational Excellence 與 Reliability Pillar
- [AWS Whitepaper: Practicing Continuous Integration and Continuous Delivery on AWS](https://docs.aws.amazon.com/whitepapers/latest/practicing-continuous-integration-continuous-delivery/welcome.html)
- [AWS Whitepaper: Disaster Recovery of Workloads on AWS](https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-workloads-on-aws.html)

> 本庫練習題為自行編寫，用於理解概念，並非官方考題。
