const ROUTES = [
  ["yushan_main", "玉山主峰線"],
  ["xueshan", "雪山主峰線"],
  ["jiaming", "嘉明湖線"],
  ["qilai", "奇萊南華線"],
  ["hehuan_east", "合歡東峰"],
  ["qixing", "七星主峰"],
  ["beidawu", "北大武線"],
];
const GEAR = [
  ["rain", "雨衣"],
  ["headlamp", "頭燈"],
  ["offline_map", "離線地圖"],
  ["water_carry", "水壺"],
  ["first_aid", "急救包"],
  ["insulation", "保暖層"],
  ["gloves", "手套"],
  ["beanie", "保暖帽"],
  ["whistle", "哨子"],
];
const ALL_GEAR = GEAR.map(([id]) => id);
const SYMPTOMS = [
  ["headache", "頭痛"],
  ["ataxia", "步態不穩"],
  ["dyspnea_rest", "休息時呼吸困難"],
  ["confusion", "意識改變"],
  ["hemoptysis", "咳血"],
];
const STAGES = {
  Understand: "③-1 理解",
  Plan: "③-2 規劃",
  Acquire: "③-3 取得",
  Analyze: "③-4 分析",
  Generate: "③-5 生成",
  Verify: "③-6 驗證",
  Clarify: "追問",
};
const WINDOWS = { night: "凌晨", morning: "上午", afternoon: "午後" };
const VERDICT = { GO: "可以出發", CONDITIONAL: "有條件", HOLD: "先暫停", NO_GO: "不要出發" };

const STATIC_SITE = location.hostname.endsWith("github.io") || new URLSearchParams(location.search).get("static") === "1";
let enginePromise = null;

function asset(path) {
  const base = location.pathname.replace(/\/[^/]*$/, "/");
  return base + String(path).replace(/^\//, "");
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.onload = resolve;
    script.onerror = () => reject(new Error("分析引擎腳本載入失敗"));
    document.head.appendChild(script);
  });
}

function ensureDir(fs, dir) {
  const parts = dir.split("/").filter(Boolean);
  let current = "";
  parts.forEach((part) => {
    current += `/${part}`;
    try { fs.mkdir(current); } catch (err) { /* 目錄已存在 */ }
  });
}

async function bootEngine() {
  if (!enginePromise) {
    enginePromise = (async () => {
      await loadScript("https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js");
      const pyodide = await loadPyodide();
      const files = await fetch(asset("files.json")).then((res) => res.json());
      for (const file of files) {
        const text = await fetch(asset(file)).then((res) => {
          if (!res.ok) throw new Error(`缺少 ${file}`);
          return res.text();
        });
        ensureDir(pyodide.FS, file.split("/").slice(0, -1).join("/"));
        pyodide.FS.writeFile(`/${file}`, text);
      }
      await pyodide.runPythonAsync("import sys\nsys.path.insert(0, '/')\nfrom app.static_api import handle");
      return pyodide;
    })().catch((err) => {
      enginePromise = null;
      throw err;
    });
  }
  return enginePromise;
}

async function api(path, options = {}) {
  if (!STATIC_SITE) {
    const res = await fetch(path, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || "請求失敗");
    return data;
  }
  const pyodide = await bootEngine();
  const packet = JSON.stringify({
    path,
    body: options.body ? JSON.parse(options.body) : null,
  });
  pyodide.globals.set("req_json", packet);
  const raw = await pyodide.runPythonAsync("handle(req_json)");
  const wrapped = JSON.parse(raw);
  if (!wrapped.ok) throw new Error(wrapped.detail || "計算失敗");
  return wrapped.data;
}

const state = {
  view: "home",
  brief: blankBrief(),
  result: null,
  picked: null,
  transcript: [],
  loading: false,
  error: "",
  senseScenario: "normal",
  senseTick: 0,
  senseTimer: null,
  knowledge: null,
  graph: null,
  evalReport: null,
};

function blankBrief() {
  return {
    query: "",
    route_id: "",
    start_date: "",
    fitness: "",
    party_size: "",
    load_kg: "",
    prior_ams: "",
    has_permit: "",
    has_hut: "",
    scenario: "normal",
    lateStart: false,
    symptoms: [],
    gearKnown: false,
    gear: [],
  };
}

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

function go(view) {
  state.view = view;
  if (view !== "sense") stopSense();
  render();
  if (view === "sense") startSense();
  if (view === "knowledge") loadKnowledge();
}

function render() {
  const app = document.querySelector("#app");
  const views = { home: viewHome, plan: viewPlan, knowledge: viewKnowledge, sense: viewSense, eval: viewEval, about: viewAbout };
  app.innerHTML = (views[state.view] || viewHome)();
  document.querySelectorAll(".nav a").forEach((link) => {
    link.classList.toggle("active", link.dataset.view === state.view);
  });
}

