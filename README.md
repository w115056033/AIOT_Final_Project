# 山徑守護者（TrailGuard TW）

**以證據為基礎的臺灣高山行程規劃與風險決策支援代理人**

> An Evidence-Grounded Domain Data Agent for High-Mountain Trip Planning and Risk Decision Support in Taiwan

| 項目 | 內容 |
|---|---|
| 線上網站（Render） | <https://aiot-final-project.onrender.com/> |
| 備用靜態版（GitHub Pages） | <https://w115056033.github.io/AIOT_Final_Project/> |
| 課程 | 物聯網應用與資料分析・2026 秋季期末專題 |
| 狀態 | 已完成 |

---

## 1. 專案簡介

臺灣在 2019 年「開放山林」後，高山活動快速成長，但山域事故並沒有隨之下降。內政部統計 2015–2024 年間共發生 3,450 件山域事故，其中迷路 1,263 件（約 37%）；國家公園署亦指出，2023–2025 年高山型國家公園的事故發生率已由 2016–2019 年的 0.04–0.05% 上升至 0.08–0.09%。

問題不在於「有沒有一個登山 App」，而在於**行前決策與風險資訊沒有被有效整合**：入園申請、氣象預報、步程參考、山屋水源、醫療指引、社群路況分散在不同網站與 PDF，新手自組隊必須自行拼湊，才能回答「這條路線適合我們嗎？」「午後雷雨會卡在哪一段？」「幾點前沒到撤退點就該回頭？」。

**TrailGuard TW** 是一個決策支援代理人，而不是聊天機器人。它的主要輸出是可追溯、可驗證、可行動的**行前決策包**。

### 已實作功能

- **行程規劃**：依路線、日期、人數、經驗、負重與既往高山症史，產生安全／平衡／進取三個候選行程。
- **風險與撤退**：逐段風險儀表板、撤退點、回頭時間與紅旗判定（颱風、封閉、嚴重症狀直接 NO-GO）。
- **時間與地形**：逐日時間表與海拔剖面圖。
- **裝備與水源**：可逐項勾選的裝備與飲水檢查表。
- **緊急卡**：可列印的離線緊急聯絡卡，保留卡片外框樣式。
- **證據帳（Evidence Ledger）**：每一項數值附來源、時間戳與可信度。
- **知識頁**：12 張領域知識卡，支援關鍵字檢索與混合式 RAG。
- **山區即時觀測**：串接中央氣象署即時測站，另有強風、大雨、低血氧模擬情境與「更新資料」功能。
- **跨裝置介面**：電腦、平板與手機自適應；手機版具備導覽列橫向捲動、統計卡 2 欄、表格與海拔剖面可左右滑動，並支援 iPhone 安全區域。
- **關於我們**：專案簡介、團隊與授權致謝。

目前收錄 7 條路線：玉山主峰線、雪山主峰線、嘉明湖線、奇萊南華線、合歡東峰、七星主峰、北大武線。

### 核心設計原則

| 原則 | 說明 |
|---|---|
| 分工 | LLM 負責理解、規劃與解釋；Python Analytics Engine 負責計算、驗證與提供證據 |
| 證據鏈 | 所有數值與規則寫入 **Evidence Ledger**：*No source, no number.* |
| 硬性紅旗 | 颱風警報、步道封閉、嚴重高山症症狀 → 直接 NO-GO 或升級人工，不被平均分數抵銷 |
| 知識層 | **時序知識圖譜（Temporal KG）＋ 混合式 RAG**，整合官方規範、步道分級、山屋水源、事故統計、醫學指引與社群回報 |
| 安全優先的評估 | 以 **False-Safe Rate** 為一級指標：寧可誤報不安全，也不可誤報安全 |

---

## 2. 團隊

| 項目 | 內容 |
|---|---|
| 課程 | 物聯網應用與資料分析 |
| 授課教師 | 陳煥 教授 |
| 組員 | 陳俊安、廖家暉、温偉成、郭冠良 |
| 學期 | 2026 秋季（期末成果） |

---

## 3. 專案結構

