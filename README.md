# 山徑守護者（TrailGuard TW）

**以證據為基礎的臺灣高山行程規劃與風險決策支援代理人**

> An Evidence-Grounded Domain Data Agent for High-Mountain Trip Planning and Risk Decision Support in Taiwan

---

## 1. 專案簡介

臺灣在 2019 年「開放山林」後，高山活動快速成長，但山域事故並沒有隨之下降。內政部統計 2015–2024 年間共發生 3,450 件山域事故，其中迷路 1,263 件（約 37%）；國家公園署亦指出，2023–2025 年高山型國家公園的事故發生率已由 2016–2019 年的 0.04–0.05% 上升至 0.08–0.09%。

問題不在於「有沒有一個登山 App」，而在於**行前決策與風險資訊沒有被有效整合**：入園申請、氣象預報、步程參考、山屋水源、醫療指引、社群路況分散在不同網站與 PDF，新手自組隊必須自行拼湊，才能回答「這條路線適合我們嗎？」「午後雷雨會卡在哪一段？」「幾點前沒到撤退點就該回頭？」。

**TrailGuard TW** 是一個決策支援代理人，而不是聊天機器人。它的主要輸出是可追溯、可驗證、可行動的**行前決策包**：

- 三個候選行程（安全／平衡／進取）
- 逐段風險儀表板
- 撤退點與回頭時間
- 裝備與水源檢查表
- 離線緊急卡
- 每一項數字的**來源與時間戳**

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
| 學期 | 2026 秋季（week8 提案） |

---

## 3. 專案結構

```text
.
├─ README.md                     # 本文件
├─ DESIGN.md                     # 系統設計與交接文件
├─ app/                          # 規劃 API、分析引擎、紅旗與證據帳
├─ web/                          # 行前規劃台（網站）
├─ data/                         # 路線、天氣情境、知識卡快照
├─ scripts/                      # ingest、build_kg、eval
├─ tests/                        # 引擎自測
├─ Proposal/                     # 提案交付物
│  ├─ Proposal_Document.md       # 提案文件來源（Markdown）
│  ├─ Proposal_Document.docx     # 提案文件交付版
│  ├─ Proposal_PPT.pptx          # 提案簡報
│  └─ Proposal_PPT Video.mp4     # 提案簡報錄影
├─ ProjectSpec/                  # 課程規範與參考資料
│  ├─ 期末專題 .md
│  ├─ Part 3 課程專題說明 .md
│  ├─ 期末專題提案作業規範.md
│  └─ FBC13FDF-33F3-4A4C-A561-68FE986D6E60.png
└─ assets/
   ├─ build_figures.py           # 產生所有圖表
   ├─ build_docx.py              # Markdown/內容 → DOCX
   ├─ build_pptx.py              # 內容 → PPTX（原生圖形）
   ├─ extract_toc_pages.py       # 產生 DOCX 目錄頁碼對照
   ├─ fig_cover.png
   ├─ fig_architecture.png
   ├─ fig_flowchart.png
   ├─ fig_risk_matrix.png
   ├─ fig_gantt.png
   ├─ fig_flowchart_crop.png
   ├─ toc_pages.json             # DOCX 目錄頁碼對照
   └─ _archive/                  # 一次性維護腳本（已執行完畢，不需重跑）
```

---

## 4. Installation

文件產生流程只需要 Python 與中文字型，不需要 GPU、不需要 API key。

```bash
# Python 3.11+
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install python-docx python-pptx matplotlib pymupdf pillow
```

- 圖表使用 **Microsoft JhengHei**（微軟正黑體）；非 Windows 環境請改 `assets/build_figures.py` 內的字型設定。
- `assets/build_docx.py`、`assets/build_pptx.py` 與 `assets/extract_toc_pages.py` 內的 `BASE` 目前是硬編碼的 Windows 絕對路徑，換環境執行前請先改成實際的專案路徑（輸入的 `Proposal_Document.md` 位於 `Proposal/`）。
- 若要將 DOCX／PPTX 轉為 PDF 檢查版面，需安裝 **LibreOffice**（`soffice`）。

---

## 5. How to Run

於專案根目錄執行：

