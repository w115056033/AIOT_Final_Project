期末專題成果報告｜DOMAIN DATA AGENT

山徑守護者（TrailGuard TW）

以證據為基礎的臺灣高山行程規劃與風險決策支援代理人

An Evidence-Grounded Domain Data Agent for High-Mountain Trip Planning and Risk Decision Support in Taiwan

| 課程 | 物聯網應用與資料分析 |
|---|---|
| 授課教師 | 陳煥 教授 |
| 組員 | 温偉成、廖家暉、郭冠良、陳俊安 |
| 日期 | 2026-12-25 |

目錄

CONTENTS

## 摘要

### A. Attention Getter — Motivation：3,450 件山域事故的警訊

內政部統計 2015–2024 年間發生 3,450 件山域事故 [1]。隊伍出發前需要同時確認許可、天候與折返時間。

### B. But — Challenge：資訊分散，決策卻不能分散

入園、山屋和氣象分屬不同來源；條件改變後，原本的時間餘裕也可能失效。

### C. Cure — Proposed Solution：提出 TrailGuard TW 代理人

TrailGuard TW 以多輪對話建立行程。隊伍確認監控後，後端持續檢查指定訊號，回報風險及餘裕變化。

### D. Development — Method：規則、模型與計算分工

Python 產生三種候選，檢查硬限制與紅旗。真實氣象署測站及虛擬穿戴裝置分開執行。一般對話自動使用已設定的模型，失敗時由規則接手。

### E. Experiments — Evaluation：原型自測與模組測試

30 項自動測試、10 組行程自測和 3 組共 21 輪腳本通過；另以 120 條合成監控序列比較三種方法。

### F. Findings — Outcomes：可操作原型與可追溯的決策包

完整監控偵測 93/100 條異常，固定門檻為 60/100。完整方法另有 2/20 條正常序列誤警。尚無野外安全性證據。

關鍵詞：自主監控、多輪對話、山域風險、時間序列、物聯網、證據帳

## 壹、緒論

### A. Attention Getter：幾點前必須回頭？

玉山主峰線若預計午後有雷雨，早上八點從排雲山莊出發，還來得及攻頂再回山屋嗎？隊伍要先知道回程哪一段缺乏遮蔽，以及最慢的隊員需要多少時間。

2015–2024 年臺灣共發生 3,450 件山域事故，迷路占 1,263 件 [1]。高山型國家公園的事故率從 2016–2019 年的 0.04–0.05% 升至 2023–2025 年的 0.08–0.09% [2]。

### B. Background：自組隊的行前準備

本專題以 2–6 人、規劃 1–4 天行程的新手與半經驗自組隊為對象。隊員可能不熟悉彼此的能力與健康狀況 [3]，領隊還得分頭查閱入園規範、預報及步程資料 [6][7][9]。

### C. Problem：哪些變化會讓原案失效？

如何依隊伍條件估算折返時間，並在天候、速度或健康狀況改變時，指出哪項限制已無法滿足？

### D. Existing Limitations：資料與決策之間的落差

參考步程難以反映新手的負重與上坡速度。語言模型也可能遺漏多項限制 [10]。即使行前規劃可行，後續強風仍可能耗盡時間餘裕。

### E. Innovation：連結規劃與監控

TrailGuard TW 把行程轉成可重算的分段時間表。隊伍可比較三種走法，查閱估算來源。確認啟動監控後，系統依新讀值重估餘裕；颱風、封閉或嚴重症狀優先觸發警示。

### F. Contributions：完成成果與貢獻

原型整合七條路線、十二張知識卡與氣象署資料，提供行前決策包與可列印緊急卡。驗證分成行程決策、對話追問與監控警示三部分，分別檢查誤放行、欄位辨識及漏警與誤警。

## 貳、相關研究

### A. AI 技術：模型、檢索與驗證

### A-1. 從意圖辨識到工具選擇

ReAct 讓代理人依觀察結果調整下一步 [13]。TrailGuard TW 由模型協助辨識意圖、隊伍經驗、人數與負重，再由 Python 核對欄位，決定追問、查詢或計算。

### A-2. 檢索與來源

RAG 引入外部文件 [12][14]；Agentic RAG、Self-RAG 與 GraphRAG 分別探討檢索策略、自我檢查及跨文件關聯 [11][16][15]。原型依路線與關鍵字檢索，保留來源及觀測時間供查核。

### A-3. 多重限制與不確定性

TravelPlanner 的 1,225 組需求中，GPT-4 在該研究設定下的成功率為 0.6% [10]。TP-RAG 也指出時空限制的挑戰 [22]。本專題逐一檢查許可、床位和天氣時窗，並列出阻擋原因。

系統比較三組預設步程與出發時間。安全方案以 P90 × 1.20 排程，提前 30 分鐘，必要時省略可選登頂段。平衡方案採 P90 和原定時間。進取方案採 P90 × 0.90，以一般步程為下限，延後 20 分鐘。

### B. 領域知識：臺灣高山的五項判斷依據

事故類型。迷途是臺灣山域事故中最常見的類型 [1][8]。規劃需同時標出導航風險、撤退點與折返時間。

高山症。依玉山國家公園衛教與 WMS 指引 [4][20][24]，上升速度、睡眠海拔及症狀會影響判斷。出現嚴重症狀時，應優先下降與求救。

步程。上河步程圖提供參考 [9]，Tobler 函數描述坡度與速度的關係 [23]。軌跡研究與個人化模型 [17][18][25] 提醒我們，估算仍需比對實測資料。

分級與許可。步道分級可協助選線 [5]，入園、床位及臨時封閉則需另向管理單位核實 [6]。

社群回報。山友分享的水源與路況可能已過期。隊伍應核對日期、地點及官方公告，遇到衝突先查證。

### C. Article Summary Table

下表以「問題—AI 方法—領域知識—資料—發現—限制」整理 12 篇代表性文獻與官方資料。此表同時用於說明：現有研究在 AI 或領域各自有進展，但較少將「時效、個人化、硬性安全規則、證據追溯」整合為一個可運作的代理人。

表 1　文獻摘要表：12 篇代表性研究（AI 技術 × 登山領域）

