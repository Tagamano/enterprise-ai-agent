# Step 8C 工單修復後的獨立評估

2026-12-24 08:01:57 UTC 開始，十題依序各執行一次，嚴格通過 **9/10**。Q1 只有引用，Q2–Q10 通過。見[原始紀錄](eval-after.json)、[六項指標](eval-after-analysis.json)及[三階段比較與驗證方法](../../EVAL.md)。

| 環境 | 本次紀錄 |
| --- | --- |
| Git | `24ae37d633a81b3d2ef4f0f6079265df760dfe66`，含 `7433300` 的工單修復 |
| 執行環境 | Windows x64 build 26300，Python 3.11.17，專案 .venv，ChromaDB 1.5.9 |
| Ollama | 本機 0.40.25，`http://localhost:11434`，評估前以獨立聊天請求確認服務回應 |
| 生成模型與 digest | `qwen2.5:3b` · `357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b` |
| 嵌入模型與 digest | `qwen3-embedding:0.6b` · `ac6da0dfba84a81fdbfbaf330198c33cd77c4cdfc53e8bc50eb581914a15621d` |
| 題集及規則 SHA-256 | `cf3e2a9885a10d0400cba1b7a81ae538ea748cfe88549d92550397a7e7809d61` |

從專案複製 evaluation、knowledge 及基準 eval-before.json 至全新暫存目錄，保持相對路徑。以該目錄為工作目錄，將 CHROMA_PATH 指向其中的 data/chroma。透過原專案虛擬環境的 build-index 重建五份 SOP 的十個段落，執行一次 `evaluate-agent --phase after`。評估器沿用 after 階段名稱，版本由本目錄與提交識別。工單資料庫由評估器暫存。

兩份輸出按原始位元組複製，Git 屬性禁止對新 JSON 轉換換行。下列為 SHA-256。

| 檔案 | SHA-256 |
| --- | --- |
| eval-after.json | `5c6669cff14aa3ecc2003b755e1225f5ad7480c509d6c37953cd84b3378a8c2a` |
| eval-after-analysis.json | `63f90b27a1ce25b5af90c9b47d04bdfb5f001613e280cd377bf9d8b48f32138b` |
