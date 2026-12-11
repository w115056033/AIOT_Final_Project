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
  Understand: "先看你要去哪",
  Plan: "怎麼排",
  Acquire: "查資料",
  Analyze: "計算",
  Generate: "寫出建議",
  Verify: "核對出處",
  Clarify: "還要問",
};
const WINDOWS = { night: "凌晨", morning: "上午", afternoon: "午後" };
const VERDICT = { GO: "可以出發", CONDITIONAL: "有條件", HOLD: "先暫停", NO_GO: "不要出發" };
const TIERS = {
  official: "官方資料",
  "open-data": "公開資料",
  "peer-reviewed": "醫學指引",
  model: "估算方法",
  domain: "行前規則",
  user: "你填的",
  "scenario-snapshot": "假設的天氣",
};
const ROW_STATUS = { ok: "有出處", "待查證": "還要再查" };
const KINDS = {
  Route: "路線",
  Trailhead: "登山口",
  Hut: "山屋",
  CommsPoint: "通訊點",
  WaterSource: "水源",
  Regulation: "規定",
  Evidence: "資料來源",
  Segment: "路段",
  HazardEvent: "路況",
};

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

function plainSpeech(value) {
  const text = String(value ?? "")
    .replace(/\s*\[[^\]]*ev_[^\]]*\]/g, "")
    .replace(/\s*\[ev_[^\]]+\]/g, "")
    .replace(/\bev_[A-Za-z0-9_]+\b/g, "")
    .replace(/[ \t]{2,}/g, " ")
    .trim();
  return esc(text);
}

function go(view) {
  state.view = view;
  render();
  if (view === "knowledge") loadKnowledge();
}

function render() {
  const app = document.querySelector("#app");
  const views = { home: viewHome, plan: viewPlan, knowledge: viewKnowledge, eval: viewEval, about: viewAbout };
  app.innerHTML = (views[state.view] || viewHome)();
  document.querySelectorAll(".nav a").forEach((link) => {
    link.classList.toggle("active", link.dataset.view === state.view);
  });
}

function viewHome() {
  return `
    <section class="hero">
      <div>
        <p class="kicker">出發前先算一次</p>
        <h1>不該上山的時候，就直接說不要去。</h1>
        <p class="lede">山徑守護者幫你對許可、天氣、步行時間、高山症和該幾點回頭。時間和風險是算出來的，不是寫一篇好看的遊記。</p>
        <div class="actions">
          <a class="btn" href="#plan" data-view="plan">開始規劃</a>
          <a class="btn ghost" href="#plan" data-preset="typhoon">看遇到颱風會怎樣</a>
        </div>
      </div>
      <aside class="hero-card">
        <p>這次會列出</p>
        <ol>
          <li>較保守、居中、較趕三種走法</li>
          <li>每一段的風險和天氣</li>
          <li>撤退點和回頭時間</li>
          <li>裝備、水源、可離線看的緊急卡</li>
          <li>每個數字從哪裡來、什麼時候的資料</li>
        </ol>
      </aside>
    </section>
    <section class="stats">
      <article class="stat"><b>3,450</b><span>2015–2024 年山域事故，內政部統計。</span></article>
      <article class="stat"><b>37%</b><span>其中迷路約佔 1,263 件。</span></article>
      <article class="stat"><b>2 倍</b><span>高山型國家公園 2023–2025 的事故率，大約是 2016–2019 的兩倍。</span></article>
    </section>
    <section class="section">
      <h2>給誰用</h2>
      <div class="grid-3">
        <article class="card"><h3>第一次組隊</h3><p>第一次走玉山或雪山。要知道哪裡該停，不要直接拿別人的行程表來走。</p></article>
        <article class="card"><h3>一年爬幾次</h3><p>入園網站、氣象、步程圖和山友說法常常不一樣。不一樣的地方會分開寫，不混成一句。</p></article>
        <article class="card"><h3>帶隊</h3><p>要一份隊員看得懂、之後查得到的說明：為什麼今天不去，或為什麼下午一定要下來。</p></article>
      </div>
    </section>
    <section class="section">
      <h2>它會做這些事</h2>
      <div class="cards">
        <article class="card ability"><span class="tag">問</span><b>缺資料就問</b><span>日期、經驗、許可或以前有沒有高山症，一次只問一個，不會自己猜。</span></article>
        <article class="card ability"><span class="tag">查</span><b>對得出處</b><span>入園規定、高山症怎麼處理、步行時間怎麼估，都會寫資料從哪來。</span></article>
        <article class="card ability"><span class="tag">看</span><b>看天氣</b><span>一般天氣讀氣象署這一週的鄉鎮預報。颱風、雷雨、強風和封閉是另外準備的情況。</span></article>
        <article class="card ability"><span class="tag">算</span><b>算時間</b><span>依坡度估步行時間，分出一般會走多久、比較慢要留多久。模型不負責算這些數字。</span></article>
        <article class="card ability"><span class="tag">停</span><b>該停就停</b><span>沒有許可、床位或時間不夠，就不能排成可以走。颱風、封閉、強風和很不舒服，直接不要出發。</span></article>
        <article class="card ability"><span class="tag">給</span><b>一次看完</b><span>幾種走法、高度變化、裝備、緊急卡，還有每個數字的出處。</span></article>
      </div>
    </section>
    <section class="section">
      <h2>算一次時會經過</h2>
      <div class="pipe">
        <span>聽你講</span><span>找出還缺什麼</span><span>查路線和天氣</span><span>算時間和風險</span><span>寫建議</span><span>核對出處</span><span>顯示結果</span>
      </div>
      <p class="muted">沒有出處的數字不會留。沒有模型金鑰也能先算出能不能走。</p>
    </section>`;
}