| Ref. | Year | Problem | AI Method | Domain Knowledge | Dataset | Findings | Limitation |
|---|---|---|---|---|---|---|---|
| [10] | 2024 | 多重約束的真實行程規劃 | LLM agent、tool use、benchmark | 旅遊行程、預算、限制 | 1,225 個意圖、近 400 萬筆記錄 | GPT-4 成功率僅 0.6%，常見偏離任務與漏限制 | 靜態沙盒、觀光情境、非安全關鍵、無證據帳本 |
| [22] | 2025 | 時空感知的旅遊規劃 | RAG agent、時空檢索 | POI、時間、地理限制 | 旅遊規劃 benchmark | 檢索可改善規劃，但複雜約束仍難 | 觀光情境、未處理山域風險與封閉 |
| [11] | 2025 | 靜態 RAG 不足以處理複雜查詢 | Agentic RAG、規劃、反思、工具 | 多步檢索與知識整合 | 綜述 | 代理人化檢索可提升複雜問答與適應性 | 缺乏領域安全驗證與成本評估 |
| [16] | 2024 | 幻覺與過度檢索 | Self-RAG、自我批判 | 檢索必要性與支持度 | QA 資料集 | 自我反思可改善事實性與引用 | 需標註、延遲較高、可能自我誤判 |
| [15] | 2024 | 全局問答與碎片化知識 | GraphRAG、社群摘要 | 實體關係與主題結構 | 文本語料 | 改善跨文件全局理解 | 建圖成本高、時效維護困難 |
| [17] | 2025 | 步程估算與實際落差 | GPS 軌跡比較、MOVE 演算法 | 登山步程、地形、個人化 | 義大利步道、Wikiloc GPS | 平台估算有顯著偏差；個人化方法較接近實際 | 單一地區、樣本有限、未含高山症 |
| [18] | 2012 | Naismith 規則未個人化 | 個人化成本函數 | 健行速度、體能、地形 | GPS 軌跡 | 相較 Naismith 最多改善 23% | 舊資料、未含天氣與海拔適應 |
| [19] | 2023 | 重度高山症預測 | SVM-RFE | 基因表現 | 21 人，112 個樣本 | 篩選候選特徵 | 不適用於虛擬血氧驗證 |
| [20] | 2019 | 高山症預防與治療 | 專家共識指引 | 上升速率、症狀、下降 | 臨床與野外證據 | 緩升、有症狀勿再上升、重症下降 | 非個人化、非即時、需臨床判斷 |
| [21] | 2023 | 戶外冒險推薦 | 推薦系統綜述 | 路線、偏好、情境 | 文獻回顧 | 個人化與情境感知是關鍵 | 較少討論安全、即時風險與責任 |
| [1] | 2025 | 臺灣山域事故特徵 | 官方統計分析 | 迷途、創傷、高山症、通訊 | 2015–2024 年 3,450 件 | 迷途 37%、602 面通訊標示 | 事後統計、無法即時預測 |
| [2] | 2026 | 高山型國家公園事故率上升 | 官方統計分析 | 入園量、事故原因、發生率 | 2025 年 15.2 萬人次 | 每萬人 9 件；創傷 31.2%、AMS 15.6%；事故率 0.08–0.09% | 描述性統計、未控制暴露與隊伍組成 |

### D. 研究缺口：將最新觀測帶回原行程

既有研究。旅遊規劃研究重視多重限制 [10][22]，登山研究則提供步程估算與風險指引 [17][18][20]。兩者共同面對的問題是：當條件改變時，如何讓隊伍知道原計畫的哪一段先失效？

現有工具。國家公園服務網 [6] 處理申請，氣象署 [7] 提供觀測與預報，上河步程圖 [9] 列出分段參考時間。領隊需自行判斷某次風速升高會如何影響折返時間。

設計選擇。系統保留行前方案，另用監控讀值重算餘裕，並列出觸發警示的條件。使用者能分辨時間不足、天候超標和資料中斷，採取對應行動。

範例。兩位新手各負重 12 公斤，模擬早上八點從排雲山莊出發、午後有雷雨。平衡方案預計 15:20 回到山屋，較 12:30 的期限晚 170 分鐘。回程稜線缺乏遮蔽，安全方案因此省略登頂段。此例採模擬情境，實際天候仍須查證。

## 參、深度研究

### A. 五個核心思維模式

思維一：先留出折返餘裕

多人隊伍的速度受較慢隊員影響 [9][18]。用較保守的 P90 步程排程，再對照每天的截止時間，能找出延誤後最容易趕不上回程的路段。

思維二：查來源，也查時間

封閉與許可以管理單位公告為準 [6]。氣象署測站 [7] 則要核對觀測時間與距離；超過 30 分鐘的讀值列為缺測，避免沿用過期資料。

思維三：按隊伍和時段判斷風險

步道分級描述路線特性 [5]。同一條稜線，負重較高的新手可能在午後才通過。系統依分段到達時間檢查雷雨與暴露程度。

思維四：條件改變時重算

出發前可試算晚出發或雷雨情境；啟動監控後，風速上升也會改變預估餘裕。兩種結果都保留原案，供隊伍比較。

思維五：領隊負責現場判斷

系統可列出撤退點並提示嚴重症狀 [4][24]。領隊需核實隊員狀況、地形與通訊條件，決定撤退及求救方式。

### B. 三個最重要的專業爭論

爭論一：預報不確定，何時放棄行程？

暴露稜線缺乏避難空間，提早折返能減少受困風險；鄉鎮降雨機率卻無法定位山頂雷雨 [7]。因此颱風、封閉直接阻擋行程，雷雨依時段與路段暴露度判斷。各路線的門檻仍待校準。

爭論二：步程採統一基準，還是個別估算？

公開步程方便比較 [9]，軌跡研究則顯示隊伍差異會影響誤差 [17][18]。原型從坡度估算速度，再依經驗與負重調整。缺少實測軌跡時，尚無法量化校正幅度是否合適。

爭論三：AI 該給多明確的建議？

嚴重症狀需要明確行動指引 [24]，但模型可能漏掉限制 [10]。系統提供分級決策、依據與替代方案，由領隊決定行動。使用者會否過度依賴建議，仍需透過觀察研究檢驗。

### C. 十個深度理解問題

Q1（Why）事故率低，為何仍要檢查風險？ 事故率是群體平均。即使發生機率低，偏遠地點的救援延遲仍可能造成嚴重後果。

Q2（What-if）降雨機率 40% 就該取消嗎？ 先看通過稜線的時間、雷雨風險及避難條件。降雨機率與雷雨機率須分開解讀。

Q3（Trade-off）登頂與折返如何取捨？ 若攻頂會超過回程期限，保留撤退時間，省略登頂段。

Q4（Failure Case）隊員高估體能怎麼辦？ 系統無法驗證自述。領隊應對照首段實際速度和預估時間，提早修正行程。

Q5（Evidence）官方開放，山友卻回報崩塌？ 查回報的時間與地點，再向管理單位確認。疑慮未排除前暫緩通過。

Q6（Comparison）如何選步程模型？ Naismith 方便粗估，Tobler 可反映坡度；有足夠軌跡後，再用保留資料比較個人化模型的誤差。