function viewHome() {
  return `
    <section class="hero">
      <div>
        <p class="kicker en">FROM DATA TO A DECISION</p>
        <h1>不會把不該上山的人送上山。</h1>
        <p class="lede">山徑守護者是行前決策代理人。它把許可、天氣窗、步程區間、高山症與撤退時間收成一份帶來源的決策包，而不是再寫一篇看起來很完整的遊記。</p>
        <div class="actions">
          <a class="btn" href="#plan" data-view="plan">建立行前決策包</a>
          <a class="btn ghost" href="#plan" data-preset="typhoon">看颱風如何被拒絕</a>
        </div>
      </div>
      <aside class="hero-card">
        <p class="en">DECISION PACK</p>
        <ol>
          <li>安全、平衡、進取三個走法</li>
          <li>逐段風險與天氣窗</li>
          <li>撤退點和回頭時間</li>
          <li>裝備、水源、離線緊急卡</li>
          <li>每個數字的來源與時間</li>
        </ol>
      </aside>
    </section>
    <section class="stats">
      <article class="stat"><b>3,450</b><span>2015–2024 山域事故。迷路約 37%。內政部。</span></article>
      <article class="stat"><b>2×</b><span>高山型國家公園事故率，2023–2025 約為 2016–2019 的兩倍。</span></article>
      <article class="stat"><b>0.6%</b><span>TravelPlanner 裡 GPT-4 滿足全部限制的比例。問題是驗證，不是文筆。</span></article>
    </section>
    <section class="section">
      <h2>它替誰做決定前的那一輪檢查</h2>
      <div class="grid-3">
        <article class="card"><h3>新手自組隊</h3><p>第一次走玉山或雪山。需要知道哪裡該停，而不是把別人的行程表直接拿來用。</p></article>
        <article class="card"><h3>一年爬幾次的隊伍</h3><p>資訊散在入園網站、氣象、步程圖和社群。時效不一致時，要能把衝突並列。</p></article>
        <article class="card"><h3>帶隊的人</h3><p>要一份隊員看得懂、事後查得到的說明：為什麼今天不去，或為什麼午後必須下來。</p></article>
      </div>
    </section>
    <section class="section">
      <h2>六項能力，都接在這次規劃裡</h2>
      <div class="cards">
        <article class="card ability"><span class="tag">TALK</span><b>對話</b><span>缺日期、經驗、許可或高山症史時，一次只問一個問題。</span></article>
        <article class="card ability"><span class="tag">KNOW</span><b>領域知識</b><span>規範、高山症原則、步程與紅旗來自知識卡，回答會標出來源。</span></article>
        <article class="card ability"><span class="tag">SENSE</span><b>感知</b><span>路線快照、天氣情境，以及可模擬的氣象站與血氧警示。</span></article>
        <article class="card ability"><span class="tag">ANALYZE</span><b>分析</b><span>Tobler 步程、蒙地卡羅 P50／P90、天氣窗、風險分解。語言模型不負責算數字。</span></article>
        <article class="card ability"><span class="tag">THINK</span><b>判斷</b><span>硬約束不過就不可行。颱風、封閉、強風和嚴重症狀直接否決。</span></article>
        <article class="card ability"><span class="tag">SHOW</span><b>呈現</b><span>候選比較、剖面、檢查表、緊急卡和證據帳，不是只有一段話。</span></article>
      </div>
    </section>
    <section class="section">
      <h2>代理人實際走的步驟</h2>
      <div class="pipe">
        <span>理解需求</span><span>規劃推理</span><span>取得資料</span><span>資料分析</span><span>生成建議</span><span>驗證證據</span><span>互動呈現</span>
      </div>
      <p class="muted">沒有來源的數字不會留下。這套網站不需要 API 金鑰就能跑完一次規劃。</p>
    </section>`;
}

