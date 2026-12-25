# 山徑守護者（TrailGuard TW）

**以證據為基礎的臺灣高山行程規劃與風險決策支援代理人**

> An Evidence-Grounded Domain Data Agent for High-Mountain Trip Planning and Risk Decision Support in Taiwan

| 項目 | 內容 |
|---|---|
| 線上網站（Render） | <https://aiot-final-project.onrender.com/> |
| 備用靜態版（GitHub Pages） | <https://w115056033.github.io/AIOT_Final_Project/> |
| 課程 | 物聯網應用與資料分析・2026 秋季期末專題 |
| 狀態 | 本機原型已驗證；Render 與 GitHub Pages 站點可連線 |

---

## 1. 專案簡介

臺灣在 2019 年「開放山林」後，高山活動快速成長，但山域事故並沒有隨之下降。內政部統計 2015–2024 年間共發生 3,450 件山域事故，其中迷路 1,263 件（約 37%）；國家公園署亦指出，2023–2025 年高山型國家公園的事故發生率已由 2016–2019 年的 0.04–0.05% 上升至 0.08–0.09%。

問題不在於「有沒有一個登山 App」，而在於**行前決策與風險資訊沒有被有效整合**：入園申請、氣象預報、步程參考、山屋水源、醫療指引、社群路況分散在不同網站與 PDF，新手自組隊必須自行拼湊，才能回答「這條路線適合我們嗎？」「午後雷雨會卡在哪一段？」「幾點前沒到撤退點就該回頭？」。

**TrailGuard TW** 是一個決策支援代理人，而不是聊天機器人。它的主要輸出是可追溯、可驗證、可行動的**行前決策包**。

### 已實作功能

- **多輪規劃**：對話逐題確認關鍵條件，支援修改、試算、三方案比較與進階表單。未提供人數時先以 2 人估算，負重依經驗估算。
- **自主監控**：使用者確認後由後端追蹤鄰近測站或虛擬裝置；顯示趨勢、警示、行程餘裕變化與決策紀錄。
- **風險與撤退**：逐段風險儀表板、撤退點、回頭時間與紅旗判定（颱風、封閉、嚴重症狀直接 NO-GO）。
- **時間與地形**：逐日時間表與海拔剖面圖。
- **出發日天氣**：一般模式規劃完成時自動查詢鄰近鄉鎮預報。預報時段或降雨機率不完整時仍顯示可用資料，另標示採用模擬天氣試算。這是出發日的鄉鎮參考，多日行程仍須逐日核對山區預報。
- **裝備與水源**：依路線、季節、住宿及天氣主動提醒，提供分組清單、準備方式與飲水估算。可點「逐項核對裝備」填寫後重算。
- **緊急卡**：可列印的離線緊急聯絡卡，保留卡片外框樣式。
- **證據帳（Evidence Ledger）**：列出主要估算的依據；自動稽核檢查指定主張的證據編號是否存在。
- **知識頁**：12 張領域知識卡，支援詞彙與路線加權檢索、選配模型摘要。
- **山區即時觀測**：串接中央氣象署即時測站，另有強風、大雨、低血氧模擬情境與「更新資料」功能。
- **跨裝置介面**：電腦、平板與手機自適應；手機版具備導覽列橫向捲動、統計卡 2 欄、表格與海拔剖面可左右滑動，並支援 iPhone 安全區域。
- **關於我們**：專案簡介、團隊與授權致謝。

目前收錄 7 條路線：玉山主峰線、雪山主峰線、嘉明湖線、奇萊南華線、合歡東峰、七星主峰、北大武線。

### 核心設計原則

| 原則 | 說明 |
|---|---|
| 分工 | 一般行前訊息自動送交已設定的 LLM 做語意分析，Python 核對輸入並負責計算與判定 |
| 來源 | 實際測站、鄉鎮預報、內建情境及裝置模擬分開標示 |
| 硬性紅旗 | 颱風警報、步道封閉、嚴重高山症症狀 → 直接 NO-GO 或升級人工，不被平均分數抵銷 |
| 知識層 | 快照圖譜與知識卡；入園許可與床位須由隊伍自行核實 |
| 安全優先的評估 | 以 **False-Safe Rate** 為一級指標：寧可誤報不安全，也不可誤報安全 |

---

## 2. 團隊

| 項目 | 內容 |
|---|---|
| 課程 | 物聯網應用與資料分析 |
| 授課教師 | 陳煥 教授 |
| 組員 | 温偉成、廖家暉、郭冠良、陳俊安 |
| 學期 | 2026 秋季（期末成果） |

---

## 3. 專案結構