```bash
# 1) 產生圖表
python assets/build_figures.py

# 2) 產生 DOCX（Proposal/Proposal_Document.docx）
python assets/build_docx.py

# 3) 產生 PPTX（Proposal/Proposal_PPT.pptx）
python assets/build_pptx.py

# 4) 產生 DOCX 目錄頁碼對照（Proposal_Document.pdf → assets/toc_pages.json）
python assets/extract_toc_pages.py

# 5) 轉 PDF 檢查版面
soffice --headless --convert-to pdf --outdir Proposal Proposal/Proposal_Document.docx Proposal/Proposal_PPT.pptx
```

> LibreOffice 的 `--convert-to` 會在程序結束後才寫入 PDF，批次轉檔時請確認 PDF 的修改時間已更新，再進行畫面檢查。

### 啟動規劃台（網站）

在專案根目錄：

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install -r requirements.txt
python scripts/ingest.py
python scripts/build_kg.py
python -m uvicorn app.main:app --port 8000
```

瀏覽器打開 `http://127.0.0.1:8000`。已部署的同一套網站：<https://babyish23.github.io/AIOT_Final_Project/>。把氣象署金鑰放在 `.env` 的 `CWA_API_KEY`，晴穩就會讀鄉鎮未來一週預報；金鑰不會寫進頁面。颱風、雷雨、強風、封閉仍是可重現的情境快照。GitHub Pages 版在瀏覽器裡跑同一支 Python 引擎，第一次開啟要多等十幾秒，晴穩用的是部署時抓下的預報。

```bash
python -m unittest tests.test_engine
python scripts/eval.py
```

`scripts/eval.py` 寫出的是 10 則原型自測，用來確認紅旗不會被說成可以出發。這不是 `DESIGN.md` §11 的 120 案例正式實驗。

---

## 6. Demo 腳本（提案版）

提案階段的示範流程以「決策包」為主，對應 `DESIGN.md` §3.4 的狀態機：

1. **輸入行程簡報**：路線、日期、人數、經驗等級、既往高山症史。
2. **缺槽追問**：缺少的日期或經驗等級會被追問，而不是被猜測。
3. **工具呼叫**：步程估計 → 天氣窗格 → 高山症風險 → 路線風險分解 → 行程最佳化。
4. **產生三個候選**：安全／平衡／進取，並列出各自的風險、登頂機率與時間緩衝。
5. **紅旗檢查**：若命中颱風、封閉或嚴重症狀，直接輸出 NO-GO 並說明理由。
6. **輸出決策包**：逐段儀表板、撤退點與回頭時間、裝備與水源清單、離線緊急卡、Evidence Ledger。

---

## 7. 評估設計（目標值）

| 指標 | 定義 | 目標 |
|---|---|---|
| CSR | Constraint Satisfaction Rate，硬性限制滿足率 | ≥ 85% |
| EGR | Evidence Grounding Rate，數值可追溯比例 | ≥ 95% |
| False-Safe Rate | 實際不安全卻被判為安全的比例 | ≤ 2% |
| Hiking-time MAE | 步程估計平均絕對誤差 | ≤ 20% |
| Expert acceptability | 專家可接受度（5 點量表） | ≥ 4.0 |
| SUS | 系統易用性量表 | ≥ 75 |
| P95 latency | 端到端回應時間 | ≤ 60 秒 |

- 資料集：30 條路線 × 3 種人物設定 = 90 個核心情境，加上 30 個壓力／對抗案例，共 **120 案例**。
- 上述數值為**驗收門檻**，實驗尚未執行。

---

## 8. 文件導覽

`DESIGN.md` 依下列順序撰寫，建議從 §1 讀起：

| 章節 | 內容 |
|---|---|
| §1–§2 | 問題定義、需求 |
| §3–§4 | 系統架構、狀態機、元件職責與工具契約 |
| §5–§7 | 資料來源、AI／分析模型、領域知識與時序知識圖譜 |
| §8 | 演算法與最佳化 |
| §9 | 實作對照、測試策略與里程碑 |
| §10 | How to Run |
| §11 | 結果與評估協定 |
| §12–§13 | 限制與風險、後續工作 |
| §14 | 參考文獻 |
| 附錄 A–B | Evidence Ledger 範例、三個候選的比較介面 |

---

## 9. 授權與致謝

本專案為課程作業，僅供學術使用。資料來源包括內政部、國家公園署、中央氣象署、上河文化與相關學術文獻，使用時請遵循各來源之授權條款。完整引用請見 `Proposal/Proposal_Document.docx` 的 References 與 `DESIGN.md` 附錄。