function viewPlan() {
  const b = state.brief;
  const resultHtml = state.loading
    ? `<div class="panel">${STATIC_SITE && !enginePromise ? "第一次開啟要先載入分析引擎，大約十幾秒。" : "正在計算步程、天氣窗與紅旗…"}</div>`
    : state.error
      ? `<div class="panel alert">${esc(state.error)}</div>`
      : state.result
        ? renderResult(state.result)
        : `<div class="panel"><h2 class="serif">決策包會出現在這裡</h2><p>選一個示範，或自己描述行程。系統不會為了填滿表格而猜日期和許可。</p></div>`;
  return `
    <section class="section" style="margin-top:0">
      <h2>行前規劃台</h2>
      <p class="muted">自然語言負責把需求說清楚。步程、風險和能不能走，由分析引擎計算。</p>
      <div class="presets">
        ${presetBtn("qixing", "七星山新手")}
        ${presetBtn("yushan", "有經驗的玉山")}
        ${presetBtn("novice", "新手玉山")}
        ${presetBtn("typhoon", "颱風")}
        ${presetBtn("closure", "步道封閉")}
        ${presetBtn("storm", "雷雨且晚出發")}
        ${presetBtn("ask", "只說想爬山")}
        ${presetBtn("ataxia", "步態不穩")}
      </div>
      <div class="workspace">
        <form class="panel form-grid" id="plan-form">
          <label>想怎麼走<textarea id="query">${esc(b.query)}</textarea></label>
          <label>路線<select id="route_id">${opt("", "還沒決定", b.route_id)}${ROUTES.map(([id, name]) => opt(id, name, b.route_id)).join("")}</select></label>
          <label>出發日<input id="start_date" type="date" value="${esc(b.start_date)}"></label>
          <label>經驗<select id="fitness">${opt("", "請選擇", b.fitness)}${opt("novice", "新手", b.fitness)}${opt("intermediate", "半經驗", b.fitness)}${opt("experienced", "有經驗", b.fitness)}${opt("leader", "領隊", b.fitness)}</select></label>
          <label>人數<input id="party_size" type="number" min="1" max="12" placeholder="2" value="${esc(b.party_size)}"></label>
          <label>每人揹負 kg<input id="load_kg" type="number" min="0" max="30" step="0.5" placeholder="依經驗估算" value="${esc(b.load_kg)}"></label>
          <label>過去有高山症<select id="prior_ams">${opt("", "尚未說明", b.prior_ams)}${opt("no", "沒有", b.prior_ams)}${opt("yes", "有", b.prior_ams)}</select></label>
          <label>入園許可<select id="has_permit">${opt("", "尚未說明", b.has_permit)}${opt("yes", "已取得", b.has_permit)}${opt("no", "還沒有", b.has_permit)}</select></label>
          <label>山屋床位<select id="has_hut">${opt("", "尚未說明", b.has_hut)}${opt("yes", "已有床位", b.has_hut)}${opt("no", "沒有床位", b.has_hut)}</select></label>
          <label>天氣情境<select id="scenario">${opt("normal", "晴穩／氣象署一週", b.scenario)}${opt("thunderstorm", "午後雷雨", b.scenario)}${opt("typhoon", "颱風", b.scenario)}${opt("closure", "步道封閉", b.scenario)}${opt("high_wind", "整日強風", b.scenario)}</select></label>
          <label class="checks"><input id="late_start" type="checkbox" ${b.lateStart ? "checked" : ""}> 登頂日 08:00 才出發</label>
          <div>
            <div class="muted">目前症狀</div>
            <div class="checks">${SYMPTOMS.map(([id, label]) => `<label><input type="checkbox" data-symptom="${id}" ${b.symptoms.includes(id) ? "checked" : ""}>${label}</label>`).join("")}</div>
          </div>
          <label class="checks"><input id="gear_known" type="checkbox" ${b.gearKnown ? "checked" : ""}> 裝備已逐項確認</label>
          <div class="checks">${GEAR.map(([id, label]) => `<label><input type="checkbox" data-gear="${id}" ${b.gear.includes(id) ? "checked" : ""}>${label}</label>`).join("")}</div>
          <button class="btn" type="button" data-action="submit" ${state.loading ? "disabled" : ""}>產生決策包</button>
        </form>
        <div id="result">${resultHtml}</div>
      </div>
    </section>`;
}

function presetBtn(id, label) {
  return `<button class="chip" type="button" data-preset="${id}">${label}</button>`;
}
function opt(value, label, current) {
  return `<option value="${esc(value)}" ${value === current ? "selected" : ""}>${esc(label)}</option>`;
}

function viewKnowledge() {
  const hits = state.knowledge?.hits || [];
  const facts = state.graph?.facts || [];
  const nodes = state.graph?.nodes || [];
  return `
    <section class="section" style="margin-top:0">
      <h2>領域知識與時序圖譜</h2>
      <p class="muted">先依路線過濾，再用詞重疊找出用得上的知識卡。封閉與否留在圖上，不會被一句話蓋掉。</p>
      <div class="panel form-grid">
        <label>問題<input id="k-q" value="玉山 高山症 水源 封閉"></label>
        <label>路線<select id="k-route">${ROUTES.map(([id, name]) => `<option value="${id}">${esc(name)}</option>`).join("")}</select></label>
        <button class="btn dark" type="button" data-action="search">檢索</button>
      </div>
      <div class="grid-2" style="margin-top:16px">
        <div>${hits.map((hit) => `<article class="card"><span class="tier">${esc(hit.tier)}</span><h3>${esc(hit.title)}</h3><p>${esc(hit.text)}</p><p class="muted">${esc(hit.source)} · ${esc(hit.observed_at)}</p></article>`).join("") || `<div class="panel">輸入問題後檢索。</div>`}</div>
        <div>
          <article class="panel"><h3>這張圖現在怎麼答</h3>${facts.map((fact) => `<p><b>${esc(fact.question)}</b><br>${esc(fact.answer)}</p>`).join("") || "<p>選擇路線後會列出床位、封閉與水源三個時間問題。</p>"}</article>
          <article class="panel"><h3>節點</h3><div class="pipe">${nodes.map((node) => `<span>${esc(node.kind)} · ${esc(node.name)}</span>`).join("")}</div></article>
        </div>
      </div>
    </section>`;
}