```text
.
├─ README.md
├─ DESIGN.md                     # 系統實作、資料流、比較與限制
├─ requirements.txt
├─ .env.example
├─ app/                          # FastAPI 後端與分析引擎
│  ├─ main.py                    # 網站與 API 入口
│  ├─ static_api.py              # GitHub Pages 靜態版用的引擎轉接層
│  ├─ schemas.py                 # Pydantic 請求／回應模型
│  ├─ data_store.py              # 資料快照讀取
│  ├─ nlu.py                     # 自然語言槽位擷取
│  ├─ llm.py                     # 行前訊息分析與摘要
│  ├─ conversation.py            # 對話狀態、意圖與試算
│  ├─ api/                       # routes.py、monitor.py（背景工作及 WebSocket）
│  ├─ orchestrator/              # planner.py、policy.py
│  ├─ tools/                     # ams、cwa、hiking_time、optimizer、risk、weather
│  ├─ knowledge/                 # kg.py、rag.py
│  ├─ evidence/                  # ledger.py、audit.py
│  ├─ safety/red_flags.py
│  ├─ iot/                       # sensors.py、monitoring.py、store.py
│  ├─ eval/runner.py             # 10 組原型自測
│  └─ prompts/system.md
├─ web/                          # 前端 SPA
│  ├─ index.html
│  ├─ app.js
│  ├─ agents.js                  # 對話介面與自主監控
│  └─ styles.css
├─ data/
│  ├─ routes.yaml                # 7 條路線
│  ├─ weather.yaml               # 天氣情境快照
│  ├─ knowledge.yaml             # 12 張知識卡
│  ├─ cwa_live.json              # 中央氣象署預報快取
│  └─ cwa_obs.json               # 中央氣象署測站觀測快取
├─ scripts/
│  ├─ ingest.py                  # 產生 data/processed/catalog.json
│  ├─ build_kg.py                # 產生 data/kg/graph.json
│  ├─ eval.py                    # 執行原型自測，輸出 results/eval.json
│  ├─ eval_chat.py               # 3 組腳本，共 21 輪
│  ├─ eval_monitor.py            # 120 條合成監控序列
│  └─ build_pages.py             # 打包 GitHub Pages 靜態版
├─ tests/                        # test_engine.py、test_agents.py
├─ .github/workflows/
│  ├─ pages.yml                  # GitHub Pages 建置與部署
│  └─ cwa.yml                    # 定期更新氣象快取
├─ Proposal/                     # 提案文件、簡報與錄影
├─ ProjectSpec/                  # 課程規範與參考資料
├─ FinalReport/                  # 期末報告、簡報與操作截圖
└─ assets/                       # 提案文件用的圖表與產生腳本
```

---

## 4. 安裝與啟動

### 需求

