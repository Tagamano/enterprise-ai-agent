# 個人專案貢獻說明

本專案由一名學生負責規劃、操作驗證與成果提交，開發過程使用 ChatGPT 和 Codex 協助。以下按可核對的工作區分責任，未估算人工作業或 AI 生成比例。

| 工作 | 作者實際參與 | AI 輔助與可核對產物 |
| --- | --- | --- |
| 需求與系統設計 | 選定企業 IT 維運情境，要求本機模型、真實 MCP 搜尋、可追溯引用及人工確認 | 協助設計及實作 [Agent](src/enterprise_ai_agent/agent.py)、[MCP](src/enterprise_ai_agent/mcp_server.py)、[向量檢索](src/enterprise_ai_agent/rag.py) 和[工單流程](src/enterprise_ai_agent/tickets.py) |
| 評估與改善 | 提供固定十題，先操作網頁，再執行基準與改善後評估。指出網頁引用和 0% 嚴格通過率的落差，要求保留原始結果 | 協助建立[評估集](evaluation/cases.json)與[評估程式](src/enterprise_ai_agent/evaluate.py)，分析失敗案例、改善提示和後端規則，整理[前後結果](docs/EVAL.md) |
| 部署與回歸 | 啟動 Compose，確認服務健康及 MCP、RAG 查詢，回報三個建單誤路由案例並要求保留人工批准 | 協助撰寫 [Compose](compose.yaml)、修復意圖判斷，新增[回歸測試](tests/test_tickets.py)並執行完整本機測試 |
| 自動化與交付 | 確認 GitHub 雲端 CI 的 Compose 檢查與測試通過，指定交付文件及證據保存範圍 | 協助撰寫[工作流程](.github/workflows/ci.yml)、檢查設定、整理 [README](README.md)、[治理文件](docs/GOVERNANCE.md)及[展示清單](docs/evidence/README.md) |

作者負責最終核對與展示。工單修復後另存[最終十題評估](docs/evidence/final-24ae37d/README.md)。明確建單的行為另由工單回歸測試覆蓋，待確認、批准與取消的實機截圖見[展示證據索引](docs/evidence/README.md)。作者已錄製並上傳[期末展示影片（YouTube）](https://youtu.be/NeYYeyhM7f4)。工具使用與限制另見 [AI 使用揭露](docs/AI_USAGE.md)。