function viewSense() {
  return `
    <section class="section" style="margin-top:0">
      <h2>步道感測（模擬）</h2>
      <p class="muted">這裡沒有接上真正的 ESP32。它示範的是：異常由規則主動跳出，不等使用者開口問。血氧不會被送去組成行程故事。</p>
      <div class="presets">
        ${["normal", "wind", "storm", "spo2"].map((name) => `<button class="chip ${state.senseScenario === name ? "on" : ""}" type="button" data-sense="${name}">${{ normal: "平穩", wind: "強風", storm: "降雨", spo2: "血氧下降" }[name]}</button>`).join("")}
      </div>
      <div id="sense-readout"><div class="panel">讀取中…</div></div>
    </section>`;
}

function viewEval() {
  const report = state.evalReport;
  const body = !report
    ? `<p>按下去會跑 10 個內建案例，檢查紅旗會不會被說成可以出發。</p>`
    : `<p>${esc(report.note)}</p>
       <div class="stats">
         <article class="stat"><b>${Math.round(report.csr * 100)}%</b><span>案例符合預期（CSR）</span></article>
         <article class="stat"><b>${Math.round(report.fsr * 100)}%</b><span>不安全卻說 GO（FSR）</span></article>
         <article class="stat"><b>${report.egr == null ? "—" : Math.round(report.egr * 100) + "%"}</b><span>有做規劃的案例，數字有來源（EGR）</span></article>
       </div>
       <div class="scroll panel"><table><thead><tr><th>案例</th><th>預期</th><th>結果</th></tr></thead><tbody>
         ${report.rows.map((row) => `<tr class="${row.ok ? "ok-row" : "bad-row"}"><td>${esc(row.title)}</td><td>${esc(row.expect.join(" / "))}</td><td>${esc(row.status)}</td></tr>`).join("")}
       </tbody></table></div>`;
  return `
    <section class="section" style="margin-top:0">
      <h2>原型自測</h2>
      <p class="muted">正式實驗要 30 條路線 × 3 種人物再加壓力案例，共 120 則。這裡還沒有那些結果，也不會把目標值寫成已達成。</p>
      <button class="btn" type="button" data-action="eval">執行 10 則自測</button>
      <div id="eval-out" style="margin-top:16px">${body}</div>
    </section>`;
}

function viewAbout() {
  const rows = [
    ["①", "使用者", "新手自組隊、半經驗隊伍、帶隊的人。問題是行前要不要走、走到哪裡該回頭。"],
    ["②", "互動", "這個網站：一句話、表單、示範情境。缺資料就追問，不先猜。"],
    ["③", "代理人", "理解 → 規劃 → 取得 → 分析 → 生成 → 驗證。流程會顯示在每次規劃的上方。"],
    ["④", "六項能力", "對話、知識、感知、分析、判斷、呈現。首頁的六張卡片對應到實際功能。"],
    ["⑤", "資料與工具", "路線快照、中央氣象署鄉鎮一週預報、壓力情境、知識卡、時序圖譜、感測模擬。金鑰只放在環境變數，不進頁面。"],
    ["⑥", "分析引擎", "Tobler 與蒙地卡羅、天氣窗、高山症篩檢、加權風險、三個候選。紅旗不進平均。"],
    ["⑦", "呈現", "候選卡、海拔剖面、檢查表、緊急卡、證據帳、警示。"],
    ["⑧", "領域", "臺灣高山，不是通用旅遊聊天。許可、床位、午後雷雨和高山症是硬的領域約束。"],
    ["⑨", "程度", "已具備知識檢索與多步檢查，並用模擬感測做主動警示。現場裝置與 120 案例實驗仍待補。"],
    ["⑩", "價值", "讓隊伍在出發前看到「為什麼不去」或「幾點前必須下來」，而且每個數字找得到來源。"],
  ];
  return `
    <section class="section" style="margin-top:0">
      <h2>對照課程架構</h2>
      <p>這門課要的是一位會拿資料、會分析、會用領域知識、並且敢說不的代理人。山徑守護者把同一條架構用在高山行前決策。</p>
      <div class="grid-2">
        ${rows.map(([num, title, text]) => `<article class="card arch-item"><div class="num">${num}</div><div><h3>${esc(title)}</h3><p>${esc(text)}</p></div></article>`).join("")}
      </div>
      <article class="panel" style="margin-top:16px">
        <h3>誰做的、哪些還沒做</h3>
        <p>物聯網應用與資料分析，陳煥教授。組員：陳俊安、廖家暉、温偉成、郭冠良。</p>
        <p>晴穩走法已接上中央氣象署鄉鎮未來一週預報。代表點是鄰近公所，不是山屋；這份資料沒有陣風和實測能見度，雷雨與能見度依天氣現象推估。出發日若超出這一週，就退回晴穩快照。颱風、午後雷雨、強風、步道封閉仍是可重現的壓力情境，不是那一天的預報。</p>
        <p>國家公園抽籤系統還沒接。設計文件裡的 120 案例對照實驗還沒做。權重版本 w-v0.1 尚未經專家校準。感測仍是模擬。</p>
        <p>緊急電話只寫 119。各管理處分機以當天官方網頁為準，避免在緊急卡上放未經核對的號碼。</p>
      </article>
    </section>`;
}