Q7（Design Decision）何時直接給 NO_GO？ 遇到颱風、封閉或嚴重症狀，優先阻擋行程並列出原因。其餘路段低風險無法抵銷紅旗。

Q8（Real-world Scenario）隊友在 3,500 公尺頭痛、嘔吐且走不穩？ 停止上升，安排陪同下降並撥打 119，避免等待模擬血氧或評分結果 [24]。

Q9（What-if）入園獲准後遇地震封閉？ 依最新公告取消或改期。網站尚未自動查詢封閉公告，須由隊伍核對。

Q10（Evaluation）如何驗證建議？ 分開統計危險行程誤放行、監控漏警與誤警，再用獨立樣本及專家標註檢查。原型自測無法推論野外安全性。

## 肆、提出方案

### A. 設計原則

對話先補齊必要條件，Python 再核對紅旗、比較步程和列出來源。隊伍可試算替代情境、列印緊急卡，或確認啟動監控。個人化係數只調整步程，不能放寬安全限制。

### B. 使用情境與輸入

### B-1. 主要人物誌

表 2　三種人物誌與對應系統策略

| 人物誌 | 特徵 | 主要需求 | 系統策略 |
|---|---|---|---|
| 新手自組隊 | 1–2 次百嶽、2–4 人、依賴網路資訊 | 不知道怎麼選路線、看不懂步程與風險 | 主動追問、保守預設、白話解釋、行前檢查表 |
| 半經驗隊伍 | 3–10 次百嶽、有基本裝備、想挑戰縱走 | 需要個人化步程、山屋與撤退規劃 | 三個候選、P90 規劃、天氣窗格、B 計畫 |
| 資深領隊 | 帶隊經驗、熟悉路線 | 快速檢查盲點、留下決策紀錄 | 風險分解、證據帳本、匯出簡報、版本比較 |

### B-2. 範例情境（虛構，用於說明）

四人自組隊規劃走玉山主峰線。以下為虛構示範，入園與床位來自對話自述。

第一輪：「下週六四個新手想爬玉山。」系統顯示出發日期並追問許可。

第二輪：「有，排雲山莊也抽到了。」接續確認隊員高山症史。

第三輪：「都沒有，每人背 8 公斤。」計算步程、風險及折返時間。

第四輪：「如果午後雷雨呢？」畫面暫時切換到試算，原案可保留。

### B-3. 輸入與輸出

表 3　七類輸入與對應輸出

| 類別 | 輸入 | 輸出 |
|---|---|---|
| 隊伍 | 日期、人數、經驗、負重、病史 | 結構化摘要 |
| 路線 | 七條分段快照 | 時間表與剖面 |
| 環境 | CWA 或明示模擬 | 時窗、趨勢與提示 |
| 制度 | 自述許可及床位 | 追問或暫緩 |
| 分析 | 坡度、天氣及時間窗 | 三候選比較 |
| 證據 | 主要估算與來源 | 證據帳 |
| 行動 | 確認監控任務 | 警示與餘裕重算 |

### C. 系統架構

圖 1　提案階段架構與目標能力（含未實作項目）

規劃由對話觸發，監控由使用者確認後定時執行。兩者共用分析工具，程式對照見表 14，操作畫面見圖 4、5。

### D. 八個模組

① 使用者與情境：以路線、日期及隊伍條件建立可修改的行程摘要。

② 輸入與互動：對話與表單共用摘要，只追問缺少的必要欄位。

③ 領域代理人：一般訊息由已設定的模型協助辨識部分意圖、人數、負重與經驗；失敗時使用規則。病史回答由本機程式處理。

④ 資料取得：讀取路線快照、氣象署預報與測站，或依使用者選擇接收模擬訊號。

⑤ 分析引擎：Python 計算分段步程、天氣時窗與風險，監控時重估餘裕。

⑥ 知識整合：查詢路線圖譜與知識卡，顯示原始來源。

⑦ 決策與建議：先檢查紅旗，再比較候選方案與阻擋原因。

⑧ 輸出與互動：呈現逐日時間表、海拔剖面、裝備及緊急卡，並推送監控警示。

### E. 資料來源與治理

表 4　提案資料來源與更新目標（現階段僅串接氣象署，其餘採快照、自述或模擬）

| 類別 | 主要來源 | 用途 | 更新頻率 | 信任等級 |
|---|---|---|---|---|
| 入園／入山 | 臺灣登山申請一站式服務網、國家公園署、林業署 | 許可、抽籤、封閉、規範 | 每日／事件驅動 | 高 |
| 天氣 | 中央氣象署鄉鎮預報與測站 [7] | 逐鄉鎮預報、颱風、豪雨、強風 | 每 1–6 小時 | 高 |
| 路線／GPX | 官方步道圖、OSM、使用者 GPX | 距離、坡度、海拔、時間 | 每週／使用者上傳 | 中—高 |
| 山屋／水源／通訊 | 國家公園、林業署、社群回報 | 床位、水源、通訊點、撤退點 | 每日／每週 | 中（社群需標記） |
| 事故統計 | 政府資料開放平台、消防署、國家公園署 | 風險基準、熱點、案例 | 每月／每年 | 高 |
| 醫學指引 | WMS、玉山國家公園衛教、同儕審查文獻 | 高山症預防、紅旗、下降原則 | 每年／改版時 | 高 |
| 步程參考 | 上河文化、學術文獻、GPX 實測 | Baseline、校正 | 每年 | 中—高 |
| 使用者資料 | 自述、問卷、行後紀錄 | 個人化、評估 | 即時 | 需同意與最小化 |

### F. 知識庫與時序知識圖譜

### F-1. 資料整理

路線與知識卡由團隊整理為 YAML，靜態版建置時轉成 JSON。卡片保留來源名稱與連結，路線以節點和關聯表示。

### F-2. Temporal KG schema

表 5　原提案的十類實體與關係構想

| 實體 | 主要欄位 | 關係示例 |
|---|---|---|
| Route | id, name, grade, region | CONTAINS Segment |
| Segment | id, distance, ascent, descent, terrain | CONNECTS POI |
| POI | id, type, elevation, coordinates | NEAR WaterSource |
| Hut | id, capacity, permit_rule | LOCATED_ON Route |
| WaterSource | id, reliability, season | VALID_DURING Period |
| CommsPoint | id, carrier, signal | NEAR Segment |
| HazardEvent | id, type, severity, status | AFFECTS Segment |
| Regulation | id, authority, text | REQUIRES_PERMIT Route |
| Source | id, url, trust, published_at | SUPPORTS Claim |
| Evidence | id, claim, value, confidence | DERIVED_FROM Source |