- Python 3.10 以上（本機驗證：3.10.9）
- 需要即時氣象資料時，向 [中央氣象署開放資料平臺](https://opendata.cwa.gov.tw/) 申請免費 `CWA_API_KEY`

### 本機啟動

```bash
git clone git@github.com:w115056033/AIOT_Final_Project.git
cd AIOT_Final_Project

python -m venv .venv
source .venv/bin/activate          # macOS / Linux
# .venv\Scripts\activate           # Windows

pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

瀏覽器開啟 <http://127.0.0.1:8000>。

### 環境變數

本機設定只讀取專案根目錄的 `.env`。首次使用且尚無此檔時，可複製 `.env.example` 為 `.env`，填入所需金鑰後重啟 FastAPI。程序環境變數（含空值）優先於檔案設定。Render 請在 Environment 設定同名變數。

`.env` 已列入 `.gitignore`，請只提交不含密鑰的 `.env.example`。取消追蹤不會清除 Git 歷史，曾提交的憑證須撤銷或輪替。

| 變數 | 用途 | 是否必要 |
|---|---|---|
| `CWA_API_KEY` | 抓取中央氣象署即時測站與鄉鎮預報 | 選填；沒有金鑰時改用快取或情境快照 |
| `LLM_API_KEY` | 行前對話語意分析及摘要（Google AI Studio、Groq 或 OpenAI 相容服務） | 啟用 LLM 必填，未設定時採規則備援 |
| `LLM_MODEL` / `LLM_BASE_URL` | 自訂 LLM 模型與端點 | 選填 |
| `MONITOR_DATABASE_URL` | Supabase PostgreSQL 連線字串（SSL） | 選填，預設本機 SQLite |
| `MONITOR_CRON_SECRET` | 外部排程專用隨機密鑰，至少 32 字元 | 不設定則關閉外部觸發 |
| `MONITOR_WEBHOOK_URL` | 真實任務的外部 HTTPS 警示接收端 | 選填，預設只顯示站內警示 |

FastAPI 版行前對話會自動分析一般訊息，只將本句及待確認的欄位名稱送往模型。症狀、颱風、封閉等安全訊息先在本機處理。每則回覆會顯示解析方式；無金鑰、呼叫失敗或回傳格式錯誤時會標示備援。進階表單及知識頁也可依後端設定呼叫模型。請勿輸入可識別個資。

### 資料快照（選填）

`data/` 已包含可直接使用的快照；若修改 `routes.yaml` 等來源，再重新產生：

```bash
python scripts/ingest.py
python scripts/build_kg.py
```

---

## 5. 部署

### 正式網站：Render

| 設定 | 值 |
|---|---|
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| 環境變數 | `CWA_API_KEY`（選填 `LLM_API_KEY`） |
| 網址 | <https://aiot-final-project.onrender.com/> |

使用單一執行個體與一個 worker。Render Free 可能休眠或清除本機檔案。以下為選配部署步驟，未在外部帳號完成驗證：

1. 持久化：在 Render 設定 Supabase 的 `MONITOR_DATABASE_URL`，資料庫角色需能建立 `trailguard_private` schema 和 `sessions` 表。重新啟動後載入未到期的真實任務，無法補回服務中斷期間的觀測。
2. 排程：用 `python -c "import secrets; print(secrets.token_urlsafe(32))"` 在本機產生密鑰，僅存於 Render 的 `MONITOR_CRON_SECRET` 與 cron-job.org 請求標頭。每 10 分鐘 `POST https://aiot-final-project.onrender.com/api/monitor/tick`，標頭 `Authorization: Bearer <同一密鑰>`，不需 body。只執行到期的真實任務；`checked: 0` 表示本次未處理任務。冷啟動或網路逾時仍可能漏檢。
3. 通知：可設定自行管理的 HTTPS 接收端，讀取 `{route, event}`，依 `Idempotency-Key` 去重。後端只對真實任務的非正常狀態變化傳送，失敗重試一次。瀏覽器關閉後收不到站內警示。
4. 驗證：建立測站任務，核對測站名稱、距離與觀測時間；若持續缺測，確認 Render 已設定 `CWA_API_KEY`、可連線至氣象署，以及回傳的 `obs_time` 距現在不超過 30 分鐘。免費部署不保證 24 小時不中斷。

### 備用靜態版：GitHub Pages

- 由 `scripts/build_pages.py` 將 `web/` 與 `app/` 打包成純靜態目錄，前端以 Pyodide 在瀏覽器執行同一套 Python 引擎。
- `.github/workflows/pages.yml` 在 push 到 `main` 時自動建置與部署。
- `.github/workflows/cwa.yml` 每 6 小時更新氣象快取。
- 網址：<https://w115056033.github.io/AIOT_Final_Project/>
- 首次需載入 Pyodide；可用規則對話、規劃和部署快照，過期測站資料不作即時判斷。靜態版不執行背景監控。

---

## 6. 網站功能與 Demo 流程

### 頁面

| 頁面 | 內容 |
|---|---|
| 規劃行程 | 輸入行程條件、產生三個候選、風險儀表板、時間表、海拔剖面、裝備與水源、可列印緊急卡、Evidence Ledger |
| 登山知識 | 12 張知識卡檢索與選配摘要 |
| 即時觀測 | 7 條路線鄰近測站的氣溫、風速、濕度、雨量；強風／大雨／低血氧模擬；更新資料 |
| 自主監控 | 測站任務可監控至預計下山時間或自訂結束時間，顯示台灣時間與倒數。可暫停、繼續、已讀、停止並刪除 |
| 關於我們 | 專案簡介、團隊、授權與致謝 |

### 設定監控期限

- 從行程結果點「設定自主監控」，選中央氣象署測站。確認後立即監控，預設至所選方案最後一天的預計下山時間。單獨建立測站任務預設為 24 小時。
- 建立時可選「自訂結束時間」。已啟動或暫停的任務可按「調整結束時間」，保留既有紀錄。行程延誤時請主動延長期限；系統沒有 GPS，無法判斷是否已下山。
- 從啟動起算，測站最長 30 天、模擬最長 30 分鐘。暫停或模擬加速不影響倒數。手動停止或到時會清除任務與紀錄。免費服務休眠期間可能中斷監控。

### 跨裝置介面

| 裝置寬度 | 版面行為 |
|---|---|
| > 980px | 桌機版；側欄表單 + 結果雙欄、Hero 雙欄、統計卡多欄 |
| 641–980px | 平板版；主要區塊改為單欄，保留完整內容 |
| ≤ 640px | 手機版；導覽列橫向捲動、統計卡 2 欄、流程卡 2 欄 |
| ≤ 640px 表格 | 時間表與證據帳可左右滑動（最小寬度 720px） |
| ≤ 640px 海拔剖面 | 圖表可左右滑動（最小寬度 640px），標籤維持可讀大小 |

- 已使用 `viewport-fit=cover` 與 `env(safe-area-inset-*)`，適配 iPhone 瀏海、動態島與底部手勢區。
- 在 Chromium 的 390px 視窗確認對話、進階表單與監控頁面無整頁水平溢出。

### Demo 流程

1. 使用虛構隊伍示範：「下週六四個新手想爬玉山」→「有，排雲山莊也抽到了」→「都沒有，每人背 8 公斤」。
2. 輸入「比較三個方案」、「如果午後雷雨呢？」；保留原案，再選擇安全方案。從進階表單核對裝備，檢查折返時間與緊急卡。
3. 從行程結果點「設定自主監控」，選「模擬 · 強風增強」5×，確認啟動。切到「即時觀測」，等候全站警示並返回查看原案與新餘裕。
4. 停止後另建中央氣象署任務。真實資料約每 10 分鐘檢查，缺測時 5 分鐘後再檢查。虛擬裝置每 5 秒使用 asyncio.Queue 模擬 MQTT 發布／訂閱；未連接實體裝置或 MQTT Broker。模擬血氧僅供展示。

### 重現驗證

```bash
python -m unittest discover -s tests -v
python scripts/eval.py
python scripts/eval_chat.py
python scripts/eval_monitor.py
```

本機測試通過 30/30；3 組規則對話腳本的 21 輪欄位檢查全部通過。10 組行程自測皆符合預期狀態（`csr`），危險案例誤給 GO 為 0/4；8 組有稽核的案例平均證據編號存在率 100%。以上不代表實地安全率或引用正確率。

另以 120 條合成序列比較：靜態行前不發警示、固定門檻偵測到 60/100 條異常、完整監控偵測到 93/100 條，另有 2/20 條正常序列誤警。詳見 [DESIGN §11](DESIGN.md)。尚未執行提案的 120 組登山行程實驗及實地驗證。

### API 端點

| 方法 | 路徑 | 說明 |
|---|---|---|
| GET | `/api/health` | 健康檢查與路線數 |
| GET | `/api/routes` | 路線清單 |
| POST | `/api/plan` | 產生行前決策包 |
| GET | `/api/knowledge?q=` | 知識檢索與摘要 |
| GET | `/api/kg/{route_id}` | 路線時序知識圖譜 |
| GET | `/api/sensors?route_id=&scenario=&tick=&refresh=` | 即時測站或模擬觀測 |
| POST | `/api/eval` | 執行 10 組原型自測 |
| POST | `/api/chat` | 單輪訊息與結構化行程；一般訊息預設使用已設定的 LLM |
| POST | `/api/monitor/start` | 建立任務，選填 `end_at`（Unix 秒），回傳專屬 token |
| PATCH | `/api/monitor/schedule` | Bearer token 更新 `end_at`（Unix 秒），保留狀態與紀錄 |
| GET | `/api/monitor/status`、`/api/monitor/{history,alerts,decisions}` | Bearer token 查詢狀態、樣本、警示與決策 |
| POST | `/api/monitor/{pause,resume,ack,stop}` | Bearer token 操作自己的任務 |
| POST | `/api/monitor/tick` | 使用獨立排程密鑰檢查到期任務 |
| WS | `/ws/monitor` | 連線後第一則文字訊息送出任務 token |

---

## 7. 文件導覽

| 文件 | 說明 |
|---|---|
| `README.md` | 專案現況、安裝、部署與操作說明 |
| `DESIGN.md` | 設計階段的系統設計文件（§1–§14） |
| `FinalReport/FinalReport_Document.docx` | 期末成果報告（含實作、測試與評估結果） |
| `FinalReport/FinalReport_PPT.pptx` | 期末成果簡報（37 頁） |

> `DESIGN.md` 撰寫於設計階段，其中「尚未實作」的元件對照與 120 案例實驗規劃已被目前實作進度取代。實際功能與執行方式請以本 README 與程式碼為準。

---

## 8. 授權與致謝

本專案為課程作業，僅供學術使用。資料來源包括內政部、國家公園署、中央氣象署、上河文化與相關學術文獻，使用時請遵循各來源之授權條款。網站部署使用 Render，備用靜態版使用 GitHub Pages。

完整引用請見 `FinalReport/FinalReport_Document.docx` 與 `Proposal/Proposal_Document.docx` 的 References，以及 `DESIGN.md` 附錄。

---

## 9. 附錄：文件與簡報

期末成果：[Word](FinalReport/FinalReport_Document.docx)・[Markdown](FinalReport/FinalReport_Document.md)・[簡報](FinalReport/FinalReport_PPT.pptx)。提案與錄影位於 `Proposal/`；期末影片須另行錄製及提供連結。