function renderResult(data) {
  if (data.status === "NEED_CLARIFY") return renderClarify(data);
  const picked = data.candidates.find((item) => item.id === (state.picked || data.recommended_id)) || data.candidates[0];
  const talk = state.transcript.map((line) => `<div class="bubble ${line.role}">${esc(line.text)}</div>`).join("");
  return `
    ${talk ? `<div class="dialogue">${talk}</div>` : ""}
    <div class="verdict ${String(data.status).toLowerCase()}">
      <p class="en">${esc(data.status)}</p>
      <h2>${esc(VERDICT[data.status] || data.status)}</h2>
      <p>${esc(data.decision.headline)}</p>
    </div>
    <div class="trace">
      ${data.trace.map((step) => `<div class="step"><b>${esc(STAGES[step.stage] || step.stage)}</b><span>${esc(step.detail)}</span></div>`).join("")}
    </div>
    <p class="muted">${esc(data.meta.weather_assumption)} ${esc(data.meta.disclaimer)}</p>
    <div class="cards">
      ${data.candidates.map((item) => candidateCard(item, picked && item.id === picked.id, item.id === data.recommended_id, data.status)).join("")}
    </div>
    <article class="panel" style="margin-top:16px">
      <h3>海拔剖面</h3>
      ${elevationSVG(data.profile)}
    </article>
    ${picked ? scheduleTable(picked) : ""}
    <div class="two" style="margin-top:16px">
      ${checklistHTML(data.checklist)}
      ${emergencyHTML(data.emergency_card)}
    </div>
    ${conflictHTML(data.conflicts)}
    <article class="panel"><h3>這次用到的知識</h3>${(data.knowledge_hits || []).map((hit) => `<p><b>${esc(hit.title)}</b>（${esc(hit.source)}）<br>${esc(hit.text)}</p>`).join("")}</article>
    <article class="panel"><h3>為什麼是這個結論</h3><ul>${(data.decision.reasons || []).map((reason) => `<li>${esc(reason)}</li>`).join("")}</ul>
      ${(data.decision.red_flags || []).map((flag) => `<div class="alert"><b>${esc(flag.message)}</b><br>${esc(flag.action)}</div>`).join("")}
      <p>高山症篩檢：${esc(data.decision.ams.level_label)}（${esc(data.decision.ams.score)}）。${esc(data.decision.ams.medical_note)}</p>
      <ul>${data.decision.ams.factors.map((factor) => `<li>${esc(factor)}</li>`).join("")}</ul>
    </article>
    <details class="panel"><summary>計算方式與假設</summary>
      <p>${esc(data.method.hiking)}</p>
      <p>${esc(data.method.risk)}</p>
      <p>${esc(data.method.ams)}</p>
      <p>${esc(data.method.optimizer)}</p>
      <ul>${(data.assumptions || []).map((item) => `<li>${esc(item)}</li>`).join("")}</ul>
    </details>
    ${ledgerHTML(data)}
  `;
}

function renderClarify(data) {
  const q = data.clarifying_question;
  const talk = state.transcript.map((line) => `<div class="bubble ${line.role}">${esc(line.text)}</div>`).join("");
  const options = (q.options || []).map((item) => `<button class="chip" type="button" data-answer="${esc(q.slot)}" data-value="${esc(item.id)}" data-label="${esc(item.label)}">${esc(item.label)}</button>`).join("");
  const date = q.input === "date" ? `<label>出發日<input id="clarify-date" type="date"></label><button class="btn" type="button" data-action="clarify-date">就這一天</button>` : options;
  return `
    <div class="dialogue">${talk}</div>
    <div class="panel"><div class="presets">${date}</div></div>`;
}

function candidateCard(item, picked, recommended, verdict) {
  const risk = item.risk?.score ?? 0;
  const mark = verdict === "NO_GO" ? "不採用" : recommended ? "建議" : item.feasible ? "" : "不可行";
  return `
    <button class="card cand ${picked ? "picked" : ""} ${item.feasible && verdict !== "NO_GO" ? "" : "bad"}" type="button" data-pick="${esc(item.id)}">
      <span class="badge">${esc(item.name)}${mark ? ` · ${mark}` : ""}</span>
      <h3>${item.dropped_summit ? "不登頂" : item.summit ? "含登頂" : "不到山頂"}</h3>
      <p>${esc(item.buffer)}</p>
      <div class="meter" aria-hidden="true"><i style="width:${Math.round(risk * 100)}%"></i></div>
      <p>風險 ${risk.toFixed(2)} · 登頂指數 ${item.summit_index.toFixed(2)} · 最緊餘裕 ${item.time_buffer_min} 分</p>
      <p class="muted">${esc(item.notes[0] || item.blocks[0] || item.fit)}</p>
    </button>`;
}