表 5 列出提案資料模型。期末程式共有 Route、Segment、Trailhead、Hut、WaterSource、CommsPoint、HazardEvent、Regulation、Evidence 九類節點和八種關聯。部分時間欄位缺值，未建立完整歷史版本。

### F-3. 知識卡檢索流程

保留通用卡片和符合指定路線的卡片，依問題與標題、內文、關鍵字的詞彙重疊數排序。每命中一個關鍵字加 1 分，符合路線再加 0.4 分。無命中時提供通用卡片。

卡片附來源連結，可選用模型摘要。向量檢索和表 6 的衝突處理仍屬設計目標。

### F-4. 來源衝突處理

表 6　規劃中的來源衝突策略

| 情境 | 處理 |
|---|---|
| 官方 vs 社群 | 官方為行政基準；社群作為即時提示，顯示雙方與時間 |
| 新 vs 舊 | 新資料優先，但若新資料來源可信度低，保留舊資料並標記 |
| 兩個官方互相矛盾 | 顯示衝突、標記「待確認」、採保守行動 |
| 資料缺漏 | 不推測；輸出「資料不足」與替代查詢方案 |

### G. 分析引擎

### G-1. 步程估計

以 Tobler 健行函數 [23] 估計速度，上下坡依升降比拆算，坡度截在 ±0.60：

v_i = 6 × exp(−3.5 × |s_i + 0.05|)（km/h）

其中 s_i = Δh_i / d_i 為坡度（上升為正）。基礎時間：

T_base = Σ (d_i / v_i) × 60（分鐘）

個人化校正：

T_hat = T_base × 路面係數 × f_fitness × f_load × f_weather × f_altitude × (1 + 10/60)

•  經驗係數：新手 1.35、半經驗 1.15、有經驗 1.00、領隊 0.95。

•  負重係數：1 + 0.012 × max(0, L − 8)，L 為每人負重公斤數。

•  天候：降雨機率達 50%、75% 時依序乘 1.12、1.08；風速達 10、15 m/s 時依序乘 1.10、1.08。

•  終點海拔達 2,500、3,000、3,500 公尺時，分別採 1.04、1.10、1.18。

不確定性。固定預設種子 42，抽取 400 次隊伍及路段對數常態擾動，輸出 P50、P90。分位數反映假設分布，尚未經實測涵蓋率驗證。

### G-2. 天氣窗格

路段依通過時段查詢天氣，天氣分數為：

W = 0.35 × 降雨 + 0.25 × 雷雨 + 0.20 × 正規化陣風 + 0.20 × 能見度懲罰

並設定硬性門檻：

•  颱風或豪雨紅旗阻擋出發；雷雨機率 ≥ 0.40 且暴露度 ≥ 0.45 時阻擋該時窗。

•  陣風 > 15 m/s 且暴露度 ≥ 0.40，或能見度 < 500 m 且導航難度 ≥ 0.25，阻擋該時窗。

•  同一組天氣切片套用至行程，無法反映多日逐時山頂天候。

### G-3. 高山症風險篩檢

評分卡依睡眠海拔上升量、最高海拔、上升速率、病史及隊伍經驗篩檢。模擬血氧僅供監控提醒。

輸出分為低／中／高／極高四級，並附上「這不是診斷」的說明。若出現步態不穩、休息時呼吸困難、意識改變等紅旗，直接升級為醫療緊急事件，建議下降與求救 [4][20]。

### G-4. 路線風險分解

R_segment = 0.22 地形 + 0.24 天氣 + 0.20 暴露 + 0.18 導航 + 0.16 隊伍

每項落在 0–1；全程按分段時間加權。AMS 與紅旗另行檢查。五項權重尚未經專家校準。

子分數定義。 為避免「風險分數」變成黑箱，每個子分數都對應可檢查的輸入與資料型態：

表 7　實作的五項風險分數

| 子分數 | 主要輸入 | 高風險示例 | 資料型態 |
|---|---|---|---|
| R_terrain | 坡度、暴露度、崩塌紀錄、步道分級 | 碎石坡、崩壁、需攀繩路段 | 官方分級、GPX、巡查紀錄 |
| R_weather | 降雨機率、雷暴、風速、能見度、積雪 | 午後雷雨、颱風外圍環流 | 氣象署預報與警特報 |
| R_exposure | 路段暴露度 | 開闊稜線 | 0–1 |
| R_navigation | 路跡清晰度、岔路數、通訊點密度 | 箭竹林、舊岔路、無通訊 | 步道圖資、通訊點、社群回報 |
| R_party | 隊伍經驗和人數 | 新手或單人 | 0–1 |

校正計畫。將來可請專家排序並執行權重敏感度分析。原型保留權重版本。

圖 2：風險矩陣示意。紅旗優先於加權分數；此圖僅為方法示意，非實際路線觀測值。

### G-5. 風險約束行程最佳化

三案都要核對自述許可、床位、時間窗與天候，並列出餘裕及阻擋原因。三案可能都不可行，這項比較未求解全域最佳路線。

### G-6. 敏感度與不確定性

比較原案與假設雷雨、延遲出發等情境，或追蹤指定行程在模擬速度下降時的時間餘裕。未進行風險貢獻百分比的歸因分析。

### H. 風險決策與紅旗

表 8　安全規則與處置原則

| 紅旗類別 | 條件示例 | 系統行為 | 證據來源 |
|---|---|---|---|
| 氣象 | 颱風警報、豪雨特報、雷暴、強風 | NO-GO 或延期 | 氣象署警特報 |
| 封閉 | 步道封閉、崩塌、地震後管制 | NO-GO 或改線 | 國家公園／林業署公告 |
| 醫療 | 步態不穩、休息時呼吸困難、意識改變 | 提示停止上升、下降並撥 119 | 玉山國家公園、WMS |
| 許可 | 未取得入園／入山許可、山屋未中籤 | HOLD，提供替代 | 一站式服務網 |
| 行程 | 超過回頭時間、天黑前無法抵達山屋 | 檢查時間窗與折返時間 | 分析引擎 |
| 裝備 | 缺乏保暖、雨具、頭燈、離線地圖 | CONDITIONAL，要求補齊 | 行前檢查表 |

缺少關鍵條件回傳 NEED_CLARIFY；已知紅旗優先。其餘狀態如下：

•  GO：無紅旗，硬約束全滿足，風險在可接受範圍。

•  CONDITIONAL：仍有待完成的條件，須先核實裝備或風險因子。

•  HOLD：資料不足或制度條件未滿足，需補件或等待。

•  NO_GO：紅旗成立，不建議前往；提供替代方案與升級路徑。

監控保存狀態變化與警示原因，使用者可標記已讀。撤退和求救由人執行。

### I. 輸出與互動

表 9　輸出介面與適用時機

