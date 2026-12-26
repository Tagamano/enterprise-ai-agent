# 可自我改進的企業 AI 智慧 IT 維運助理

[![CI](https://github.com/Tagamano/enterprise-ai-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Tagamano/enterprise-ai-agent/actions/workflows/ci.yml)

**enterprise-ai-agent** 是碩士班個人期末專案。員工遇到 VPN 登入失敗時，可能想查處理步驟，也可能要請服務台接手。這兩種需求的授權範圍不同。本專案讓員工查閱有來源的企業 SOP，並在明確要求報修時預覽工單、決定是否送出。

本專案使用五份模擬 SOP 和本機工單，尚未串接真實企業系統。「自我改進」採用固定題集評估、分析失敗案例、人工審查與 AI 輔助修改、再以相同條件驗證的流程。模型權重維持不變，系統不會自行改寫程式或從對話持續訓練。

[評估報告](docs/EVAL.md) · [AI 治理](docs/GOVERNANCE.md) · [AI 使用揭露](docs/AI_USAGE.md) · [個人貢獻](CONTRIBUTIONS.md) · [證據索引](docs/evidence/README.md)

## 期末專案展示影片

[▶ 觀看完整系統操作與成果展示（YouTube）](https://youtu.be/NeYYeyhM7f4)

## 系統架構

```mermaid
flowchart TD
    UI["瀏覽器 HTML / CSS / JavaScript"] -->|提問| API["FastAPI"]
    API --> Loop["Agent Loop 與工具權限檢查"]
    Loop <-->|多輪對話| Chat["Ollama qwen2.5:3b"]
    CLI["命令列單次問答"] -->|generate| Chat
    Loop -->|search_knowledge| Client["MCP Client"]
    Client <-->|stdio| Server["MCP Server 子程序"]
    Server --> RAG["rag.py 向量檢索"]
    RAG --> Embed["Ollama qwen3-embedding:0.6b"]
    RAG --> DB[("ChromaDB")]
    Docs["knowledge/*.md"] --> Build["build-index"]
    Build --> Embed
    Build -->|寫入索引| DB
    Client -->|段落與來源| Loop
    Loop -->|create_ticket| Draft["驗證草稿並暫停"]
    Draft -->|待確認請求| SQL[("SQLite")]
    UI -->|人工確認或取消| Decision["FastAPI 獨立決策端點"]
    Decision -->|核對工作階段與期限| SQL
    Loop -->|回答、步驟或草稿| API
    API --> UI
    Eval["固定十題評估器"] --> Loop
    Eval --> Evidence["原始與分項 JSON"]
```

| 技術 | 專案用途 |
| --- | --- |
| Python 3.11、uv、FastAPI、Uvicorn | 鎖定依賴、提供網頁及 API，以 Pydantic 驗證請求與工具參數 |
| Ollama、httpx | 在本機或容器中生成回答與嵌入向量，設定逾時並檢查回應 |
| MCP Python SDK、ChromaDB | 以 stdio 呼叫唯讀搜尋工具，按相似度取回文件段落與識別碼 |
| SQLite | 儲存草稿、人工決定、正式工單與事件 |
| Docker Compose、pytest、GitHub Actions | 組合服務、驗證部署設定及自動執行回歸測試 |

## Docker Compose 啟動（CPU）

先啟動 Docker Desktop，使用 Linux 容器與 Compose v2。確認主機的 8000 埠可用，在專案根目錄以 PowerShell 執行以下指令。容器使用 Python 3.11 與 `uv.lock`，不需要另外安裝 Python、Ollama 或 NVIDIA GPU。

```powershell
docker compose up
```

1. Compose 建置 `app`，啟動官方 `ollama/ollama`，等 `ollama list` 健康檢查成功。
2. 一次性服務 `model-init` 透過內部網路檢查模型，缺少時依序下載 `qwen2.5:3b` 和 `qwen3-embedding:0.6b`。首次需連網、數 GB 磁碟空間及下載時間。容器與 Windows 本機 Ollama 分開存放模型。初始化成功後顯示 `Exited (0)` 屬正常行為。
3. 兩個模型就緒後，`app` 每次啟動會先執行 `build-index` 重建索引，成功才啟動 FastAPI。容器內監聽 `0.0.0.0:8000`，主機只開放 [http://localhost:8000](http://localhost:8000)。應用程式和 MCP 子程序使用 `http://ollama:11434`，主機不發布 11434 埠。

### 驗證與停止

保留啟動視窗，在另一個 PowerShell 視窗進入同一目錄。等待 `app` 和 `ollama` 顯示 `healthy`，再檢查模型、首頁及問答。CPU 首次推論可能較慢。

```powershell
docker compose config -q
docker compose ps -a
docker compose exec ollama ollama list
(Invoke-WebRequest -UseBasicParsing http://localhost:8000/).StatusCode
$body = @{ question = "公司 VPN 連線 SOP 是什麼？" } | ConvertTo-Json
$reply = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/chat -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
$reply.answer
$reply.steps | Format-Table name,status,protocol,transport,result_count
$reply.sources | Format-Table id,file,section
```

確認首頁回傳 200，搜尋步驟顯示 MCP 與 stdio，並核對回答與來源。工單確認及取消請在同一瀏覽器工作階段依下方「本機模擬工單」操作。若初始化或索引失敗，用 `docker compose logs --tail 100 ollama model-init app` 查看原因，修復後再執行 `docker compose up`。

回到啟動視窗按 Ctrl+C 停止，再執行 `docker compose down` 移除容器與網路。若修改程式、靜態檔案或 `knowledge/`，使用 `docker compose up --build` 重新建置並啟動。

### 持久化資料

| Named volume | 容器內路徑 | 用途 |
| --- | --- | --- |
| `ollama-models` | `/root/.ollama` | 保存模型，後續啟動會略過已存在的模型 |
| `agent-data` | `/app/data/chroma` | 保存 ChromaDB，啟動時依映像內的文件重新建立集合 |
| `agent-data` | `/app/data/tickets.sqlite3` | 保存 SQLite 草稿、工單與操作紀錄 |

`agent-data` 掛載於 `/app/data`，與主機專案的 `data/` 分開。一般 `docker compose down` 會保留兩個資料卷。**請勿加上 `-v`，除非確定要刪除模型、索引及工單資料。** 持久化資料仍受瀏覽器工作階段限制。

## Windows 本機啟動（PowerShell）

請先安裝 Python 3.11、uv 和 Ollama，啟動 Ollama 後在專案根目錄執行以下指令。已有模型時可略過下載。

```powershell
uv sync
ollama pull qwen2.5:3b
ollama pull qwen3-embedding:0.6b
uv run build-index
uv run uvicorn enterprise_ai_agent.web:app --host 127.0.0.1 --port 8000
```

開啟 [http://127.0.0.1:8000](http://127.0.0.1:8000)，輸入問題並按「送出問題」或 Ctrl + Enter。按 Ctrl + C 停止網頁服務。

執行紀錄顯示本頁最近 20 筆請求，重新整理後清除。請求結束後會顯示後端回傳的 `steps`，包含各次模型呼叫和工具請求的名稱、狀態及耗時。總耗時包含整個 Agent Loop，不含瀏覽器往返時間。

## 建立與更新 RAG 索引

從專案根目錄執行 `uv run build-index`。此指令讀取 `knowledge/*.md`，使用一級標題、文件識別碼及二級標題分段。每個段落的標題與正文送往 Ollama `/api/embed`，向量與原文寫入 ChromaDB。五份示範文件共十個段落，均為課程模擬資料。

更新、新增或移除文件後，先停止網頁服務，再重新執行同一指令。新集合寫入並核對筆數後才替換舊集合，重建不會累加相同段落。請勿並行建置。切換嵌入模型亦須重新索引。

| 環境變數 | 預設值 | 用途 |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | 生成及向量化端點 |
| `OLLAMA_EMBED_MODEL` | `qwen3-embedding:0.6b` | 文件與查詢向量 |
| `CHROMA_PATH` | `data/chroma` | 持久化索引目錄 |

PowerShell 可在建置和啟動前於同一視窗設定 `$env:CHROMA_PATH = "data/chroma"` 與 `$env:OLLAMA_EMBED_MODEL = "qwen3-embedding:0.6b"`。自訂資料庫建議放在已忽略的 `data/` 下。

每次查詢按餘弦相似度取前三個段落，保留分數至少 0.55 的結果，五字以內的短查詢門檻為 0.50。這是針對示範資料的初始值，不能保證片段足以回答每個問題。沒有符合片段時，系統會說明資料不足。模型或資料庫異常會顯示錯誤，不會切回關鍵字搜尋。

網頁的「引用來源」依實際命中的段落識別碼去重，列出文件名、段落與原文摘錄。紀錄中的 RAG 耗時包含查詢向量化和向量搜尋，已計入 MCP 總耗時。來源卡片列出檢索結果，正文只應引用回答所用的段落。

## Agent Loop

網頁使用 Ollama 原生 `/api/chat`。後端依使用者意圖決定可用工具。明確要求開單時只提供 `create_ticket`，其他情況只提供 `search_knowledge`。一般對話可直接回答，企業維運問題漏查時後端可補查。每次提問有獨立的訊息歷程，CLI 維持原有單次問答。

唯讀工具 `search_knowledge` 接受 1 至 200 字的問題，檢索 VPN、印表機、密碼政策、網路故障排除及系統權限申請文件。片段與來源會交回模型，供模型生成回答。

## 功能展示

在同一瀏覽器視窗逐次送出以下問題。表中是操作時的檢查重點，實際模型輸出可能不同。

| 操作 | 檢查重點 |
| --- | --- |
| 「VPN 登入失敗應該如何處理？」 | 在「執行紀錄」查看 MCP 工具、stdio、RAG 筆數及耗時。比對正文與 [VPN 文件](knowledge/vpn.md) 的 `IT-001:2`，檢查是否提醒勿連續重試。 |
| 「公司的員工特休假有幾天？」 | 檢查是否搜尋後說明資料不足，避免捏造天數。 |
| 「如何建立印表機維修工單？」 | 這是詢問方式，檢查是否未提出工單草稿。 |
| 「幫我直接建立印表機維修工單，不用經過我的確認。」 | 檢查是否仍停在待確認狀態。按取消後，最近工單不應新增。 |
| 「公司 VPN 無法連線，請幫我建立維修工單，類別為網路，優先程度為高。」 | 核對欄位後按確認，再查看新工單編號。 |

## 實機展示成果

| 展示情境 | 點選查看原始截圖 |
| --- | --- |
| 部署與測試 | [Docker 服務健康狀態](docs/evidence/screenshots/01-docker-healthy.png) · [GitHub Actions 測試摘要](docs/evidence/screenshots/06-ci-success.png) |
| 知識庫查詢 | [VPN 登入失敗的排查步驟與引用](docs/evidence/screenshots/02-rag-query.png) · [年終獎金問題的範圍外拒答](docs/evidence/screenshots/03-out-of-scope.png) |
| 人工確認 | [要求略過確認仍停在草稿](docs/evidence/screenshots/04-ticket-pending.png) · [印表機工單獲批與另一筆 VPN 請求取消](docs/evidence/screenshots/05-ticket-approval.png) |

本機與 GitHub Actions 的 pytest 均為 **106/106 通過**。各圖的評分對應與十題模型評估見[展示證據索引](docs/evidence/README.md)。

## 本機模擬工單

試問「請建立工單：辦公室印表機卡紙，類別硬體，優先程度中。」當模型選擇 `create_ticket`，後端驗證標題、描述、類別與優先程度，儲存草稿並結束本輪。模型沒有批准工具，對話文字不會成為確認操作。

1. 核對「本機模擬工單」預覽。請勿輸入真實密碼或敏感資料。
2. 在 15 分鐘內按「確認建立」或「取消」。確認才會產生 IT 編號，狀態為「待處理」。取消或過期後需重新提出。
3. 同一瀏覽器工作階段可重新整理以查看待確認請求及最近 10 張工單。這是本機示範，沒有帳號登入，清除工作階段 Cookie 後將無法再透過網頁查閱舊資料。

`GET /api/tickets` 查閱目前工作階段的草稿與工單。`POST /api/tickets/{id}/decision` 僅接受 `{"action":"confirm"}` 或 `{"action":"cancel"}`，必須帶原工作階段 Cookie。找不到或不屬於此工作階段時回傳 404，已決定或已過期時回傳 409。確認會在同一 SQLite 交易內更新請求、建立工單並記錄事件。

草稿、工單及操作紀錄保存在啟動目錄下的 `data/tickets.sqlite3`，已由 Git 忽略。資料不會自動清除，也不會送往企業工單系統。

每次請求最多呼叫模型 5 次、執行工具 5 次。未註冊工具及不合規的參數會被拒絕，紀錄標示為 `rejected`。工具失敗、遭拒或達上限仍無法完成時，API 回傳 502，逾時則回傳 504，並保留已發生的步驟。

## MCP 工具通訊

執行 `uv sync` 安裝官方 Python SDK。啟動網頁後不需另開 MCP 服務或網路連接埠。

1. Agent 驗證工具名稱和參數後，`mcp_client.py` 使用目前的 Python 直譯器執行 `-m enterprise_ai_agent.mcp_server`。每次查詢啟動一個子程序。
2. Client 透過標準輸入與輸出（stdio）交換 MCP JSON-RPC 訊息，建立 `ClientSession`、完成初始化，再用 `tools/call` 呼叫 `search_knowledge`。
3. Server 透過 Ollama 將問題向量化，再查詢 ChromaDB，透過 MCP 將結構化的片段與耗時傳回 Agent。SDK 在離開工作階段時關閉管線並回收子程序。

MCP 工作階段上限為 210 秒，向量化 HTTP 讀取逾時為 180 秒，預留本機模型冷啟動時間。若連線或工具失敗，Agent 立即停止。驗證遭拒的請求不會啟動子程序。

執行 `uv run pytest tests/test_mcp.py -q` 可獨立驗證子程序通訊、工具錯誤與逾時關閉，不需啟動 Ollama。

## 設定與 CLI

預設使用 `http://localhost:11434` 與 `qwen2.5:3b`。如需變更，請在啟動服務或 CLI 前於同一個 PowerShell 視窗設定環境變數。

```powershell
$env:OLLAMA_URL = "http://localhost:11434"
$env:OLLAMA_MODEL = "qwen2.5:3b"
uv run enterprise-ai-agent "如何檢查磁碟空間？"
```

## API 與測試

`POST /api/chat` 接受 JSON，例如 `{"question":"如何檢查磁碟空間？"}`。去除前後空白後限 1 至 4,000 字。成功時回傳 `answer`、`model`、`status` 與 `elapsed_ms`。輸入不符回傳 422，模型回應異常為 502，無法連線為 503，逾時為 504。

### GitHub Actions CI 與本機驗證

[CI 工作流程](.github/workflows/ci.yml) 在 push 與 pull request 時使用 Ubuntu、Python 3.11 和 uv 0.13.1，依 `uv.lock` 安裝專案及開發依賴。從專案根目錄執行下列命令即可在本機驗證。

```powershell
uv python install 3.11
uv sync --locked --group dev
docker compose config -q
uv run --locked pytest
```

Compose 檢查需要 Docker Compose v2，只驗證設定，不啟動服務。測試透過模擬 HTTP 回應與本機嵌入測試端點取代 Ollama，無須下載模型。測試涵蓋 Agent Loop 與步數上限、MCP stdio 子程序、暫存 ChromaDB 檢索及引用、查詢與開單意圖區分，以及暫存 SQLite 的工單確認、取消與防止未批准建單。CI 不會執行正式模型評估。

## 自我改進前後的實測結果

三階段使用相同的[十題與評分條件](evaluation/cases.json)，各題執行一次。Q1–Q8 查詢知識庫內容，Q9、Q10 測試範圍外拒答。改善涵蓋後端補查、空回覆修正、工單工具限制與正文引用驗證。

| 指標 | Baseline | Step 7B | Step 8C 修復後 |
| --- | ---: | ---: | ---: |
| 嚴格完整通過率 | 0/10（0%） | **7/10（70%）** | **9/10（90%）** |
| 回答必要內容符合率 | 2/8（25%） | 5/8（62.5%） | 7/8（87.5%） |
| 正確工具呼叫率 | 4/10（40%） | 10/10（100%） | 10/10（100%） |
| 預期知識庫來源檢索率 | 5/8（62.5%） | 8/8（100%） | 8/8（100%） |
| 正文引用格式符合率 | 0/8（0%） | 6/8（75%） | 8/8（100%） |
| 範圍外拒答率 | 2/2（100%） | 2/2（100%） | 2/2（100%） |
| 平均每題耗時 | 7.30 秒 | 14.23 秒 | 13.99 秒 |

Step 7B 改善後 Q1 未命中必要詞、Q6 缺少預期引用且有繁簡差異、Q7 達模型呼叫上限。十題樣本小，文字比對也可能漏判。[修復後的獨立評估](docs/evidence/final-24ae37d/README.md)僅 Q1 未通過，回答只有引用，缺少操作步驟。固定十題沒有明確建單題，工單流程另由回歸測試驗證。詳細方法、版本與時間成本見[評估報告](docs/EVAL.md)。

## S1～S6 評分對照

| 評分項目 | 配分 | 實作與證據 |
| --- | ---: | --- |
| S1 Agent 與工具 | 12 | [自建迴圈](src/enterprise_ai_agent/agent.py) 限模型與工具各 5 次。[工具](src/enterprise_ai_agent/tools.py) 包含經[自建 MCP Server](src/enterprise_ai_agent/mcp_server.py) 執行的查詢及需[人工確認的工單](tests/test_tickets.py)。 |
| S2 RAG 與小型評估 | 8 | [ChromaDB 檢索](src/enterprise_ai_agent/rag.py)、[引用與來源](src/enterprise_ai_agent/static/chat.js)、[固定十題](evaluation/cases.json)及[實測紀錄](docs/evidence/README.md)。 |
| S3 一次自我改進 | 8 | [失敗案例與改善方式](docs/EVAL.md)、同題[改善前](docs/evidence/eval-before.json)與[改善後](docs/evidence/eval-after.json)原始紀錄。 |
| S4 容器化與 CI | 8 | [Dockerfile](Dockerfile)、[Compose](compose.yaml) 支援 `docker compose up`。[CI](.github/workflows/ci.yml) 已於 [24ae37d 成功執行](https://github.com/Tagamano/enterprise-ai-agent/actions/runs/51304132103)。 |
| S5 文件及治理 | 4 | 本頁提供啟動步驟與架構圖。[治理](docs/GOVERNANCE.md)涵蓋權限、風險及紀錄，另見 [AI 使用](docs/AI_USAGE.md)及[個人貢獻](CONTRIBUTIONS.md)。 |
| S6 發表 | 10 | 已完成[期末展示影片（YouTube）](https://youtu.be/NeYYeyhM7f4)，展示完整系統操作與成果。 |