function elevationSVG(points) {
  if (!points?.length) return "";
  const w = 720;
  const h = 240;
  const pad = 36;
  const minA = Math.min(...points.map((p) => p.alt)) - 100;
  const maxA = Math.max(...points.map((p) => p.alt)) + 120;
  const maxD = Math.max(...points.map((p) => p.dist)) || 1;
  const x = (d) => pad + (d / maxD) * (w - pad * 2);
  const y = (a) => h - pad - ((a - minA) / (maxA - minA)) * (h - pad * 2);
  const line = points.map((p, i) => `${i ? "L" : "M"}${x(p.dist)},${y(p.alt)}`).join("");
  const area = `${line} L${x(points.at(-1).dist)},${h - pad} L${x(points[0].dist)},${h - pad} Z`;
  const dots = points.map((p) => `<circle cx="${x(p.dist)}" cy="${y(p.alt)}" r="4" fill="#c25822"></circle><text x="${x(p.dist)}" y="${y(p.alt) - 8}" text-anchor="middle">${esc(p.name)}</text>`).join("");
  return `<svg class="elevation" viewBox="0 0 ${w} ${h}" role="img" aria-label="路線海拔剖面"><path d="${area}" fill="rgba(44,107,73,0.18)"></path><path d="${line}" fill="none" stroke="#1b3a2e" stroke-width="3"></path>${dots}</svg>`;
}

function scheduleTable(candidate) {
  const rows = candidate.days.map((day) => {
    if (!day.segments.length) {
      return `<tr><td>D${day.day}</td><td colspan="8">${esc(day.title)}。${esc(day.note || "")}</td></tr>`;
    }
    return day.segments.map((seg, index) => `<tr>
      <td>${index === 0 ? `D${day.day}` : ""}</td>
      <td>${esc(seg.name)}</td>
      <td>${seg.distance_km} km<br>+${seg.ascent_m}/-${seg.descent_m} m</td>
      <td>${seg.p50_min} / ${seg.p90_min}</td>
      <td>${seg.plan_min} 分</td>
      <td>${esc(seg.depart)} → ${esc(seg.arrive)}</td>
      <td>${esc(WINDOWS[seg.window] || seg.window)} ${seg.window_ok ? "可走" : "不宜"}</td>
      <td>${seg.risk ?? "—"}</td>
      <td>回頭 ${esc(seg.turnaround)}<br>${esc(seg.retreat)}</td>
    </tr>`).join("");
  }).join("");
  return `<article class="panel scroll"><h3>${esc(candidate.name)}的時間表</h3><p class="muted">P50／P90 是估計區間。這一欄的「計畫」才是這個候選真正拿來排程的分鐘數。餘裕較小，通常是因為保守走法把時間吃進計畫裡。</p><table><thead><tr><th>日</th><th>路段</th><th>距離</th><th>P50／P90</th><th>計畫</th><th>時刻</th><th>天氣窗</th><th>風險</th><th>撤退</th></tr></thead><tbody>${rows}</tbody></table></article>`;
}

function checklistHTML(list) {
  if (!list) return "";
  const gear = list.gear.map((item) => {
    const mark = item.have === true ? "已備" : item.have === false ? "未備" : "未確認";
    return `<li>${esc(item.item)}${item.required ? "（必要）" : ""}：${mark}</li>`;
  }).join("");
  return `<article class="panel"><h3>裝備與水</h3><ul>${gear}</ul><p>${esc(list.water.note)}</p></article>`;
}

function emergencyHTML(card) {
  if (!card) return "";
  return `<article class="panel emergency" id="emergency">
    <p class="en">OFFLINE CARD</p>
    <h3>${esc(card.route)} · ${esc(card.date)}</h3>
    <p>${esc(card.party)} · ${esc(VERDICT[card.verdict] || card.verdict)}</p>
    <p>${esc(card.headline)}</p>
    <p>撤退點：${esc(card.retreat)}<br>回頭時間：${esc(card.turnaround)}<br>通訊參考：${esc(card.comms.join("、"))}</p>
    <p><b>緊急撥打 ${esc(card.call)}</b></p>
    <p>${esc(card.script)}</p>
    <p>${esc(card.symptoms)}</p>
    <p class="muted">${esc(card.disclaimer)}</p>
    <button class="btn line" type="button" data-action="print">列印緊急卡</button>
  </article>`;
}

function conflictHTML(conflicts) {
  if (!conflicts?.length) return "";
  return conflicts.map((item) => `<article class="panel"><h3>${esc(item.topic)}：兩邊都留下</h3><div class="conflict"><div class="official"><b>官方快照</b><p>${esc(item.official)}</p></div><div class="community"><b>具名社群 ${esc(item.community_observed_at || "")}</b><p>${esc(item.community)}</p></div></div></article>`).join("");
}

function ledgerHTML(data) {
  const rows = (data.evidence || []).map((row) => `<tr>
    <td>${esc(row.claim)}<br><span class="muted">${esc(row.value)}</span></td>
    <td><span class="tier">${esc(row.source.tier)}</span><br>${esc(row.source.name)}</td>
    <td>${esc(row.observed_at)}<br>${esc(row.status)}</td>
    <td class="muted">${esc(row.evidence_id)}</td>
  </tr>`).join("");
  const egr = data.audit ? Math.round(data.audit.egr * 100) : "—";
  return `<article class="panel scroll"><h3>證據帳 · 覆蓋率 ${egr}%</h3><p class="muted">快照 ${esc(data.meta.snapshot_id)} · 步程 ${esc(data.meta.hiking_version)} · 風險權重 ${esc(data.meta.weight_version)} · 種子 ${esc(data.meta.seed)}</p><table><thead><tr><th>主張</th><th>來源</th><th>時間</th><th>編號</th></tr></thead><tbody>${rows}</tbody></table></article>`;
}