```text
.
├─ README.md
├─ DESIGN.md                     # 設計階段的系統設計文件
├─ requirements.txt
├─ .env.example
├─ app/                          # FastAPI 後端與分析引擎
│  ├─ main.py                    # 網站與 API 入口
│  ├─ static_api.py              # GitHub Pages 靜態版用的引擎轉接層
│  ├─ schemas.py                 # Pydantic 請求／回應模型
│  ├─ data_store.py              # 資料快照讀取
│  ├─ nlu.py                     # 自然語言槽位擷取
│  ├─ llm.py                     # 選用的 LLM 摘要
│  ├─ api/routes.py              # /api/* 端點
│  ├─ orchestrator/              # planner.py、policy.py
│  ├─ tools/                     # ams、cwa、hiking_time、optimizer、risk、weather
│  ├─ knowledge/                 # kg.py、rag.py
│  ├─ evidence/                  # ledger.py、audit.py
│  ├─ safety/red_flags.py
│  ├─ iot/sensors.py             # 即時測站與模擬情境
│  ├─ eval/runner.py             # 10 組原型自測
│  └─ prompts/system.md
├─ web/                          # 前端 SPA
│  ├─ index.html
│  ├─ app.js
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
│  └─ build_pages.py             # 打包 GitHub Pages 靜態版
├─ tests/test_engine.py          # 7 項引擎測試
├─ .github/workflows/
│  ├─ pages.yml                  # GitHub Pages 建置與部署
│  └─ cwa.yml                    # 定期更新氣象快取
├─ Proposal/                     # 提案文件、簡報與錄影
├─ ProjectSpec/                  # 課程規範與參考資料
├─ FinalReport/                  # 期末成果報告
└─ assets/                       # 提案文件用的圖表與產生腳本
```

---

## 4. 安裝與啟動

### 需求

- Python 3.11+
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

複製範例檔後填入金鑰：

```bash
cp .env.example .env
```

| 變數 | 用途 | 是否必要 |
|---|---|---|
| `CWA_API_KEY` | 抓取中央氣象署即時測站與鄉鎮預報 | 選填；沒有金鑰時改用快取或情境快照 |
| `LLM_API_KEY` | 產生行前重點摘要（Google AI Studio 或 Groq） | 選填；沒有金鑰時只輸出計算結果 |
| `LLM_MODEL` / `LLM_BASE_URL` | 自訂 LLM 模型與端點 | 選填 |

`.env` 只在本機讀取，金鑰不會寫進前端頁面。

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

Render 免費方案在閒置一段時間後會休眠，第一次開啟需要等待冷啟動。

### 備用靜態版：GitHub Pages

- 由 `scripts/build_pages.py` 將 `web/` 與 `app/` 打包成純靜態目錄，前端以 Pyodide 在瀏覽器執行同一套 Python 引擎。
- `.github/workflows/pages.yml` 在 push 到 `main` 時自動建置與部署。
- `.github/workflows/cwa.yml` 每 6 小時更新氣象快取。
- 網址：<https://w115056033.github.io/AIOT_Final_Project/>
- 第一次開啟需載入 Pyodide，會比 Render 版慢十幾秒；即時資料以部署時抓下的快取為準。

---

## 6. 網站功能與 Demo 流程

### 頁面

| 頁面 | 內容 |
|---|---|
| 規劃行程 | 輸入行程條件、產生三個候選、風險儀表板、時間表、海拔剖面、裝備與水源、可列印緊急卡、Evidence Ledger |
| 登山知識 | 12 張知識卡檢索與混合式 RAG 問答 |
| 即時觀測 | 7 條路線鄰近測站的氣溫、風速、濕度、雨量；強風／大雨／低血氧模擬；更新資料 |
| 關於我們 | 專案簡介、團隊、授權與致謝 |

### 跨裝置介面

| 裝置寬度 | 版面行為 |
|---|---|
| > 980px | 桌機版；側欄表單 + 結果雙欄、Hero 雙欄、統計卡多欄 |
| 641–980px | 平板版；主要區塊改為單欄，保留完整內容 |
| ≤ 640px | 手機版；導覽列橫向捲動、統計卡 2 欄、流程卡 2 欄 |
| ≤ 640px 表格 | 時間表與證據帳可左右滑動（最小寬度 720px） |
| ≤ 640px 海拔剖面 | 圖表可左右滑動（最小寬度 640px），標籤維持可讀大小 |

- 已使用 `viewport-fit=cover` 與 `env(safe-area-inset-*)`，適配 iPhone 瀏海、動態島與底部手勢區。
- 已驗證 390px（iPhone 14）寬度：頁面無水平溢出、表單完整顯示、即時觀測為 2×2 統計卡。
- iPhone 14–18 的 CSS 寬度約 390–440px，皆落在同一個手機版斷點內。

### Demo 流程

1. 在「規劃」頁選擇路線，輸入日期、人數、經驗與負重。
2. 系統追問缺少的資訊，不自行猜測。
3. 產生安全／平衡／進取三個候選，並標示風險、登頂機率與時間緩衝。
4. 查看逐段風險、時間表與海拔剖面。
5. 確認裝備與水源清單。
6. 列印緊急卡（只列印卡片本身，不含頁面其他區塊）。
7. 切換「知識」頁搜尋來源，或到「即時觀測」查看中央氣象署測站資料。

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

期末成果報告與簡報位於 `FinalReport/`，提案文件、簡報與錄影位於 `Proposal/`；圖表與文件產生腳本位於 `assets/`。如需重新產生文件，安裝 `python-docx`、`python-pptx`、`matplotlib`、`pymupdf`、`pillow` 後執行 `assets/build_final_docx.py` 與 `assets/build_final_pptx.py`。網站本身不需要這些套件。