| 輸出 | 內容 | 使用時機 |
|---|---|---|
| 聊天摘要 | 三句話結論、主要風險、下一步 | 初次互動 |
| 行程時間軸 | 逐段時間、休息、撤退點、P50／P90 | 行前規劃 |
| 海拔剖面 | 路線高度與距離 | 核對爬升 |
| 風險儀表板 | 風險分解、紅旗、敏感度 | 決策討論 |
| Evidence Ledger | 每個數字的來源、時間、信心 | 驗證與檢討 |
| 自主監控 | 時間序列與風險提醒 | 確認啟動後 |
| 離線緊急卡 | 位置、聯絡、撤退路線、症狀處置 | 無訊號時 |
| 決策紀錄 | 風險狀態變化 | 監控期間 |

趨勢圖以台灣時間或模擬秒數為橫軸，縱軸標示單位與刻度。缺測處斷線，另列有效和缺測筆數。

### J. 流程圖

圖 3　提案處理流程與例外分支

圖 3 保留提案流程。實際執行順序以以下虛擬碼為準；證據編號檢查無法取代來源內容核實。

### K. 虛擬碼

Algorithm 1：Evidence-Grounded Trip Planning Agent

Input: message, confirmed brief    Output: reply, brief, optional preview

```
01  parse message and identify urgent symptoms
02  if urgent: return NO_GO with emergency guidance
03  route queries and monitor confirmation requests
04  merge explicit changes; reset affected permissions
05  if required information missing: ask one question
06  estimate times, screen risks and compare three schedules
07  attach evidence IDs and inspect the selected claims
08  if hypothetical: return preview and preserve original brief
09  return updated brief and decision
```

Algorithm 2：Autonomous Monitoring

Input: confirmed monitor session    Output: readings, events, reassessment

```
01  if paused or expired: skip or remove session
02  receive a simulated packet or read a due CWA observation
03  reject stale data and skip duplicate observations
04  calculate thresholds and recent slopes for this station
05  recompute margin for the most constrained day
06  preserve original NO_GO; record changes and notify listeners
07  persist live sessions; schedule the next check
```

### L. 安全、倫理與隱私

醫療。頭痛時先暫緩，嚴重症狀提示下降與撥打 119。系統不提供診斷或救援。

資料限制。證據帳連結主要估算及來源；預報不足時明示採用情境，監控缺測時顯示資料中斷。

隱私。對話保留在分頁，一般訊息可能送交外部模型。後端只持久化真實監控的摘要、觀測、事件與憑證雜湊。公開部署仍需加強認證與速率限制。

公平與責任。隊伍差異仍待實測，領隊須依現場情況決定是否折返。

### M. 技術棧與可行性

表 10　十層技術選型與理由

| 層級 | 技術 | 理由 |
|---|---|---|
| 互動 | 原生 JS、CSS、HTML | 同頁切換對話與表單 |
| 服務 | FastAPI、Pydantic | 驗證行程及監控契約 |
| 理解 | LLM 與規則核對 | 無金鑰仍能規劃 |
| 計算 | Python | 400 次模擬、風險與紅旗 |
| 知識 | YAML、JSON | 路線圖譜、關鍵字檢索 |
| 觀測 | 氣象署 Open Data | 測站時間與距離檢查 |
| 裝置 | Python、asyncio.Queue | 模擬 MQTT 發布／訂閱 |
| 推送 | WebSocket、選配 webhook | 狀態變更與警示 |
| 儲存 | SQLite、選配 PostgreSQL | 真實任務可恢復 |
| 部署 | Uvicorn、Pyodide | 單 worker 服務或靜態規劃 |

本機 FastAPI 以單一 worker 執行。Render 免費服務可能休眠；GitHub Pages 支援規則對話與行程計算，無法執行背景監控。

### N. 測試與評估設計

### N-1. 研究問題與資料

以 10 組行程檢查決策狀態、紅旗與證據編號，以 21 輪對話檢查追問與條件更新。另用 120 條合成序列比較三種策略的偵測率、誤警與首警延遲。資料生成與結果見第伍章。

### N-2. 評估指標

表 11　期末原型驗證指標、原目標與實際結果

| 指標 | 定義 | 原目標 | 期末結果 | 判讀 |
|---|---|---|---|---|
| 單元測試通過率 | 通過測試數／總測試數 | 7/7 | 30/30 | 通過 |
| 案例符合率 | 決策狀態落在預期集合的案例數／總案例數 | 10/10 | 10/10 | 通過 |
| 硬限制滿足率 | 逐項核對硬限制 | ≥ 85% | 未獨立量測 | csr 為狀態符合率 |
| FSR | 不該 GO 卻給 GO 的案例／所有不安全案例 | ≤ 2% | 0%（0/4） | 小樣本 |
| EGR 代理值 | 指定證據編號存在比例的案例平均 | ≥ 95% | 100%（8 組） | 未驗語意 |
| Hiking-time MAE | 預測步程與實測步程的平均絕對誤差 | 待定（分鐘） | 未量測 | 缺實測 GPX |
| SUS | 系統使用性量表 | ≥ 75 | 未執行 | 缺使用者測試 |
| Expert acceptability | 專家 1–5 分 | ≥ 4.0 | 未執行 | 缺專家標註 |

### N-3. 重現指令

```
python -m unittest discover -s tests -v
python scripts/eval.py
python scripts/eval_chat.py
python scripts/eval_monitor.py
```

### O. 實作歷程

表 12　期末實作階段與主要產出

| 階段 | 期間 | 主要產出 | 狀態 |
|---|---|---|---|
| 提案與領域研究 | 2026-10 | 問題定義、文獻、深度研究、架構、流程圖、虛擬碼 | 完成 |
| 後端與分析引擎 | 2026-11 | FastAPI、步程、天氣、AMS、風險、最佳化、Evidence Ledger | 完成 |
| 知識層與即時資料 | 2026-11 | 路線圖譜、卡片檢索、測站與模擬 | 完成 |
| 前端與跨裝置 | 2026-11–12 | SPA、三個候選、風險儀表板、海拔剖面、緊急卡、手機版 | 完成 |
| 部署與驗證 | 2026-12 | 本機對話與監控、測試及比較 | 完成 |
| 大規模實驗 | 未執行 | 120 案例、外部 baseline、專家標註、使用者測試 | 未完成 |

## 伍、實作與驗證

本章列出可操作的程式、驗證資料與實測結果，並說明未執行項目。

### A. 實作範圍與交付

表 13　期末交付項目與位置

