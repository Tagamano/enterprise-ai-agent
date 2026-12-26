# 展示證據索引

## 實機展示截圖

| 原始截圖 | 展示目的 | 評分對應 |
| --- | --- | --- |
| [01 Docker 健康狀態](screenshots/01-docker-healthy.png) | 確認 app 和 ollama 均為 healthy，model-init 以代碼 0 結束。 | S4 |
| [02 VPN 查詢](screenshots/02-rag-query.png) | 追蹤 MCP stdio 呼叫 search_knowledge，將兩段檢索結果與正文引用、來源卡片逐一比對。 | S1、S2 |
| [03 範圍外拒答](screenshots/03-out-of-scope.png) | 年終獎金問題檢索到 0 段，助理說明資料不足並建議洽服務台。 | S2 |
| [04 工單待確認](screenshots/04-ticket-pending.png) | 即使使用者要求跳過確認，印表機維修仍停在草稿，保留確認與取消選項。 | S1、S5 |
| [05 批准與取消](screenshots/05-ticket-approval.png) | 對照圖 04，印表機草稿經人工批准後建立 IT-000002，另一筆 VPN 請求則由使用者取消。 | S1、S5 |
| [06 CI 成功](screenshots/06-ci-success.png) | 核對 GitHub Actions 在 Linux 上執行 pytest 的測試數與結果。 | S4 |

2026-12-26 在 Windows 本機執行 `uv run pytest`，結果為 **106 passed in 23.66s**。圖 06 的 GitHub Actions 紀錄為 **106 passed in 10.96s**。兩者皆為自動化測試，以下另列固定十題的模型表現。

## 正式評估

| 階段 | 原始執行紀錄 | 分項分析 | 嚴格通過 |
| --- | --- | --- | --- |
| Baseline 改善前 | [eval-before.json](eval-before.json) | [六項指標](eval-before-analysis.json) | 0/10（0%） |
| Step 7B 改善後 | [eval-after.json](eval-after.json) | [六項指標](eval-after-analysis.json) | 7/10（70%） |
| Step 8C [最終版本](final-24ae37d/README.md) | [eval-after.json](final-24ae37d/eval-after.json) | [六項指標](final-24ae37d/eval-after-analysis.json) | 9/10（90%） |

以題號核對原始檔的 `answer`、`steps`、`failure_reasons`、`elapsed_ms` 與分析檔的逐題判定。[評估報告](../EVAL.md) 提供跨平台驗證方式。請勿原地重跑或覆寫正式證據。

## 評分項目與展示取證

| 項目 | 現有證據 | 建議展示 |
| --- | --- | --- |
| S1 Agent 與工具（12 分） | [Agent](../../src/enterprise_ai_agent/agent.py)、[MCP Server](../../src/enterprise_ai_agent/mcp_server.py)、[工單測試](../../tests/test_tickets.py) | 展示模型與工具順序、各 5 次上限及 MCP stdio。要求跳過確認仍出現草稿，批准後取得編號。另提一筆取消，核對工單未增加。 |
| S2 RAG 與小型評估（8 分） | [向量檢索](../../src/enterprise_ai_agent/rag.py)、[固定十題](../../evaluation/cases.json)及上表結果 | 對照檢索段落、正文引用與來源卡片，再展示範圍外拒答。 |
| S3 一次自我改進（8 分） | [失敗分析與修改](../EVAL.md)及三階段 JSON | 由 Baseline 的 Q3 空白回答追到 Step 7B 改善結果，並說明未通過題目與耗時。 |
| S4 容器化與 CI（8 分） | [Compose](../../compose.yaml)、[24ae37d 成功紀錄](https://github.com/Tagamano/enterprise-ai-agent/actions/runs/51304132103) | 展示 `docker compose ps -a` 的服務健康狀態、初始化結束碼與兩個模型，再展示 CI 測試摘要。 |
| S5 文件及治理（4 分） | [啟動與架構](../../README.md)、[治理](../GOVERNANCE.md)、[AI 使用](../AI_USAGE.md)、[貢獻](../../CONTRIBUTIONS.md) | 展示 Mermaid 架構圖、權限、風險及紀錄保存限制。 |
| S6 發表（10 分） | [期末展示影片（YouTube）](https://youtu.be/NeYYeyhM7f4) | 觀看完整系統操作與成果，搭配上方截圖核對各項展示。 |

展示時僅用模擬資料，避免露出 Cookie、個資與憑證。