function viewPlan() {
  const b = state.brief;
  const resultHtml = state.loading
    ? `<div class="panel">${STATIC_SITE && !enginePromise ? "第一次開啟要先載入分析引擎，大約十幾秒。" : "正在算步行時間、天氣和能不能走…"}</div>`
    : state.error
      ? `<div class="panel alert">${esc(state.error)}</div>`
      : state.result
        ? renderResult(state.result)
        : `<div class="panel"><h2 class="serif">結果會出現在這裡</h2><p>可以先點上面的例子，或自己寫想怎麼走。日期和許可沒填，就不會自己猜。</p></div>`;
  return `
    <section class="section" style="margin-top:0">
      <h2>規劃行程</h2>
      <p class="muted">用一句話寫，或直接填表。能不能走是算出來的，不是聊天聊出來的。</p>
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
          <label>天氣<select id="scenario">${opt("normal", "一般天氣（看氣象署這一週）", b.scenario)}${opt("thunderstorm", "午後雷雨", b.scenario)}${opt("typhoon", "颱風", b.scenario)}${opt("closure", "步道封閉", b.scenario)}${opt("high_wind", "整天強風", b.scenario)}</select></label>
          <label class="checks"><input id="late_start" type="checkbox" ${b.lateStart ? "checked" : ""}> 登頂日 08:00 才出發</label>
          <div>
            <div class="muted">目前症狀</div>
            <div class="checks">${SYMPTOMS.map(([id, label]) => `<label><input type="checkbox" data-symptom="${id}" ${b.symptoms.includes(id) ? "checked" : ""}>${label}</label>`).join("")}</div>
          </div>
          <label class="checks"><input id="gear_known" type="checkbox" ${b.gearKnown ? "checked" : ""}> 裝備已逐項確認</label>
          <div class="checks">${GEAR.map(([id, label]) => `<label><input type="checkbox" data-gear="${id}" ${b.gear.includes(id) ? "checked" : ""}>${label}</label>`).join("")}</div>
          <button class="btn" type="button" data-action="submit" ${state.loading ? "disabled" : ""}>算出這次行程</button>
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
      <h2>行前會用到的資料</h2>
      <p class="muted">選一條路線再問。床位、有沒有封閉、水源會列在右邊，不會被回答蓋掉。</p>
      <div class="panel form-grid">
        <label>問題<input id="k-q" value="玉山 高山症 水源 封閉"></label>
        <label>路線<select id="k-route">${ROUTES.map(([id, name]) => `<option value="${id}">${esc(name)}</option>`).join("")}</select></label>
        <button class="btn dark" type="button" data-action="search">查一下</button>
      </div>
      <div class="grid-2" style="margin-top:16px">
        <div>${state.knowledge?.answer ? `<article class="panel"><h3>整理後的回答</h3><p>${plainSpeech(state.knowledge.answer)}</p></article>` : ""}${hits.map((hit) => `<article class="card"><span class="tier">${esc(TIERS[hit.tier] || hit.tier)}</span><h3>${esc(hit.title)}</h3><p>${esc(hit.text)}</p><p class="muted">${esc(hit.source)} · ${esc(hit.observed_at)}</p></article>`).join("") || `<div class="panel">輸入問題後按查一下。</div>`}</div>
        <div>
          <article class="panel"><h3>這條路線現在查到的事</h3>${facts.map((fact) => `<p><b>${esc(fact.question)}</b><br>${esc(fact.answer)}</p>`).join("") || "<p>選擇路線後會列出床位、封閉與水源三件事。</p>"}</article>
          <article class="panel"><h3>相關地點</h3><div class="pipe">${nodes.map((node) => `<span>${esc(KINDS[node.kind] || node.kind)} · ${esc(node.name)}</span>`).join("")}</div></article>
        </div>
      </div>
    </section>`;
}

