# 展示證據索引

## 正式評估

| 階段 | 原始執行紀錄 | 分項分析 | 嚴格通過 |
| --- | --- | --- | --- |
| Baseline 改善前 | [eval-before.json](eval-before.json) | [六項指標](eval-before-analysis.json) | 0/10 |
| Step 7B 改善後 | [eval-after.json](eval-after.json) | [六項指標](eval-after-analysis.json) | 7/10 |
| Step 8C 修復後[最終版本](final-24ae37d/README.md) | [eval-after.json](final-24ae37d/eval-after.json) | [六項指標](final-24ae37d/eval-after-analysis.json) | 9/10 |

以題號核對原始檔的 `answer`、`steps`、`failure_reasons`、`elapsed_ms` 與分析檔的逐題判定。[評估報告](../EVAL.md) 提供跨平台驗證方式。請勿原地重跑或覆寫正式證據。

## 評分項目與展示取證

| 項目 | 現有證據 | 建議展示 |
| --- | --- | --- |
| S1 Agent 與工具（12 分） | [Agent](../../src/enterprise_ai_agent/agent.py)、[MCP Server](../../src/enterprise_ai_agent/mcp_server.py)、[工單測試](../../tests/test_tickets.py) | 展示模型與工具順序、各 5 次上限及 MCP stdio。要求跳過確認仍出現草稿，批准後取得編號。另提一筆取消，核對工單未增加。 |
| S2 RAG 與小型評估（8 分） | [向量檢索](../../src/enterprise_ai_agent/rag.py)、[固定十題](../../evaluation/cases.json)及上表結果 | 對照檢索段落、正文引用與來源卡片，再展示範圍外拒答。 |
| S3 一次自我改進（8 分） | [失敗分析與修改](../EVAL.md)及三階段 JSON | 由 Baseline 的 Q3 空白回答追到 Step 7B 改善結果，並說明未通過題目與耗時。 |
| S4 容器化與 CI（8 分） | [Compose](../../compose.yaml)、[24ae37d 成功紀錄](https://github.com/Tagamano/enterprise-ai-agent/actions/runs/51304132103) | 展示 `docker compose ps -a` 的服務健康狀態、初始化結束碼與兩個模型，再展示 CI 測試摘要。 |
| S5 文件及治理（4 分） | [啟動與架構](../../README.md)、[治理](../GOVERNANCE.md)、[AI 使用](../AI_USAGE.md)、[貢獻](../../CONTRIBUTIONS.md) | 展示 Mermaid 架構圖、權限、風險及紀錄保存限制。 |
| S6 發表（10 分） | 影片尚未錄製 | 錄製完整任務 Demo，補上可觀看的影片連結。 |

本目錄尚無截圖。Docker 健康與查詢由作者先前回報。取證時標註日期、版本與環境，僅用模擬資料，遮蔽 Cookie、私人路徑、個資與憑證。