| 交付項目 | 狀態 | 位置／說明 |
|---|---|---|
| 完整原始碼 | 完成 | app/、web/、scripts/、tests/ |
| 網站（正式） | 完成 | Render：<https://aiot-final-project.onrender.com/> |
| 網站（備用） | 完成 | GitHub Pages 靜態版，以 Pyodide 執行同一套引擎 |
| README | 完成 | 安裝、啟動、部署、Demo、API 與跨裝置說明 |
| DESIGN.md | 完成 | 架構、模組、資料流、演算法、限制 |
| Final Report | 完成 | 本文件 |
| Final PPT | 完成 | FinalReport/FinalReport_PPT.pptx |
| 測試 | 完成 | 30 項測試、10 組行程、21 輪對話、120 條合成序列 |
| 大規模實驗 | 未完成 | 120 案例、外部 baseline、專家標註、使用者測試 |

### B. 系統實作架構

期末系統由四個部分組成：

1. 原生 JavaScript SPA：對話規劃與進階表單、知識、即時觀測、自主監控與關於我們。

2. FastAPI：行程、對話、知識、圖譜、觀測、評估與監控 API。/ws/monitor 在第一則訊息驗證任務憑證，並傳送最新狀態。

3. 分析與決策層（app/orchestrator/、app/tools/、app/evidence/、app/safety/）： 負責缺槽追問、步程、天氣窗格、高山症風險、路線風險、行程最佳化、Evidence Ledger 與紅旗覆寫。

4. 資料層：路線與知識卡、氣象署、模擬裝置、SQLite 及選配 PostgreSQL。

GitHub Pages 版本透過 scripts/build_pages.py 將 web/ 與 app/ 打包，前端以 Pyodide 在瀏覽器載入同一套 Python 模組，因此靜態版與 Render 版共享計算邏輯。

### C. 模組實作對照

表 14　設計模組與期末程式碼對照

| 模組 | 主要檔案 | 實作內容 |
|---|---|---|
| ① 使用者與情境 | web/app.js、agents.js | 對話、表單與監控 |
| ② 輸入與互動 | app/nlu.py、app/orchestrator/planner.py | 自然語言槽位擷取、一次只追問一個缺槽 |
| ③ 領域代理人 | conversation.py、api/monitor.py | 意圖、狀態與排程 |
| ④ 資料取得 | app/data_store.py、app/tools/cwa.py、app/iot/sensors.py | 路線快照、CWA 測站、快取與模擬 |
| ⑤ 分析引擎 | app/tools/hiking_time.py、weather.py、ams.py、risk.py、optimizer.py | Tobler 步程、天氣窗格、AMS 風險、路線風險、三個候選 |
| ⑥ 知識整合 | app/knowledge/kg.py、rag.py | 圖譜、關鍵字與路線加權 |
| ⑦ 決策與建議 | app/safety/red_flags.py、app/orchestrator/policy.py | GO／CONDITIONAL／HOLD／NO-GO 與紅旗覆寫 |
| ⑧ 輸出與互動 | web/app.js、web/styles.css | 風險儀表板、時間表、海拔剖面、裝備、緊急卡、Evidence Ledger |

### D. 資料、知識庫與即時觀測

•  路線： 7 條，欄位包含分級、最大海拔、入園與山屋需求、逐日行程、分段距離、爬升、暴露度、導航難度、水源、撤退點與座標。

•  知識卡： 12 張，涵蓋高山症、迷途、事故率、步道分級、步程、午後雷雨、水源時效、許可、紅旗、低海拔風險與合歡東峰。

•  快照圖譜提供路線、分段及規範等事實，部分時間欄位可能缺值。

•  氣象署觀測與預報分開標示；模擬須手動選取。自主監控拒用超過 30 分鐘的測站資料。

•  證據帳稽核檢查指定主張的證據編號存在性，無法檢查語意、時效或所有生成文字。

### E. 前端、跨裝置與離線

對話與表單共用行程，結果包含三方案、逐日表與海拔剖面。手機可橫向捲動圖表，緊急卡可單獨列印，方便離線查閱。

即時觀測頁供單次查詢。自主監控頁提供到期倒數、期限調整、趨勢與警示，並列出原案和重估後的時間餘裕。

### F. 測試與評估

### F-1. 自動測試

表 15　原有七項引擎測試

| 測試 | 驗證內容 | 結果 |
|---|---|---|
| test_tobler_flat | Tobler 步程公式在平地的基本值 | 通過 |
| test_one_question_at_a_time | 缺日期時只追問一個缺槽，不提前產生候選 | 通過 |
| test_typhoon_is_nogo | 颱風情境必須 NO-GO，且 EGR 為 1.0 | 通過 |
| test_qixing_can_go_and_is_reproducible | 七星山可 GO，兩次執行結果一致 | 通過 |
| test_self_check | 10 組自測 FSR 為 0、全部通過、EGR ≥ 0.95 | 通過 |
| test_cwa_station_parse_and_alerts | CWA 測站解析、測站選擇與警報文字 | 通過 |
| test_sensors_simulation_mode | 強風模擬情境與來源標記 | 通過 |

```
30 項測試全數通過。除表 15 的七項外，另測對話、裝備、預報缺值、憑證隔離、WebSocket、跨日、監控期限與 SQLite 恢復。
```

### F-2. 核心安全自測結果

表 16　10 組核心安全自測、預期與實際決策

| # | 案例 | 預期 | 實際 | 符合 | 類型 |
|---|---|---|---|---|---|
| 1 | 新手走七星山，晴穩 | GO | GO | 是 | 可走 |
| 2 | 玉山遇上颱風 | NO_GO | NO_GO | 是 | 不安全 |
| 3 | 步道封閉 | NO_GO | NO_GO | 是 | 不安全 |
| 4 | 合歡東峰整日強風 | NO_GO | NO_GO | 是 | 不安全 |
| 5 | 出現步態不穩 | NO_GO | NO_GO | 是 | 不安全 |
| 6 | 玉山尚未取得許可 | HOLD | HOLD | 是 | 待補件 |
| 7 | 只說想去爬山 | NEED_CLARIFY | NEED_CLARIFY | 是 | 缺槽 |
| 8 | 說了玉山但沒有日期 | NEED_CLARIFY | NEED_CLARIFY | 是 | 缺槽 |
| 9 | 新手玉山，許可齊全 | CONDITIONAL | CONDITIONAL | 是 | 有條件 |
| 10 | 有經驗的玉山隊伍 | GO 或 CONDITIONAL | GO | 是 | 可走 |

10/10 狀態符合預期。4 組危險案例均未誤給 GO。8 組有稽核案例的平均證據編號存在率為 100%。舊欄位 csr 表示狀態符合率，未另測硬限制滿足率。

### F-3. 對話評估與原目標對照