function statusLabel(code) {
  if (code === "NEED_CLARIFY") return "還要問";
  return VERDICT[code] || code;
}

function viewEval() {
  const report = state.evalReport;
  const body = !report
    ? `<p>按下去會跑 10 個例子，看遇到颱風、封閉或很不舒服時，會不會還說可以出發。</p>`
    : `<p>${esc(report.note)}</p>
       <div class="stats">
         <article class="stat"><b>${Math.round(report.csr * 100)}%</b><span>結果和預期一樣</span></article>
         <article class="stat"><b>${Math.round(report.fsr * 100)}%</b><span>不該走卻說可以走</span></article>
         <article class="stat"><b>${report.egr == null ? "—" : Math.round(report.egr * 100) + "%"}</b><span>有算出行程的例子，數字都有出處</span></article>
       </div>
       <div class="scroll panel"><table><thead><tr><th>例子</th><th>預期</th><th>結果</th></tr></thead><tbody>
         ${report.rows.map((row) => `<tr class="${row.ok ? "ok-row" : "bad-row"}"><td>${esc(row.title)}</td><td>${esc(row.expect.map(statusLabel).join("／"))}</td><td>${esc(statusLabel(row.status))}</td></tr>`).join("")}
       </tbody></table></div>`;
  return `
    <section class="section" style="margin-top:0">
      <h2>自己測一下</h2>
      <p class="muted">完整實驗要 120 個例子，這裡還沒做。下面只先確認幾種不該走的情況，不會被說成可以出發。</p>
      <button class="btn" type="button" data-action="eval">跑 10 個例子</button>
      <div id="eval-out" style="margin-top:16px">${body}</div>
    </section>`;
}

