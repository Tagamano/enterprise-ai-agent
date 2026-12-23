# 展示證據索引

## 已保存的正式評估

| 階段 | 原始執行紀錄 | 分項分析 | 嚴格通過 |
| --- | --- | --- | --- |
| 基準 | [eval-before.json](eval-before.json) | [eval-before-analysis.json](eval-before-analysis.json) | 0/10 |
| Step 7B 改善後 | [eval-after.json](eval-after.json) | [eval-after-analysis.json](eval-after-analysis.json) | 7/10 |

從原始檔的 `results` 依題號查閱 `answer`、`steps`、`failure_reasons` 和 `elapsed_ms`。分析檔的 `metrics` 提供分子、分母與比率，`results` 提供分題判定。可對照[題集](../../evaluation/cases.json)及[報告](../EVAL.md)。請勿為截圖重跑或覆寫正式結果。

## 待補的展示畫面

以下為建議取證清單，檔名皆為預留，目錄目前沒有截圖。S4、S5 依作者提供的課程對應整理，其餘編號為暫列，待與教師原表核對。可將去識別化後的畫面放在本目錄，再補上連結與實際版本。

| 項目 | 建議檔名 | 畫面應能核對的內容 |
| --- | --- | --- |
| S1 | `s1-agent.png` | 網頁輸入、最終回答及側欄實際模型與工具執行順序、狀態和耗時 |
| S2 | `s2-mcp-rag.png` | 同次 SOP 查詢的 MCP stdio 搜尋步驟、RAG 筆數、正文引用與來源卡片。可與 S1 共用畫面。 |
| S2 | `s2-ticket-pending.png`、`s2-ticket-confirm.png`、`s2-ticket-cancel.png` | 使用修復版，要求跳過確認仍出現草稿。批准後有新編號。另提一筆再取消，最近工單清單沒有新增。 |
| S3 | `s3-eval.png` | 並排顯示改善前後分析檔的六項指標或評估報告表格，保留檔名。可另展示 Q7 的上限錯誤。 |
| S4 | `s4-compose.png` | `docker compose ps -a` 顯示兩個 healthy 和初始化成功退出，搭配 `docker compose exec ollama ollama list` 的兩個模型 |
| S4 | `s4-ci.png` | [Actions](https://github.com/Tagamano/enterprise-ai-agent/actions/workflows/ci.yml) 成功執行的提交版本、Compose 驗證及 pytest 摘要。建議另附該次 run 的永久連結。 |
| S5 | `s5-docs.png` | GitHub 渲染後的 Mermaid 架構圖、評估及治理文件連結。若課程接受文件連結，可直接使用原檔。 |
| S6 | `s6-contributions.png` | 暫以 Git 提交歷程、個人貢獻和 AI 使用揭露佐證。若教師另要求影片或簡報，需另行提供。 |

作者已回報 Docker 健康、查詢正常及雲端 CI 通過，這些回報與可下載截圖分開記載。請標註拍攝日期、Git 短版號及執行環境。畫面只用模擬資料，遮蔽 Cookie、私人路徑、個資、憑證與完整工作階段識別碼。