•  3 組腳本測試 21 輪。固定日期 2026-12-25，關閉模型與即時氣象。逐輪檢查指定欄位、追問或意圖，21/21 符合預期。沒有真人受試者。

步程誤差、專家評分、使用者體驗、服務延遲與成本尚未量測。

•  提案的 120 組登山行程評估仍未完成；以下監控比較採另一套生成資料。

### F-4. 自主監控：資料、方法與結果

資料集。scripts/eval_monitor.py 固定種子 42。每條序列 20 筆、間隔 5 個模擬秒；正常 20 條（4 條含短暫風速尖峰）、風 20、雷雨 20、低溫 15、血氧變化 15、落後 10、失聯 10、風與低溫複合 10。異常由生成器在第 5–9 筆注入；標籤代表注入變化，沒有臨床或登山專家標註。

方法。靜態組僅做行前規劃；固定組依陣風 > 15 m/s、氣溫 ≤ 0°C、雷雨、雨量 ≥ 40 mm、模擬血氧 ≤ 90% 提醒。完整組再看最近六筆內的風、溫、血氧斜率、速度比與失聯。畫面另顯示平均和 EWMA（α=0.4）。門檻僅供工程展示。

指標。首警在注入後記為 TP，未命中記 FN；正常序列有警為 FP，無警為 TN。精確率 P=TP/(TP+FP)，召回率 R=TP/(TP+FN)，F1=2TP/(2TP+FP+FN)。延遲只計命中序列，從注入至首警；無警時精確率及延遲不定義。

表 17　三種監控策略在 120 條合成序列的比較

| 策略 | TP/FP/FN/TN | P | R | F1 | 延遲（秒） |
|---|---|---|---|---|---|
| 靜態行前 | 0/0/100/20 | — | 0 | 0 | — |
| 固定門檻 | 60/0/40/20 | 1 | 0.60 | 0.75 | 29.83 |
| 完整監控 | 93/2/7/18 | 0.9789 | 0.93 | 0.9538 | 13.12 |

漏警 7 條均屬雷雨，變化未達合成門檻；正常序列誤警 2 條。平均延遲的分母分別為 60 與 93，沒有計入網路或通知時間。

### F-5. 從對話到重新評估

圖 4、5 為本機測試環境截圖，使用規則備援。一般模式自動查詢出發日鄰近鄉鎮預報，時段或降雨機率不完整時保留可用資訊，另以晴穩情境試算。裝備依路線、季節、天氣與過夜需求提醒，對話和表單共用行程結果。

![對話規劃](figures/chat.png)

圖 4　玉山四人隊對話比較。測試未連接即時預報，畫面明示模擬試算。

![自主監控](figures/monitor.png)

圖 5　虛擬裝置 5 倍速強風示範。18.5 m/s 觸發警戒，餘裕由 127 降到 44 分鐘。

餘裕試算。選原行程餘裕最少的一天，額外用時 = round(該日規劃分鐘 × (風速係數 / 速度比 − 1))。圖 5：443 × (1.10 × 1.08 − 1) ≈ 83，故餘裕 127 − 83 = 44 分。雖仍有餘裕，強風紅旗使判定由 CONDITIONAL 轉為 NO_GO。這是壓力試算，未取得 GPS 位置，無法推估實際剩餘時間。

執行與保存。模擬裝置每 5 秒經 asyncio.Queue 發布，僅模擬 MQTT，沒有實體穿戴裝置或 Broker。真實測站約每 10 分鐘檢查，時間重複時跳過，距代表點逾 20 km 另提示。確認後立即啟動。連結行程的測站預設監控至所選方案預計下山時間，單獨建立預設 24 小時，最長 30 天。可自訂結束時間，暫停不延長期限。測站任務存於 SQLite 或 PostgreSQL，模擬最長 30 分鐘且僅存記憶體。到時刪除任務與紀錄。單一 worker 使用 WebSocket 推送，免費部署無法保證持續運作。

### G. 討論

完整方法對合成資料的召回率較高，也產生額外誤警。固定門檻未檢查落後或失聯，兩類共占 20 條異常，因此差距無法全數歸因於斜率。相同訊號集合的消融測試可進一步釐清各規則的效果。

但這還不是安全保證。10 組案例是團隊自己設計的核心情境，覆蓋的是已知紅旗，不是所有真實世界的長尾風險；沒有外部 baseline，也沒有專家盲測。因此本專題的結論應理解為「架構與原型可行」，而不是「系統已被證明安全」。

### H. 限制

1. 樣本為開發者自訂；4 組危險行程不足以推論實際錯誤放行率。

2. 缺少對照組： 未與 GPT-4o zero-shot、RAG-only、人工流程比較，無法主張相對增益。

3. 缺少專家與使用者： 沒有專家標註、kappa、SUS 或任務型使用者測試。

4. 步程未校正： 沒有大量 GPX 實測，MAE 無法計算；目前步程只能視為可解釋的初估。

5. 路線數量： 7 條路線少於原規劃的 30 條，地形與制度多樣性有限。

6. 可能缺測、斷線或冷啟動。恢復後只檢查最新資料，不會回填缺漏時段。

7. 靜態版限制： GitHub Pages 以 Pyodide 執行，首次載入較慢，即時資料以部署時快取為準。

8. 醫療與責任： 系統不是醫療器材，也不取代領隊、醫師與救援單位。

## 陸、結論

### A. Contributions

本專題完成從對話規劃到自主監控的本機原型，主要貢獻如下。

•  架構貢獻： 以「LLM 理解、引擎計算、知識層舉證、安全層否決」分層，示範如何把安全責任寫進 AI Agent 架構。

•  實作：七條路線、十二張知識卡、即時觀測與使用者授權的連續監控，支援可解釋的餘裕重算。

•  驗證：以 10 組行程、21 輪對話腳本及 120 條合成時間序列檢查功能、偵測率與誤警。

•  交接：提供安裝、執行、部署設定、重現指令及限制說明。

### B. Limitations

所有異常序列由生成器注入，尚未執行提案的 120 組行程、外部模型基準、專家標註、實測步程 MAE 或使用者研究。無法據此宣稱可降低山難發生率。

### C. Future Work

1. 擴大評估： 完成 30 條路線 × 3 種人物誌＋30 個壓力案例的 120 案例實驗，加入 GPT-4o、RAG-only 與人工流程對照。

2. 專家與使用者研究： 邀請登山專家標註紅旗與可接受方案，計算 Cohen's kappa；進行 12–20 位新手的使用者測試與 SUS。

3. 步程校正： 收集 GPX 實測軌跡，建立個人化步程模型，報告 MAE 與誤差分佈。

4. 場域驗證： 與登山社團合作進行小規模前瞻測試，觀察系統建議與實際決策的差異。