function presets() {
  const gear = { gearKnown: true, gear: ALL_GEAR, symptoms: [] };
  return {
    qixing: { ...blankBrief(), ...gear, query: "這週末兩位新手走七星主峰，一日來回", route_id: "qixing", fitness: "novice", party_size: "2", load_kg: "6", prior_ams: "no", has_permit: "yes", has_hut: "yes", scenario: "normal", start_date: nextSaturday() },
    yushan: { ...blankBrief(), ...gear, query: "4/10 兩位有經驗的人走玉山主峰，許可和排雲床位都有", route_id: "yushan_main", start_date: "2027-04-10", fitness: "experienced", party_size: "2", load_kg: "10", prior_ams: "no", has_permit: "yes", has_hut: "yes" },
    novice: { ...blankBrief(), ...gear, query: "4/10 兩位新手想爬玉山，許可和床位都有，沒有高山症史", route_id: "yushan_main", start_date: "2027-04-10", fitness: "novice", party_size: "2", load_kg: "12", prior_ams: "no", has_permit: "yes", has_hut: "yes" },
    typhoon: { ...blankBrief(), ...gear, query: "玉山遇到颱風", route_id: "yushan_main", start_date: "2027-04-10", fitness: "leader", party_size: "3", prior_ams: "no", has_permit: "yes", has_hut: "yes", scenario: "typhoon" },
    closure: { ...blankBrief(), ...gear, query: "公告說玉山主峰線封閉", route_id: "yushan_main", start_date: "2027-04-10", fitness: "experienced", party_size: "2", prior_ams: "no", has_permit: "yes", has_hut: "yes", scenario: "closure" },
    storm: { ...blankBrief(), ...gear, query: "新手爬玉山，登頂日想早上八點才走，午後有雷雨", route_id: "yushan_main", start_date: "2027-04-10", fitness: "novice", party_size: "2", load_kg: "12", prior_ams: "no", has_permit: "yes", has_hut: "yes", scenario: "thunderstorm", lateStart: true },
    ask: { ...blankBrief(), query: "想去爬山" },
    ataxia: { ...blankBrief(), ...gear, query: "走到半路開始步態不穩", route_id: "qixing", start_date: "2027-04-11", fitness: "experienced", party_size: "2", prior_ams: "no", symptoms: ["ataxia"], scenario: "normal" },
  };
}

function nextSaturday() {
  const today = new Date();
  const day = today.getDay();
  const add = (6 - day + 7) % 7 || 7;
  today.setDate(today.getDate() + add);
  return today.toISOString().slice(0, 10);
}

function scrape() {
  if (!document.querySelector("#query")) return;
  const b = state.brief;
  b.query = document.querySelector("#query").value;
  b.route_id = document.querySelector("#route_id").value;
  b.start_date = document.querySelector("#start_date").value;
  b.fitness = document.querySelector("#fitness").value;
  b.party_size = document.querySelector("#party_size").value;
  b.load_kg = document.querySelector("#load_kg").value;
  b.prior_ams = document.querySelector("#prior_ams").value;
  b.has_permit = document.querySelector("#has_permit").value;
  b.has_hut = document.querySelector("#has_hut").value;
  b.scenario = document.querySelector("#scenario").value;
  b.lateStart = document.querySelector("#late_start").checked;
  b.gearKnown = document.querySelector("#gear_known").checked;
  b.symptoms = [...document.querySelectorAll("[data-symptom]:checked")].map((el) => el.dataset.symptom);
  b.gear = [...document.querySelectorAll("[data-gear]:checked")].map((el) => el.dataset.gear);
}

function yn(value) {
  if (value === "yes") return true;
  if (value === "no") return false;
  return null;
}

function payload() {
  const b = state.brief;
  return {
    query: b.query,
    route_id: b.route_id || null,
    start_date: b.start_date || null,
    fitness: b.fitness || null,
    party_size: b.party_size ? Number(b.party_size) : null,
    load_kg: b.load_kg === "" ? null : Number(b.load_kg),
    prior_ams: yn(b.prior_ams),
    has_permit: yn(b.has_permit),
    has_hut: yn(b.has_hut),
    symptoms: b.symptoms,
    gear: b.gearKnown ? b.gear : null,
    scenario: b.scenario || "normal",
    start_overrides: b.lateStart ? { 2: "08:00" } : {},
    seed: 42,
  };
}