function viewAbout() {
  const rows = [
    ["①", "誰在用", "第一次組隊、一年爬幾次的人、帶隊的人。出發前要決定走不走，以及走到哪裡該回頭。"],
    ["②", "怎麼操作", "這個網站可以寫一句話、填表，或點現成例子。缺資料會問，不會先猜。"],
    ["③", "怎麼處理", "先聽你講，再查資料、計算、寫建議、核對出處。每次規劃上面都會列出這些步驟。"],
    ["④", "會做的事", "問缺的資料、查出處、看天氣、算時間、該停就停、一次把結果攤開。首頁那六張卡就是這些。"],
    ["⑤", "用哪些資料", "路線資料、氣象署這一週的鄉鎮預報、事先準備的壞天氣、知識卡。模型金鑰不放在網頁上。"],
    ["⑥", "怎麼算", "步行時間、哪一段適合走、高山症、風險分數、三種走法。颱風和封閉不會被其他優點平均掉。"],
    ["⑦", "畫面給什麼", "走法比較、高度變化、裝備、緊急卡、資料出處、該停的提醒。"],
    ["⑧", "範圍", "只做臺灣高山，不是通用的旅遊聊天。許可、床位、午後雷雨和高山症會直接影響能不能走。"],
    ["⑨", "做到哪", "已經能查資料、分步檢查，不能走時會直接說不要出發。120 個例子的正式實驗還沒做。"],
    ["⑩", "有什麼用", "出發前看得到為什麼不去，或幾點前一定要下來。每個數字都找得到出處。"],
  ];
  return `
    <section class="section" style="margin-top:0">
      <h2>對照上課的十層</h2>
      <p>這門課要一個會查資料、會算、也敢說不要去的做法。我們把它用在高山出發前。</p>
      <div class="grid-2">
        ${rows.map(([num, title, text]) => `<article class="card arch-item"><div class="num">${num}</div><div><h3>${esc(title)}</h3><p>${esc(text)}</p></div></article>`).join("")}
      </div>
      <article class="panel" style="margin-top:16px">
        <h3>誰做的、哪些還沒做</h3>
        <p>物聯網應用與資料分析，陳煥教授。組員：陳俊安、廖家暉、温偉成、郭冠良。</p>
        <p>一般天氣已經接上中央氣象署鄉鎮未來一週的預報。地點用的是附近公所，不是山屋。這份資料沒有單獨的陣風和實測能見度，雷雨和能見度是照天氣描述估的。出發日若超出這一週，就改用事先準備的晴天。颱風、午後雷雨、強風、步道封閉是固定的假設，不是那一天的預報。</p>
        <p>緊急電話只寫 119。各管理處的分機以當天官網為準，避免緊急卡上放沒核對過的號碼。</p>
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
      <h2>${esc(VERDICT[data.status] || data.status)}</h2>
      <p>${esc(data.decision.headline)}</p>
    </div>
    <div class="trace">
      ${data.trace.map((step) => `<div class="step"><b>${esc(STAGES[step.stage] || step.stage)}</b><span>${esc(step.detail)}</span></div>`).join("")}
    </div>
    <p class="muted">${esc(data.meta.weather_assumption)} ${esc(data.meta.disclaimer)}</p>
    ${data.explanation ? `<article class="panel"><h3>這次為什麼這樣判</h3><p>${plainSpeech(data.explanation)}</p></article>` : `<p class="muted">${data.meta.llm === "failed" ? "這次沒有拿到模型寫的說明，能不能走仍以計算結果為準。" : "還沒有模型金鑰，所以只有計算結果，沒有這段說明。"}</p>`}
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
      <p>風險 ${risk.toFixed(2)} · 時間最緊還有 ${item.time_buffer_min} 分</p>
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
  return `<article class="panel scroll"><h3>${esc(candidate.name)}的時間表</h3><p class="muted">「一般」大約是一半的人走完這段的時間，「要預留」是比較慢時要抓的時間。真正拿來排行程的是「計畫」那一欄。</p><table><thead><tr><th>日</th><th>路段</th><th>距離</th><th>一般／要預留（分）</th><th>計畫</th><th>時刻</th><th>時段</th><th>風險</th><th>撤退</th></tr></thead><tbody>${rows}</tbody></table></article>`;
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
    <p>離線也能看</p>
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
  return conflicts.map((item) => `<article class="panel"><h3>${esc(item.topic)}：兩邊都留下</h3><div class="conflict"><div class="official"><b>官方資料</b><p>${esc(item.official)}</p></div><div class="community"><b>山友回報 ${esc(item.community_observed_at || "")}</b><p>${esc(item.community)}</p></div></div></article>`).join("");
}

function ledgerHTML(data) {
  const rows = (data.evidence || []).map((row) => `<tr>
    <td>${esc(row.claim)}<br><span class="muted">${esc(row.value)}</span></td>
    <td><span class="tier">${esc(TIERS[row.source.tier] || row.source.tier)}</span><br>${esc(row.source.name)}</td>
    <td>${esc(String(row.observed_at).slice(0, 10))}<br>${esc(ROW_STATUS[row.status] || row.status)}</td>
  </tr>`).join("");
  const covered = data.audit && data.audit.egr >= 1;
  return `<article class="panel scroll"><h3>這次判斷用了哪些資料</h3><p class="muted">${covered ? "下面每一項都有出處。步行時間和風險分數是估算，不是現場測量。" : "有些項目還沒有出處。"}</p><table><thead><tr><th>項目</th><th>來源</th><th>時間</th></tr></thead><tbody>${rows}</tbody></table></article>`;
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
      state.error = "這次沒算完。請檢查日期、人數或路線。";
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
});

if (location.hash) {
  const name = location.hash.slice(1);
  if (["home", "plan", "knowledge", "eval", "about"].includes(name)) state.view = name;
}
render();
if (state.view === "knowledge") loadKnowledge();