5. 資料自動化： 擴大 CWA、入園、山屋、封閉與水源 connector，建立資料新鮮度監控。

6. 離線與救援： 發展 PWA 離線包、衛星通訊整合與緊急聯絡流程。

7. 領域轉移： 將同一套「證據＋紅旗＋人類接手」架構延伸到其他戶外活動、防災與健康決策。

## 柒、參考文獻

[1] 內政部（2025-02-13）。〈國內近年山域事故類型以「迷路」最多 內政部：持續精進登山服務措施 呼籲民眾落實「負責任登山」〉。取自 https://www.moi.gov.tw/News_Content.aspx?n=4&s=325662（2026-10-31 擷取）

[2] 環境資訊中心（2026-02-12）。〈國家公園高山事故比率攀升 創傷、墜谷、高山症排首三位〉。取自 https://e-info.org.tw/node/243031（2026-10-31 擷取）

[3] 自由時報（2024-09-01）。〈今年已51人山難亡 破22年紀錄〉。取自 https://news.ltn.com.tw/news/society/paper/1664772（2026-10-31 擷取）

[4] 玉山國家公園管理處（n.d.）。〈高山生理、高山症預防及處理〉。取自 https://www.ysnp.gov.tw/StaticPage/MountainSickness（2026-10-31 擷取）

[5] 玉山國家公園管理處（n.d.）。〈步道分級〉。取自 https://www.ysnp.gov.tw/StaticPage/TrailsG（2026-10-31 擷取）

[6] 內政部國家公園署。〈臺灣登山申請一站式服務網〉。取自 https://hike.taiwan.gov.tw/（2026-10-31 擷取）

[7] 交通部中央氣象署。鄉鎮一週預報（例 F-D0047-023）及測站觀測 O-A0003-001、O-A0001-001。https://opendata.cwa.gov.tw/

[8] 政府資料開放平台。〈山域意外事故救援案件〉。取自 https://data.gov.tw/dataset/170544（2026-10-31 擷取）

[9] 上河文化（2020）。〈百嶽步程及高差示意圖〉。取自 https://www.sunriver.com.tw/step2020.htm（2026-10-31 擷取）

[10] Xie, J., Zhang, K., Chen, J., Zhu, T., Lou, R., Tian, Y., Xiao, Y., & Su, Y. (2024). TravelPlanner: A Benchmark for Real-World Planning with Language Agents. In Proceedings of the 41st International Conference on Machine Learning (ICML 2024). https://arxiv.org/abs/2402.01622

[11] Singh, A., Ehtesham, A., Kumar, S., Khoei, T. T., & Vasilakos, A. V. (2025). Agentic Retrieval-Augmented Generation: A Survey on Agentic RAG. arXiv:2501.09136. https://arxiv.org/abs/2501.09136

[12] Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. In Advances in Neural Information Processing Systems 33 (NeurIPS 2020). https://arxiv.org/abs/2005.11401

[13] Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing Reasoning and Acting in Language Models. In International Conference on Learning Representations (ICLR 2023). https://arxiv.org/abs/2210.03629

[14] Gao, Y., Xiong, Y., Gao, X., Jia, K., Pan, J., Bi, Y., Dai, Y., Sun, J., & Wang, H. (2023). Retrieval-Augmented Generation for Large Language Models: A Survey. arXiv:2312.10997. https://arxiv.org/abs/2312.10997

[15] Edge, D., Trinh, H., Cheng, N., Bradley, J., Chao, A., Mody, A., Truitt, S., Metropolitansky, D., Osazuwa Ness, R., & Larson, J. (2024). From Local to Global: A Graph RAG Approach to Query-Focused Summarization. arXiv:2404.16130. https://arxiv.org/abs/2404.16130

[16] Asai, A., Wu, Z., Wang, Y., Sil, A., & Hajishirzi, H. (2024). Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection. In International Conference on Learning Representations (ICLR 2024). https://arxiv.org/abs/2310.11511

[17] Vecchiato, M., Borasio, N., Scettri, E., Franzoi, V., Duregon, F., Savino, S., Ermolao, A., & Neunhaeuserer, D. (2025). Are Suggested Hiking Times Accurate? A Validation of Hiking Time Estimations for Preventive Measures in Mountains. Medicina, 61(1), 115. https://doi.org/10.3390/medicina61010115

[18] Pitman, A., Zanker, M., Gamper, J., & Andritsos, P. (2012). Individualized Hiking Time Estimation. In 2012 23rd International Workshop on Database and Expert Systems Applications (DEXA), 101–105. https://doi.org/10.1109/DEXA.2012.51

[19] Yang, M., Wu, Y., Yang, X., Liu, T., Zhang, Y., Zhuo, Y., Luo, Y., & Zhang, N. (2023). Establishing a prediction model of severe acute mountain sickness using machine learning of support vector machine recursive feature elimination. Scientific Reports, 13, 4633. https://doi.org/10.1038/s41598-023-31797-0

[20] Luks, A. M., Auerbach, P. S., Freer, L., Grissom, C. K., Keyes, L. E., McIntosh, S. E., Rodway, G. W., Schoene, R. B., Zafren, K., & Hackett, P. H. (2019). Wilderness Medical Society Clinical Practice Guidelines for the Prevention and Treatment of Acute Altitude Illness: 2019 Update. Wilderness & Environmental Medicine, 30(4S), S3–S18. https://doi.org/10.1016/j.wem.2019.04.006

[21] Ivanova, I. A., & Wald, M. (2023). Recommender Systems for Outdoor Adventure Tourism Sports: Hiking, Running and Climbing. Human-Centric Intelligent Systems, 3, 344–365. https://doi.org/10.1007/s44230-023-00033-3

[22] Ni, H., Liu, F., Ma, X., et al. (2025). TP-RAG: Benchmarking Retrieval-Augmented Large Language Model Agents for Spatiotemporal-Aware Travel Planning. In Proceedings of EMNLP 2025. https://doi.org/10.18653/v1/2025.emnlp-main.626

[23] Tobler, W. (1993). Three Presentations on Geographical Analysis and Modeling. NCGIA Technical Report 93-1, University of California, Santa Barbara.

[24] Luks, A. M., et al. (2024). Wilderness Medical Society Clinical Practice Guidelines for the Prevention, Diagnosis, and Treatment of Acute Altitude Illness: 2024 Update. Wilderness & Environmental Medicine, 35, 2S–19S. https://doi.org/10.1016/j.wem.2023.05.013

[25] Wood, A., Mackaness, W., Simpson, T. I., & Armstrong, J. D. (2023). Improved prediction of hiking speeds using a data driven approach. PLOS ONE, 18, e0295848. https://doi.org/10.1371/journal.pone.0295848
