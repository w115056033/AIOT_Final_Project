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
  Understand: "讀取需求",
  Plan: "排定檢核項",
  Acquire: "查詢資料",
  Analyze: "步程與風險計算",
  Generate: "產出方案",
  Verify: "核對來源",
  Clarify: "補充資訊",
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
  senseRoute: "yushan_main",
  senseScenario: "live",
  senseTick: 0,
  senseData: null,
  senseLoading: false,
  senseRefreshing: false,
  senseError: "",
  senseTimer: null,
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
  if (view !== "sense") stopSense();
  render();
  if (view === "knowledge") loadKnowledge();
  if (view === "sense") startSense();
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
        <p class="kicker">出發前先算一次</p>
        <h1>聰明幫您規劃登山行程與建議</h1>
        <p class="lede">輸入路線與隊伍狀況，一次整理入園許可、天氣預報、步程估算、高山症風險與折返時間，讓出發前得準備變的簡單。</p>
        <div class="actions">
          <a class="btn" href="#plan" data-view="plan">開始規劃</a>
          <a class="btn ghost" href="#plan" data-preset="typhoon">看遇到颱風會怎樣</a>
        </div>
      </div>
      <aside class="hero-card">
        <p>完整的計劃</p>
        <ol>
          <li>較保守、居中、較趕三種走法</li>
          <li>每一段的風險和天氣</li>
          <li>撤退點和回頭時間</li>
          <li>裝備、水源、可離線看的緊急卡</li>
          <li>資料來源與更新時間</li>
        </ol>
      </aside>
    </section>
    <section class="section">
      <h2>適合什麼人使用</h2>
      <div class="grid-3">
        <article class="card"><h3>領隊</h3><p>行前跟隊員溝通時，把延期或提早折返的理由和資料攤開來講清楚。</p></article>
        <article class="card"><h3>登山新手</h3><p>剛開始走玉山、雪山，抓不準撤退點，別直接照抄網路上的行程表。</p></article>
        <article class="card"><h3>查詢登山資訊</h3><p>入園、氣象、步程圖和山友回報。</p></article>
      </div>
    </section>
    <section class="section">
      <h2>這裡能幫上什麼</h2>
      <div class="cards">
        <article class="card ability"><span class="tag">問</span><b>先確認資料</b><span>日期、經驗、入園許可或高山症病史沒填時，逐題向你確認。</span></article>
        <article class="card ability"><span class="tag">查</span><b>資料來源明確</b><span>入園規範、高山症指引與步程估算，全部附上出處與日期。</span></article>
        <article class="card ability"><span class="tag">看</span><b>結合即時與情境天氣</b><span>一連動氣象署一週鄉鎮預報，也可手動切換颱風、雷雨、強風、封閉。</span></article>
        <article class="card ability"><span class="tag">算</span><b>保守估步程</b><span>按坡度、負重與海拔推算一般與保守步程，用保守時間排行程才不容易摸黑。</span></article>
        <article class="card ability"><span class="tag">停</span><b>不合格先取消</b><span>缺入園許可、沒床位或時間趕不上就先暫緩；遇颱風、封閉、強風或嚴重高山症徵兆建議直接取消。</span></article>
        <article class="card ability"><span class="tag">給</span><b>一份行前清單帶走</b><span>三種節奏方案、海拔剖面、裝備飲水與可列印的離線緊急卡都在同一頁。</span></article>
      </div>
    </section>
    <section class="section">
      <h2>規劃流程</h2>
      <div class="pipe">
        <span>讀取需求</span><span>補齊條件</span><span>查詢路線與天氣</span><span>估算步程與風險</span><span>排出方案</span><span>核對來源</span><span>產出結果</span>
      </div>
    </section>`;
}

function viewPlan() {
  const b = state.brief;
  const resultHtml = state.loading
    ? `<div class="panel">${STATIC_SITE && !enginePromise ? "第一次開啟需先載入計算工具，大約等十幾秒。" : "正在計算步程、天氣與風險⋯⋯"}</div>`
    : state.error
      ? `<div class="panel alert">${esc(state.error)}</div>`
      : state.result
        ? renderResult(state.result)
        : `<div class="panel"><h2 class="serif"></h2><p></p></div>`;
  return `
    <section class="section" style="margin-top:0">
      <h2>規劃行程</h2>
      <p class="muted">可以先點下面的例子參考，或直接輸入想去哪裡，下方也可以永表單填入條件。</p>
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
          <label>天氣<select id="scenario">${opt("normal", "一般天氣（氣象署一週預報）", b.scenario)}${opt("thunderstorm", "午後雷雨", b.scenario)}${opt("typhoon", "颱風", b.scenario)}${opt("closure", "步道封閉", b.scenario)}${opt("high_wind", "整日強風", b.scenario)}</select></label>
          <label class="check-single"><input id="late_start" type="checkbox" ${b.lateStart ? "checked" : ""}> 登頂日 08:00 才出發</label>
          <div>
            <div class="muted">目前症狀</div>
            <div class="checks">${SYMPTOMS.map(([id, label]) => `<label><input type="checkbox" data-symptom="${id}" ${b.symptoms.includes(id) ? "checked" : ""}>${label}</label>`).join("")}</div>
          </div>
          <div class="muted">裝備</div>
          <label class="check-single" data-action="toggle-gear"><input id="gear_known" type="checkbox" ${b.gearKnown ? "checked" : ""}> 逐項確認</label>
          <div class="checks" id="gear-checks">${GEAR.map(([id, label]) => `<label class="${b.gearKnown ? "" : "gear-off"}"><input type="checkbox" data-gear="${id}" ${!b.gearKnown ? "disabled" : ""} ${b.gear.includes(id) ? "checked" : ""}>${label}</label>`).join("")}</div>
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
      <p class="muted">選一條路線輸入問題，右側會同步列出該路線的山屋、封閉狀態與水源紀錄。</p>
      <div class="panel form-grid">
        <label>問題<input id="k-q" value="玉山 高山症 水源 封閉"></label>
        <label>路線<select id="k-route">${ROUTES.map(([id, name]) => `<option value="${id}">${esc(name)}</option>`).join("")}</select></label>
        <button class="btn dark" type="button" data-action="search">查一下</button>
      </div>
      <div class="grid-2" style="margin-top:16px">
        <div>${state.knowledge?.answer ? `<article class="panel"><h3>整理後的回答</h3><p>${plainSpeech(state.knowledge.answer)}</p></article>` : ""}${hits.map((hit) => `<article class="card"><span class="tier">${esc(TIERS[hit.tier] || hit.tier)}</span><h3>${esc(hit.title)}</h3><p>${esc(hit.text)}</p><p class="muted">${esc(hit.source)} · ${esc(hit.observed_at)}</p>${hit.url ? `<a href="${esc(hit.url)}" target="_blank" rel="noopener noreferrer" class="source-link">開啟出處</a>` : ""}</article>`).join("") || `<div class="panel">輸入問題後按查一下。</div>`}</div>
        <div>
          <article class="panel"><h3>這條路線現在查到的事</h3>${facts.map((fact) => `<p><b>${esc(fact.question)}</b><br>${esc(fact.answer)}</p>`).join("") || "<p>選擇路線後會列出床位、封閉與水源三件事。</p>"}</article>
          <article class="panel"><h3>相關地點</h3><div class="pipe">${nodes.map((node) => `<span>${esc(KINDS[node.kind] || node.kind)} · ${esc(node.name)}</span>`).join("")}</div></article>
        </div>
      </div>
    </section>`;
}

function fmtObsTime(raw) {
  if (!raw) return "—";
  return String(raw).slice(0, 16).replace("T", " ");
}

function fmtVal(val, unit = "") {
  return val == null || val === "" ? "—" : `${val}${unit}`;
}

function weatherIcon(wx) {
  const text = String(wx || "");
  if (text.includes("雷")) return "⛈️";
  if (text.includes("雪")) return "🌨️";
  if (text.includes("雨")) return "🌧️";
  if (text.includes("霧")) return "🌫️";
  if (text.includes("陰")) return "☁️";
  if (text.includes("多雲")) return "⛅";
  if (text.includes("晴")) return "☀️";
  return "🌤️";
}

function senseReadoutHTML() {
  if (state.senseLoading && !state.senseData) {
    return `<div class="panel">正在讀取中央氣象署測站資料⋯⋯</div>`;
  }
  if (state.senseError) {
    return `<div class="panel alert">${esc(state.senseError)}</div>`;
  }
  const d = state.senseData;
  if (!d) {
    return `<div class="panel">正在讀取中央氣象署測站資料⋯⋯</div>`;
  }
  if (d.source_kind === "unavailable" || !d.station) {
    return `<div class="panel"><p>${esc(d.note)}</p></div>`;
  }
  const s = d.station;
  const m = d.station_meta || {};
  const kindLabel = {
    cwa_obs: "中央氣象署即時測站",
    cwa_forecast: "中央氣象署鄉鎮預報",
    simulation: "異常警示模擬",
  }[d.source_kind] || "觀測資料";
  const metaParts = [];
  if (m.altitude_m != null) metaParts.push(`海拔 ${m.altitude_m} 公尺`);
  const area = `${m.county || ""}${m.town || ""}`;
  if (area) metaParts.push(area);
  if (m.distance_km != null && d.source_kind === "cwa_obs") metaParts.push(`距路線約 ${m.distance_km} 公里`);
  if (m.obs_time) metaParts.push(`觀測時間 ${fmtObsTime(m.obs_time)}`);

  const windVal = s.gust_ms != null ? `${s.gust_ms} m/s` : fmtVal(s.wind_ms, " m/s");
  const windLabel = s.gust_ms != null && s.wind_ms != null
    ? `最大陣風（平均 ${s.wind_ms} m/s）`
    : s.gust_ms != null
      ? "最大陣風"
      : "平均風速";
  const secondCard = d.wearable
    ? `<article class="stat"><b>${d.wearable.spo2}%</b><span>血氧模擬（心率 ${d.wearable.hr} bpm）</span></article>`
    : `<article class="stat"><b>${esc(windVal)}</b><span>${esc(windLabel)}</span></article>`;
  const rainCard = s.rain_mm != null
    ? `<article class="stat"><b>${s.rain_mm} mm</b><span>今日累積雨量</span></article>`
    : s.precip_prob != null
      ? `<article class="stat"><b>${s.precip_prob}%</b><span>時段降雨機率</span></article>`
      : `<article class="stat"><b>—</b><span>今日累積雨量</span></article>`;

  const extras = [];
  if (s.visibility) extras.push(`能見度 ${s.visibility}`);
  if (d.wearable && s.gust_ms != null) extras.push(`陣風 ${s.gust_ms} m/s`);

  const alertsHtml = (d.alerts || []).length
    ? d.alerts.map((item) => `<div class="alert ${item.level === "watch" ? "watch" : ""}" style="margin-top:10px"><b>${esc(item.message)}</b><br>${esc(item.action)}</div>`).join("")
    : `<div class="panel" style="margin-top:12px">目前各項觀測數值未達警戒門檻。</div>`;

  const sourceLink = m.source_url
    ? ` · <a href="${esc(m.source_url)}" target="_blank" rel="noopener">中央氣象署開放資料平臺</a>`
    : "";

  return `
    <article class="panel" style="margin-bottom:12px">
      ${d.source_kind !== "cwa_obs" ? `<span class="badge">${esc(kindLabel)}</span>` : ""}${s.weather ? ` <span class="badge">${esc(s.weather)}</span> <span class="weather-icon" aria-hidden="true">${weatherIcon(s.weather)}</span>` : ""}
      <h3 style="margin:10px 0 4px">${esc(m.station_name || d.route_name)}${m.station_id && m.station_id !== "SIM" ? ` <span class="muted">(${esc(m.station_id)})</span>` : ""}</h3>
      <p class="muted" style="margin:0">${esc(metaParts.join(" · "))}</p>
    </article>
    <div class="sense-grid">
      <article class="stat"><b>${esc(fmtVal(s.temp_c, "°C"))}</b><span>氣溫</span></article>
      ${secondCard}
      <article class="stat"><b>${esc(fmtVal(s.humidity, "%"))}</b><span>相對濕度</span></article>
      ${rainCard}
    </div>
    ${extras.length ? `<p class="muted" style="margin-top:10px">${esc(extras.join(" · "))}</p>` : ""}
    ${alertsHtml}
    <p class="muted" style="margin-top:12px">${esc(d.note)}${sourceLink}</p>`;
}

function viewSense() {
  const isLive = state.senseScenario === "live";
  const simChips = [
    ["live", "回到即時測站"],
    ["wind", "強風模擬"],
    ["storm", "大雨模擬"],
    ["spo2", "低血氧模擬"],
  ];
  return `
    <section class="section" style="margin-top:0">
      <h2>即時觀測</h2>
      <p class="muted">串接中央氣象署即時氣象站觀測資料，出發前直接查看各路線鄰近測站的氣溫、風速、濕度與雨量。</p>
      <div class="presets">
        ${ROUTES.map(([id, name]) => `<button class="chip ${isLive && state.senseRoute === id ? "on" : ""}" type="button" data-sense-route="${id}">${esc(name)}</button>`).join("")}
        <button class="btn line" type="button" data-action="sense-refresh" ${state.senseLoading ? "disabled" : ""}><span class="sense-refresh-icon${state.senseRefreshing ? " spinning" : ""}">↻</span>${state.senseLoading ? "更新中⋯⋯" : "更新資料"}</button>
      </div>
      <div id="sense-readout">${senseReadoutHTML()}</div>
      <details class="panel" style="margin-top:16px" ${isLive ? "" : "open"}>
        <summary>異常警示模擬（測試警戒畫面）</summary>
        <p class="muted">平時天氣穩定時，可切換模擬數值查看強風、大雨或低血氧警戒提示。</p>
        <div class="presets" style="margin-bottom:0">
          ${simChips.map(([id, label]) => `<button class="chip ${state.senseScenario === id ? "on" : ""}" type="button" data-sense="${id}">${esc(label)}</button>`).join("")}
        </div>
      </details>
    </section>`;
}

function statusLabel(code) {
  if (code === "NEED_CLARIFY") return "還要問";
  return VERDICT[code] || code;
}

function viewEval() {
  const report = state.evalReport;
  const body = !report
    ? `<p>按下按鈕會一次跑完 10 組情境，檢查紅旗條件與資料來源是否正確觸發。</p>`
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
      <h2>安全規則驗證</h2>
      <p class="muted">這裡先收錄 10 組常見情境，確認遇上颱風、步道封閉或嚴重症狀時不會誤判為可出發（完整 120 組評測建置中）。</p>
      <button class="btn" type="button" data-action="eval">執行 10 組測試</button>
      <div id="eval-out" style="margin-top:16px">${body}</div>
    </section>`;
}