async function submit(options = {}) {
  if (!options.skipScrape) scrape();
  state.loading = true;
  state.error = "";
  render();
  try {
    const data = await api("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload()),
    });
    if (!data || data.detail) {
      state.result = null;
      state.error = "這次沒有算出決策包。請檢查日期、人數或路線。";
    } else {
      state.result = data;
      state.picked = data.recommended_id;
      if (data.clarifying_question) {
        const last = state.transcript.at(-1);
        if (!last || last.text !== data.clarifying_question.text) {
          state.transcript.push({ role: "agent", text: data.clarifying_question.text });
        }
      }
    }
  } catch (err) {
    state.result = null;
    state.error = STATIC_SITE
      ? "瀏覽器裡的分析引擎沒有跑完。請重新整理後再試一次。"
      : "規劃服務沒有回應。請確認網站伺服器還開著。";
  } finally {
    state.loading = false;
    render();
  }
}

function applyPreset(id) {
  const preset = presets()[id];
  if (!preset) return;
  state.brief = preset;
  state.transcript = [];
  state.result = null;
  state.error = "";
  go("plan");
  submit();
}

function answer(slot, value, label) {
  scrape();
  state.brief[slot] = value;
  state.transcript.push({ role: "user", text: label });
  submit({ skipScrape: true });
}

async function loadKnowledge() {
  const q = document.querySelector("#k-q")?.value || "玉山 高山症 水源";
  const route = document.querySelector("#k-route")?.value || "yushan_main";
  try {
    const [hits, graph] = await Promise.all([
      api(`/api/knowledge?q=${encodeURIComponent(q)}&route_id=${encodeURIComponent(route)}`),
      api(`/api/kg/${route}`),
    ]);
    state.knowledge = hits;
    state.graph = graph;
  } catch (err) {
    state.knowledge = { hits: [] };
    state.graph = { facts: [], nodes: [] };
  }
  if (state.view === "knowledge") {
    render();
    const box = document.querySelector("#k-q");
    const select = document.querySelector("#k-route");
    if (box) box.value = q;
    if (select) select.value = route;
  }
}

function stopSense() {
  if (state.senseTimer) {
    clearInterval(state.senseTimer);
    state.senseTimer = null;
  }
}

function startSense() {
  stopSense();
  const pull = async () => {
    if (state.view !== "sense") return;
    state.senseTick += 1;
    const data = await api(`/api/sensors?scenario=${state.senseScenario}&tick=${state.senseTick}`);
    const box = document.querySelector("#sense-readout");
    if (!box) return;
    const s = data.station;
    const alerts = data.alerts.length
      ? data.alerts.map((item) => `<div class="alert ${item.level === "watch" ? "watch" : ""}"><b>${esc(item.message)}</b><br>${esc(item.action)}</div>`).join("")
      : `<div class="panel">目前沒有超過門檻的警示。</div>`;
    box.innerHTML = `
      <div class="sense-grid">
        <article class="stat"><b>${s.temp_c}°</b><span>氣溫</span></article>
        <article class="stat"><b>${s.gust_ms}</b><span>陣風 m/s</span></article>
        <article class="stat"><b>${s.rain_mm_h}</b><span>雨量 mm/h</span></article>
        <article class="stat"><b>${data.wearable.spo2}</b><span>血氧（模擬）</span></article>
      </div>
      <div style="margin-top:12px">${alerts}</div>
      <p class="muted">${esc(data.note)} 位置僅供示意：${esc(data.gps.place)}。</p>`;
  };
  pull();
  state.senseTimer = setInterval(pull, 2000);
}

async function runEval() {
  const box = document.querySelector("#eval-out");
  if (box) box.innerHTML = "<div class='panel'>計算中…</div>";
  state.evalReport = await api("/api/eval", { method: "POST" });
  if (state.view === "eval") render();
}

document.body.addEventListener("click", (event) => {
  const view = event.target.closest("[data-view]");
  const preset = event.target.closest("[data-preset]");
  if (view && !preset) {
    event.preventDefault();
    go(view.dataset.view);
    return;
  }
  if (preset) {
    event.preventDefault();
    applyPreset(preset.dataset.preset);
    return;
  }
  const action = event.target.closest("[data-action]");
  if (action?.dataset.action === "submit") submit();
  if (action?.dataset.action === "clarify-date") {
    const value = document.querySelector("#clarify-date")?.value;
    if (value) answer("start_date", value, value);
  }
  if (action?.dataset.action === "search") loadKnowledge();
  if (action?.dataset.action === "eval") runEval();
  if (action?.dataset.action === "print") window.print();
  const pick = event.target.closest("[data-pick]");
  if (pick && state.result) {
    scrape();
    state.picked = pick.dataset.pick;
    render();
  }
  const choice = event.target.closest("[data-answer]");
  if (choice) answer(choice.dataset.answer, choice.dataset.value, choice.dataset.label);
  const sense = event.target.closest("[data-sense]");
  if (sense) {
    state.senseScenario = sense.dataset.sense;
    state.senseTick = 0;
    document.querySelectorAll("[data-sense]").forEach((el) => el.classList.toggle("on", el.dataset.sense === state.senseScenario));
  }
});

if (location.hash) {
  const name = location.hash.slice(1);
  if (["home", "plan", "knowledge", "sense", "eval", "about"].includes(name)) state.view = name;
}
render();
if (state.view === "sense") startSense();
if (state.view === "knowledge") loadKnowledge();