function viewStructure() {
  const rows = [
    ["①", "誰在用", "第一次組隊、一年爬幾次的人、帶隊的人。出發前要決定走不走，以及走到哪裡該回頭。"],
    ["②", "怎麼操作", "這個網站可以寫一句話、填表，或點現成例子。缺資料會問，不會先猜。"],
    ["③", "怎麼處理", "先聽你講，再查資料、計算、寫建議、核對出處。每次規劃上面都會列出這些步驟。"],
    ["④", "會做的事", "問缺的資料、查出處、看天氣、算時間、該停就停、一次把結果攤開。首頁那六張卡就是這些。"],
    ["⑤", "用哪些資料", "路線資料、氣象署這一週的鄉鎮預報、事先準備的壞天氣、知識卡。模型金鑰不放在網頁上。"],
    ["⑥", "怎麼算", "步行時間、哪一段適合走、高山症、風險分數、三種走法。颱風和封閉不會被其他優點平均掉。"],
    ["⑦", "畫面給什麼", "走法比較、高度變化、裝備、緊急卡、資料出處、該停的提醒。"],
    ["⑧", "範圍", "只做臺灣高山，不是通用的旅遊聊天。入園許可、床位、午後雷雨和高山症會直接影響能不能走。"],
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

function viewAbout() {
  return `
    <section class="section" style="margin-top:0">
      <h2>山徑守護者（TrailGuard TW）</h2>
      <p class="muted" style="font-style: italic;">以證據為基礎的臺灣高山行程規劃與風險決策支援代理人</p>

      <article class="panel" style="margin-top:16px">
        <h3>網站簡介</h3>
        <p>臺灣在 2019 年「開放山林」後，高山活動快速成長，但山域事故並沒有隨之下降。內政部統計 2015–2024 年間共發生 3,450 件山域事故，其中迷路 1,263 件（約 37%）；國家公園署亦指出，2023–2025 年高山型國家公園的事故發生率已由 2016–2019 年的 0.04–0.05% 上升至 0.08–0.09%。</p>
        <p>問題不在於「有沒有一個登山 App」，而在於<strong>行前決策與風險資訊沒有被有效整合</strong>：入園申請、氣象預報、步程參考、山屋水源、醫療指引、社群路況分散在不同網站與 PDF，新手自組隊必須自行拼湊，才能回答「這條路線適合我們嗎？」「午後雷雨會卡在哪一段？」「幾點前沒到撤退點就該回頭？」。</p>
        <p><strong>TrailGuard TW</strong> 是一個決策支援代理人，而不是聊天機器人。它的主要輸出是可追溯、可驗證、可行動的<strong>行前決策包</strong>：</p>
        <ul style="margin-top:8px; margin-left:20px;">
          <li>三個候選行程（安全／平衡／進取）</li>
          <li>逐段風險儀表板</li>
          <li>撤退點與回頭時間</li>
          <li>裝備與水源檢查表</li>
          <li>離線緊急卡</li>
          <li>每一項數字的<strong>來源與時間戳</strong></li>
        </ul>
      </article>

      <article class="panel" style="margin-top:16px">
        <h3>團隊</h3>
        <table style="width:100%; border-collapse: collapse; font-size: 14px; margin-top:8px;">
          <thead>
            <tr><th style="text-align:left; border-bottom:1px solid var(--line); padding:6px;">項目</th><th style="text-align:left; border-bottom:1px solid var(--line); padding:6px;">內容</th></tr>
          </thead>
          <tbody>
            <tr><td style="border-bottom:1px solid var(--line); padding:6px;">課程</td><td style="border-bottom:1px solid var(--line); padding:6px;">物聯網應用與資料分析</td></tr>
            <tr><td style="border-bottom:1px solid var(--line); padding:6px;">授課教師</td><td style="border-bottom:1px solid var(--line); padding:6px;">陳煥 教授</td></tr>
            <tr><td style="border-bottom:1px solid var(--line); padding:6px;">組員</td><td style="border-bottom:1px solid var(--line); padding:6px;">陳俊安、廖家暉、温偉成、郭冠良</td></tr>
            <tr><td style="border-bottom:1px solid var(--line); padding:6px;">學期</td><td style="border-bottom:1px solid var(--line); padding:6px;">2026 秋季</td></tr>
          </tbody>
        </table>
      </article>

      <article class="panel" style="margin-top:16px">
        <h3>授權與致謝</h3>
        <p>本網站為課程作業，僅供學術使用。</p>
        <p>資料來源包括內政部、國家公園署、中央氣象署、上河文化與相關學術文獻，使用時請遵循各來源之授權條款。</p>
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
    ${data.explanation ? `<article class="panel"><h3>行前重點摘要</h3><p>${plainSpeech(data.explanation)}</p></article>` : data.meta.llm === "failed" ? `<p class="muted">文字摘要暫時無法產生，請直接參考下方的路線計算結果。</p>` : ""}
    <div class="cards">
      ${data.candidates.map((item) => candidateCard(item, picked && item.id === picked.id, item.id === data.recommended_id, data.status)).join("")}
    </div>
    <article class="panel" style="margin-top:16px" id="print-elevation">
      <h3>海拔剖面</h3>
      ${elevationSVG(data.profile)}
    </article>
    ${picked ? `<div id="print-schedule">${scheduleTable(picked)}</div>` : ""}
    <div class="two" style="margin-top:16px">
      <div id="print-checklist">${checklistHTML(data.checklist)}</div>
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
  const dots = points.map((p) => `<circle cx="${x(p.dist)}" cy="${y(p.alt)}" r="4" fill="#c25822"></circle><text x="${x(p.dist)}" y="${y(p.alt) - 20}" text-anchor="middle" font-size="12" fill="#1b3a2e" font-weight="600">${esc(p.name)}</text><text x="${x(p.dist)}" y="${y(p.alt) - 6}" text-anchor="middle" font-size="10" fill="#5e675f">(H ${esc(p.alt)}m)</text>`).join("");
  return `<div class="elevation-wrap"><svg class="elevation" viewBox="0 0 ${w} ${h}" role="img" aria-label="路線海拔剖面"><path d="${area}" fill="rgba(44,107,73,0.18)"></path><path d="${line}" fill="none" stroke="#1b3a2e" stroke-width="3"></path>${dots}</svg></div>`;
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
  return `<article class="panel scroll"><h3>${esc(candidate.name)}的時間表</h3><p class="muted">「一般」為多數人的參考時間，「要預留」是預留較慢速度的時間，實際排程以「計畫」欄為準。</p><table class="wide"><thead><tr><th>日</th><th>路段</th><th>距離</th><th>一般／要預留（分）</th><th>計畫</th><th>時刻</th><th>時段</th><th>風險</th><th>撤退</th></tr></thead><tbody>${rows}</tbody></table></article>`;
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
    <p class="offline-hint">離線也能看</p>
    <h3>${esc(card.route)} · ${esc(card.date)}</h3>
    <p>${esc(card.party)} · ${esc(VERDICT[card.verdict] || card.verdict)}</p>
    <p>${esc(card.headline)}</p>
    <p>撤退點：${esc(card.retreat)}<br>回頭時間：${esc(card.turnaround)}<br>通訊參考：${esc(card.comms.join("、"))}</p>
    <p><b>緊急撥打 ${esc(card.call)}</b></p>
    <p>${esc(card.script)}</p>
    <p>${esc(card.symptoms)}</p>
    <p class="muted">${esc(card.disclaimer)}</p>
    <button class="btn line print-only" type="button" data-action="print">列印緊急卡</button>
  </article>`;
}

function printEmergencyCard() {
  const card = document.querySelector("#emergency");
  if (!card) return;
  document.querySelector("#print-root")?.remove();
  const root = document.createElement("div");
  root.id = "print-root";
  const clone = card.cloneNode(true);
  clone.removeAttribute("id");
  clone.querySelectorAll(".offline-hint, .print-only").forEach((el) => el.remove());
  root.appendChild(clone);
  document.body.appendChild(root);
  window.print();
  window.addEventListener("afterprint", () => root.remove(), { once: true });
}

function conflictHTML(conflicts) {
  if (!conflicts?.length) return "";
  return conflicts.map((item) => `<article class="panel"><h3>${esc(item.topic)}：</h3><div class="conflict"><div class="official"><b>官方資料</b><p>${esc(item.official)}</p></div><div class="community"><b>山友回報 ${esc(item.community_observed_at || "")}</b><p>${esc(item.community)}</p></div></div></article>`).join("");
}

function ledgerHTML(data) {
  const rows = (data.evidence || []).map((row) => `<tr>
    <td>${esc(row.claim)}<br><span class="muted">${esc(row.value)}</span></td>
    <td><span class="tier">${esc(TIERS[row.source.tier] || row.source.tier)}</span><br>${esc(row.source.name)}${row.source.url ? `<br><a href="${esc(row.source.url)}" target="_blank" rel="noopener noreferrer" class="source-link">開啟出處</a>` : ""}</td>
    <td>${esc(String(row.observed_at).slice(0, 10))}<br>${esc(ROW_STATUS[row.status] || row.status)}</td>
  </tr>`).join("");
  const covered = data.audit && data.audit.egr >= 1;
  return `<article class="panel scroll"><h3>這次判斷用了哪些資料</h3><p class="muted">${covered ? "以下各項皆附上資料來源；步程與風險分數皆為模型估算值，僅供行前參考。" : "有些項目還沒有出處。"}</p><table class="wide"><thead><tr><th>項目</th><th>來源</th><th>時間</th></tr></thead><tbody>${rows}</tbody></table></article>`;
}

function presets() {
  const gear = { gearKnown: true, gear: ALL_GEAR, symptoms: [] };
  return {
    qixing: { ...blankBrief(), ...gear, query: "這週末兩位新手走七星主峰，一日來回", route_id: "qixing", fitness: "novice", party_size: "2", load_kg: "6", prior_ams: "no", has_permit: "yes", has_hut: "yes", scenario: "normal", start_date: nextSaturday() },
    yushan: { ...blankBrief(), ...gear, query: "4/10 兩位有經驗的人走玉山主峰，入園許可和排雲床位都有", route_id: "yushan_main", start_date: "2027-04-10", fitness: "experienced", party_size: "2", load_kg: "10", prior_ams: "no", has_permit: "yes", has_hut: "yes" },
    novice: { ...blankBrief(), ...gear, query: "4/10 兩位新手想爬玉山，入園許可和床位都有，沒有高山症史", route_id: "yushan_main", start_date: "2027-04-10", fitness: "novice", party_size: "2", load_kg: "12", prior_ams: "no", has_permit: "yes", has_hut: "yes" },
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

function stopSense() {
  if (state.senseTimer) {
    clearInterval(state.senseTimer);
    state.senseTimer = null;
  }
}

async function loadSense(force = false) {
  if (state.view !== "sense") return;
  state.senseLoading = true;
  state.senseError = "";
  if (!state.senseData || force) render();
  try {
    const params = new URLSearchParams({
      route_id: state.senseRoute,
      scenario: state.senseScenario,
      tick: String(state.senseTick),
    });
    if (force) params.set("refresh", "1");
    state.senseData = await api(`/api/sensors?${params.toString()}`);
  } catch (err) {
    state.senseError = STATIC_SITE
      ? "無法讀取氣象觀測資料，請重新整理後再試。"
      : "無法連線至氣象觀測服務，請確認伺服器運作中。";
  } finally {
    state.senseLoading = false;
    state.senseRefreshing = false;
    if (state.view === "sense") render();
  }
}

function startSense() {
  stopSense();
  loadSense(false);
  const interval = state.senseScenario === "live" ? 60000 : 3000;
  state.senseTimer = setInterval(() => {
    if (state.view !== "sense") return;
    if (state.senseScenario !== "live") state.senseTick += 1;
    loadSense(false);
  }, interval);
}

async function runEval() {
  const box = document.querySelector("#eval-out");
  if (box) box.innerHTML = "<div class='panel'>測試執行中⋯⋯</div>";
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
  if (action?.dataset.action === "toggle-gear") {
    const gearChecks = document.querySelector("#gear-checks");
    const inputs = gearChecks.querySelectorAll('input[type="checkbox"]');
    const isChecked = action.querySelector('input').checked;
    inputs.forEach(input => {
      input.disabled = !isChecked;
      if (!isChecked) input.checked = false;
      input.parentElement.classList.toggle("gear-off", !isChecked);
    });
    scrape();
    render();
    return;
  }
  if (action?.dataset.action === "clarify-date") {
    const value = document.querySelector("#clarify-date")?.value;
    if (value) answer("start_date", value, value);
  }
  if (action?.dataset.action === "search") loadKnowledge();
  if (action?.dataset.action === "sense-refresh") {
    state.senseRefreshing = true;
    loadSense(true);
  }
  if (action?.dataset.action === "eval") runEval();
  if (action?.dataset.action === "print") printEmergencyCard();
  const pick = event.target.closest("[data-pick]");
  if (pick && state.result) {
    scrape();
    state.picked = pick.dataset.pick;
    render();
  }
  const choice = event.target.closest("[data-answer]");
  if (choice) answer(choice.dataset.answer, choice.dataset.value, choice.dataset.label);
  const senseRoute = event.target.closest("[data-sense-route]");
  if (senseRoute) {
    state.senseRoute = senseRoute.dataset.senseRoute;
    state.senseScenario = "live";
    state.senseTick = 0;
    state.senseData = null;
    startSense();
  }
  const sense = event.target.closest("[data-sense]");
  if (sense) {
    state.senseScenario = sense.dataset.sense;
    state.senseTick = 0;
    state.senseData = null;
    startSense();
  }
});

if (location.hash) {
  const name = location.hash.slice(1);
  if (["home", "plan", "knowledge", "sense", "eval", "about"].includes(name)) state.view = name;
}
render();
if (state.view === "knowledge") loadKnowledge();
if (state.view === "sense") startSense();
