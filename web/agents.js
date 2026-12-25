// The conversation keeps only a structured, editable brief in this tab.
const chat = {mode:"chat", question:null, preview:null, llmConfigured:null, draft:"", formResult:null};
const modes = {live:"中央氣象署測站", normal:"正常行進", wind:"強風增強", storm:"午後雷雨",
  cold:"低溫", spo2:"生理訊號變化", delay:"步程落後", offline:"裝置失聯"};
const monitor = {token:"", session:null, socket:null, timer:null, error:"", busy:false,
  scene:"live", speed:5, route:"yushan_main", connected:false, metric:"wind", link:false,
  customEnd:false, endInput:"", countdown:null};
const routeName = id => ROUTES.find(row => row[0] === id)?.[1] || "未定";
const sendJSON = body => ({method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
const agentButton = (action, text, style="chip") =>
  `<button class="${style}" type="button" data-agent="${action}" ${(state.view==="monitor"?monitor.busy:state.loading) ? "disabled" : ""}>${esc(text)}</button>`;
const say = text => `<button class="chip" type="button" data-say="${esc(text)}">${esc(text)}</button>`;

function planTabs() {
  return `<div class="tabs">${agentButton("chat","對話規劃",chat.mode==="chat"?"chip on":"chip")}
    ${agentButton("form","進階表單",chat.mode==="form"?"chip on":"chip")}
    ${agentButton("reset","重新開始")}</div>`;
}

function setBrief(p) {
  const ynValue = v => v == null ? "" : v ? "yes" : "no";
  state.brief = {...blankBrief(), route_id:p.route_id || "", start_date:p.start_date || "", fitness:p.fitness || "",
    party_size:p.party_size ?? "", load_kg:p.load_kg ?? "", prior_ams:ynValue(p.prior_ams),
    has_permit:ynValue(p.has_permit), has_hut:ynValue(p.has_hut), scenario:p.scenario || "normal",
    symptoms:p.symptoms || [], gearKnown:p.gear != null, gear:p.gear || [], lateStart:!!Object.keys(p.start_overrides || {}).length};
}

function syncFormResult(data) {
  chat.question = data.clarifying_question;
  if (!chat.question) state.transcript.push({role:"agent",text:data.decision.headline});
  const p = {...payload(), ...data.trip_brief};
  if (p.gear && data.checklist) p.gear = data.checklist.gear.filter(g=>g.have).map(g=>g.id);
  setBrief(p);
  chat.formResult = payload();
}

function briefCard() {
  const b = state.brief;
  const current = chat.preview ? chat.original : state.result;
  const notices = current?.notices || [];
  const forecast = current?.meta?.forecast;
  const weather = forecast?.covered ? "鄉鎮預報" : forecast?.periods.length ? "部分預報" :
    current?.checklist ? "模擬試算" : "規劃時自動查詢";
  const ynText = v => v === "yes" ? "有" : v === "no" ? "無" : "待確認";
  const rows = [
    ["路線",routeName(b.route_id)],["出發日",b.start_date || "未定"],
    ["隊伍", b.party_size ? `${b.party_size} 人` : "未填，估算用 2 人"],
    ["經驗",({novice:"新手", intermediate:"半經驗",experienced:"有經驗",leader:"領隊"})[b.fitness] || "待確認"],
    ["每人負重",b.load_kg === "" ? "依經驗估算" : `${b.load_kg} kg`],
    ["高山症史",ynText(b.prior_ams)],["入園許可",ynText(b.has_permit)],["床位",ynText(b.has_hut)],
    ["天氣",({normal:weather,thunderstorm:"模擬雷雨",closure:"模擬封閉",typhoon:"模擬颱風",high_wind:"模擬強風"})[b.scenario]],
    ["裝備", b.gearKnown ? `已勾選 ${b.gear.length} 項` : "未核對"]
  ];
  return `<article class="panel"><div class="row-head"><h3>目前行程</h3>${agentButton("form","編輯條件與裝備")}</div>
    <dl class="trip-data">${rows.map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>
    ${b.lateStart ? "<small>已設定 08:00 出發</small>" : ""}
    ${notices.map(text=>`<p class="muted">${esc(text)}</p>`).join("")}</article>`;
}

function chatNotice() {
  if (STATIC_SITE) return "靜態版使用瀏覽器內的規則解析。";
  if (chat.llmConfigured===false) return "目前使用規則解析。請勿輸入個人資料。";
  return "一般訊息可能送交外部 AI 模型分析，請勿輸入個人資料。";
}

async function checkChatModel() {
  try {
    const health = await api("/api/health", {cache:"no-store"});
    chat.llmConfigured = health.llm_configured;
    const notice = document.querySelector("#chat-notice");
    if (notice) notice.textContent = chatNotice();
  } catch {
    // Keep the privacy reminder visible if the status request fails.
  }
}

function chatPanel() {
  const q = chat.question;
  const messages = state.transcript.map(m=>`<div class="bubble ${m.role}">${esc(m.text)}${(m.sources || [])
    .filter(s=>/^https?:\/\//.test(s)).map((s,i)=>` <a class="source-link" href="${esc(s)}" target="_blank" rel="noopener">來源 ${i+1}</a>`).join("")}</div>`).join("");
  const options = q?.options?.map(o=>say(o.label)).join("") || "";
  const shortcuts = !messages ? `${say("我們四個新手下週六爬玉山")}${say("明天兩人第一次走七星山")}${say("玉山現在幾度？")}`
    : chat.preview ? `${agentButton("accept","套用試算")}${agentButton("discard","保留原案")}`
    : q ? (q.input==="date" ? `<label>出發日<input type="date" id="chat-date"></label>${agentButton("date","就這一天")}` : options)
    : state.result?.candidates?.length ? ["比較三個方案","出發日天氣如何？","如果午後雷雨呢？","為什麼是這個決策？","需要帶哪些裝備？"].map(say).join("") : "";
  const result = state.result;
  return `<section class="panel chat-panel"><div class="row-head"><h3>山徑守護者</h3><small>行前對話</small></div>
    <div id="chat-log" class="dialogue" role="log" aria-live="polite">
      <div class="bubble agent">想走哪條路線？可以一起告訴我日期、人數、經驗和每人負重。</div>
      ${messages}${state.loading?'<div class="bubble agent">正在核對條件與資料…</div>':""}
      ${state.error?`<div class="alert">${esc(state.error)}</div>`:""}
    </div>
    <div class="presets">${state.loading?"":shortcuts}</div>
    <form id="chat-form"><textarea id="chat-input" aria-label="輸入登山需求" placeholder="輸入訊息，Enter 送出" maxlength="800" required ${state.loading?"disabled":""}>${esc(chat.draft)}</textarea>
    <button class="btn dark" ${state.loading?"disabled":""}>送出</button></form>
    <small id="chat-notice">${chatNotice()}</small>
    ${!STATIC_SITE && state.transcript.at(-1)?.monitor ? agentButton("monitor","前往自主監控確認","btn line"):""}
    ${result && !q ? agentButton("show-result","查看分析結果","btn line mobile-jump"):""}
    </section>`;
}

function planResults() {
  const result = state.result;
  const q = chat.preview ? result?.clarifying_question : chat.question;
  let html = briefCard();
  if (chat.mode==="form" && state.loading) {
    return html + `<div class="panel" role="status">${STATIC_SITE && !enginePromise ? "第一次開啟需先載入計算工具，大約等十幾秒。" : "正在計算步程、天氣與風險⋯⋯"}</div>`;
  }
  if (state.error && chat.mode==="form") html += `<div class="panel alert">${esc(state.error)}</div>`;
  if (chat.preview) {
    html += `<div class="alert watch">下方為假設試算，原案已保留。${agentButton("accept","套用試算")} ${agentButton("discard","取消")}</div>`;
  }
  if (result && result.status!=="NEED_CLARIFY") return html + renderResult(result);
  if (!q && state.brief.route_id) {
    return html + `<article class="panel"><h3>行程分析</h3><p>條件已更新，請重新計算行程。</p>
      <button class="btn" type="button" data-action="submit" ${state.loading?"disabled":""}>算出這次行程</button></article>`;
  }
  return html + `<article class="panel"><h3>${q?"還需要確認":"可規劃的路線"}</h3>
    ${q ? `<p>${esc(q.text)}</p>`:`<div class="presets">${ROUTES.map(([,name])=>say(name)).join("")}</div>`}
    <p class="muted">資料齊全後會自動查詢出發日鄰近鄉鎮預報、提醒裝備，並計算步程、風險與折返時間。也可點選範例：</p>
    <div class="presets">${presetBtn("qixing","新手七星山")}${presetBtn("yushan","玉山三天")}${presetBtn("typhoon","颱風試算")}</div></article>`;
}

function discardPreview() {
  if (chat.preview) {
    state.result = chat.original;
    state.picked = chat.originalPick;
  }
  chat.preview = chat.original = null;
}

async function sendChat(message) {
  if (!message.trim() || state.loading) return;
  discardPreview();
  state.loading = true;
  state.error = chat.draft = "";
  state.transcript.push({role:"user",text:message});
  render();
  try {
    const data = await api("/api/chat", sendJSON({message,brief:payload()}));
    if (data.parser==="llm+rules") chat.llmConfigured = true;
    if (data.llm_fallback==="not_configured") chat.llmConfigured = false;
    if (data.intent==="RESET") {
      state.result = null;
      state.transcript = [];
    }
    setBrief(data.brief);
    chat.question = data.question;
    if (data.preview) {
      chat.preview = data.preview;
      chat.original = state.result;
      chat.originalPick = state.picked;
      const before = state.result?.candidates?.find(c=>c.id===state.picked);
      const after = data.result.candidates.find(c=>c.id===state.picked);
      if (before && after) data.text += `\n${before.name}方案：最少餘裕 ${before.time_buffer_min} → ${after.time_buffer_min} 分，整體判定 ${state.result.status} → ${data.result.status}。`;
    }
    if (data.result) {
      state.result = data.result;
      state.picked = data.result.recommended_id;
    }
    if (data.selected && state.result?.candidates?.some(c=>c.id===data.selected)) state.picked = data.selected;
    state.transcript.push({role:"agent",text:data.text,sources:data.sources,
      monitor:["STOP_MONITOR","START_MONITOR"].includes(data.intent)});
  } catch (e) {
    state.error = "訊息未送達，請重試。"+e.message;
    chat.draft = message;
  } finally {
    state.loading = false;
    render();
    if (window.innerWidth>980) document.querySelector("#chat-input")?.focus({preventScroll:true});
  }
}

function updateIndicator() {
  const s = monitor.session;
  const latest = s?.events.at(-1);
  const warning = s?.state==="running" && latest && latest.level!=="normal" && latest.at > (s.ack || 0);
  const dot = document.querySelector("#monitor-dot");
  dot.textContent = s ? (warning?" !":" •") : "";
  document.querySelector("#monitor-banner").innerHTML = state.view!=="monitor" && warning ?
    `<a href="#monitor" data-view="monitor">${s.scene==="live"?"測站":"模擬"}警示 · ${esc(latest.text)}　查看監控 →</a>` : "";
}

const metrics = {wind:["風速／陣風","m/s"], temp:["氣溫","°C"], rain:["累積雨量","mm"], hr:["心率","bpm"],
  spo2:["血氧","%"], alt:["海拔","m"], pace:["速度比","×"], battery:["電量","%"]};
const levels = {critical:"警戒",watch:"注意",unknown:"資料中斷",normal:"未達警戒"};
const clockTW = ts => new Date(ts*1000).toLocaleString("zh-TW",{timeZone:"Asia/Taipei",hour12:false});
const nowSeconds = () => Math.floor(Date.now()/1000);
const monitorLimit = live => live ? 30*86400 : 1800;
// datetime-local has no time zone. Both formatting and parsing use Taiwan time.
const inputTW = ts => new Date((ts+8*3600)*1000).toISOString().slice(0,16);
const parseTW = value => Date.parse(value+":00+08:00")/1000;

function linkedCandidate() {
  if (!monitor.link || chat.preview || state.brief.route_id!==monitor.route) return null;
  return state.result?.candidates.find(c=>c.id===(state.picked || state.result.recommended_id));
}

function remainingTime(end) {
  const n = end - nowSeconds();
  if (n<=0) return "已到結束時間";
  const days = Math.floor(n/86400), hours = Math.floor(n/3600)%24, minutes = Math.floor(n/60)%60;
  return `${days?days+" 天 ":""}${days||hours?hours+" 小時 ":""}${minutes} 分 ${n%60} 秒`;
}

function runCountdown() {
  clearInterval(monitor.countdown);
  monitor.countdown = setInterval(()=>{
    const timer = document.querySelector("#monitor-remaining");
    if (timer && monitor.session) timer.textContent = remainingTime(monitor.session.expiry);
  },1000);
}

function endField(value, limit) {
  return `<label>結束日期與時間（台灣時間）
    <input type="datetime-local" id="monitor-end" required min="${inputTW(nowSeconds()+60)}"
      max="${inputTW(limit)}" value="${esc(value)}"></label>`;
}

function scheduleHint(end, tripEnd) {
  if (tripEnd && end<tripEnd) return "所選時間早於預計下山時間，監控會在行程結束前停止。";
  return "";
}

function scheduleOptions(candidate) {
  const live = monitor.scene==="live";
  const now = nowSeconds(), limit = now+monitorLimit(live);
  const tripEnd = live && candidate?.return_at;
  const end = tripEnd || (live ? now+86400 : limit);
  const label = tripEnd ? "至預計下山時間" : live ? "啟動後 24 小時" : "啟動後 30 分鐘";
  const invalid = end<=now || end>limit;
  const value = monitor.endInput || inputTW(invalid ? now+86400 : end);
  return `<div class="schedule">
    <label>監控期限<select id="monitor-duration">
      ${opt("auto",label,monitor.customEnd?"custom":"auto")}${opt("custom","自訂結束時間",monitor.customEnd?"custom":"auto")}
    </select></label>
    ${monitor.customEnd ? endField(value,limit) : `<div>預計結束（台灣時間）<strong>${inputTW(end).replace("T"," ")}</strong></div>`}
  </div>
  ${!monitor.customEnd && invalid ? `<p class="alert watch">${end<=now?"預計下山時間已過":"預計下山時間距今超過 30 天"}，請改用自訂結束時間或調整行程。</p>`:""}
  ${monitor.customEnd && tripEnd ? `<p>方案預計下山：${inputTW(tripEnd).replace("T"," ")}（台灣時間）。請預留行程延誤時間。</p>
    <div class="schedule-hint" role="status">${scheduleHint(parseTW(value),tripEnd)}</div>`:""}
  <p class="muted">確認後立即開始，最長 ${live?"30 天":"30 分鐘"}。暫停期間繼續倒數，結束時自動刪除紀錄。</p>`;
}

function editSchedule() {
  const s = monitor.session;
  if (!s) return;
  const limit = s.created+monitorLimit(s.scene==="live");
  // Keep the editor outside #app so an incoming observation cannot interrupt typing.
  const dialog = document.createElement("dialog");
  dialog.id = "schedule-editor";
  dialog.className = "panel";
  dialog.setAttribute("aria-labelledby","schedule-title");
  dialog.innerHTML = `<form class="form-grid">
    <h3 id="schedule-title">調整監控結束時間</h3>
    <div>目前設定：${clockTW(s.expiry)}</div>
    ${s.base.return_at?`<div>預計下山：${clockTW(s.base.return_at)}</div>`:""}
    ${endField(inputTW(s.expiry),limit)}
    <div class="schedule-hint" role="status">${scheduleHint(s.expiry,s.scene==="live" && s.base.return_at)}</div>
    <small>最晚可設至 ${inputTW(limit).replace("T"," ")}。修改會保留現有紀錄，到時自動停止並刪除。</small>
    <div role="alert"></div>
    <div class="actions"><button type="button" class="btn line">取消</button><button class="btn dark">儲存時間</button></div>
  </form>`;
  dialog.querySelector("button").onclick = ()=>dialog.close();
  dialog.onclose = ()=>dialog.remove();
  dialog.onsubmit = async e=>{
    e.preventDefault();
    const end = parseTW(dialog.querySelector("input").value);
    if (monitor.busy || !monitor.session) return;
    monitor.busy = true;
    dialog.querySelectorAll("button").forEach(b=>b.disabled=true);
    try {
      monitor.session = await api("/api/monitor/schedule",{method:"PATCH",
        headers:{"Content-Type":"application/json",Authorization:`Bearer ${monitor.token}`},
        body:JSON.stringify({end_at:end})});
      monitor.error = "";
      dialog.close();
    } catch(err) {
      if (err.status===404) { forgetMonitor(); monitor.error = err.message; }
      else dialog.querySelector("[role=alert]").textContent = err.message;
    } finally {
      monitor.busy = false;
      dialog.querySelectorAll("button").forEach(b=>b.disabled=false);
      redrawMonitor();
    }
  };
  document.body.append(dialog);
  dialog.showModal();
}

function trendScale(metric, min, max) {
  // Keep constant series visible, with sensible tick precision for each sensor.
  const resolution = {wind:0.1, temp:0.1, rain:0.1, pace:0.01}[metric] ?? 1;
  const target = Math.max(resolution, (max-min)/4);
  const magnitude = 10 ** Math.floor(Math.log10(target));
  const steps = magnitude>=10 ? [1,2,2.5,5,10] : [1,2,5,10];
  const step = steps.find(n=>n*magnitude>=target)*magnitude;
  let low = Math.floor(min/step), high = Math.ceil(max/step);
  if (high-low<3) {
    low -= Math.ceil((4-(high-low))/2);
    if (metric!=="temp") low = Math.max(0,low);
    if (metrics[metric][1]==="%") low = Math.min(low,Math.floor(100/step)-4);
    high = low+4;
  }
  return Array.from({length:high-low+1}, (_,i)=>Number(((low+i)*step).toFixed(2)));
}

function trendChart(s, metric) {
  const [name, unit] = metrics[metric];
  const live = s.scene==="live";
  const rows = s.history;
  const values = rows.map(row=>row[metric]).filter(Number.isFinite);
  const count = `共 ${rows.length} 筆 · 有效 ${values.length} 筆 · 缺測 ${rows.length-values.length} 筆`;
  const header = `<div class="trend-summary"><strong>${name}（${unit}）</strong><small>${count}</small></div>`;
  if (!values.length) return `${header}<p class="muted">此項目尚無有效讀值。</p>`;

  // Missing packets still occupy time. Simulated elapsed time pauses with the device.
  const times = rows.map((row,i)=>live ? row.at : row.elapsed ?? s.elapsed-(rows.length-i)*5*s.speed);
  const first = times[0], last = times.at(-1);
  const crossesDay = live && inputTW(first).slice(0,10)!==inputTW(last).slice(0,10);
  const axis = live ? `紀錄時間（台灣時間，${crossesDay?"月/日 ":""}時:分）` : "模擬經過時間（秒）";
  const timeLabel = ts => {
    if (!live) return String(Math.round(ts));
    const stamp = inputTW(ts);
    return (crossesDay ? stamp.slice(5,10).replace("-","/")+"<br>" : "") + stamp.slice(11,16);
  };
  const min = Math.min(...values), max = Math.max(...values);
  const ticks = trendScale(metric,min,max);
  const x = ts => first===last ? 50 : 100*(ts-first)/(last-first);
  const y = v => 100*(ticks.at(-1)-v)/(ticks.at(-1)-ticks[0]);
  const yGrid = ticks.map(v=>`<span class="trend-y" style="top:${y(v)}%"><span>${v}</span></span>`).join("");
  const divisions = Math.min(4, rows.length-1);
  const xGrid = Array.from({length:divisions+1},(_,i)=>{
    const fraction = i/(divisions||1);
    const ts = live ? first+(last-first)*fraction : times[Math.round((rows.length-1)*fraction)];
    return `<span class="trend-x" style="left:${x(ts)}%">${timeLabel(ts)}</span>`;
  }).join("");

  let path = "", dots = "";
  rows.forEach((row,i)=>{
    const v = row[metric];
    if (!Number.isFinite(v)) return;
    const px = x(times[i]), py = y(v);
    const join = i>0 && Number.isFinite(rows[i-1][metric]) && row.station===rows[i-1].station;
    path += `${join?"L":"M"}${px},${py}`;
    const when = live ? clockTW(times[i]) : `模擬 ${times[i]} 秒`;
    dots += `<circle cx="${px}%" cy="${py}%" r="${rows.length>50?2:3}"><title>${when} · ${name} ${v} ${unit}</title></circle>`;
  });
  const t = s.analysis.trends[metric];
  return `<figure class="trend-chart">
    ${header}
    <div class="trend-plot${crossesDay?" cross-day":""}">
      ${yGrid}${xGrid}
      <svg role="img" aria-label="${name}隨${axis}變化，${count}，範圍 ${min} 至 ${max} ${unit}">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none">
          <path d="${path}" vector-effect="non-scaling-stroke"/>
        </svg>${dots}
      </svg>
    </div>
    <figcaption>${axis}</figcaption>
    <small>範圍 ${min}–${max} ${unit}${t?.n ? ` · 近 ${t.n} 筆均值 ${t.mean} ${unit}，指數移動平均 ${t.ewma} ${unit}，斜率 ${t.slope} ${unit}／筆`:""}</small>
  </figure>`;
}

function monitorDashboard(s) {
  const p = s.history.at(-1), a = s.analysis, d = s.decision;
  const live = s.scene==="live";
  const keys = Object.keys(metrics).slice(0, live ? 3 : 8);
  const running = s.state==="running";
  const mode = live ? "測站觀測" : `模擬 · ${modes[s.scene]} ${s.speed}×`;
  const stale = running && (Date.now()/1000 > s.due + (live?120:12) ||
    (live && p?.obs_time && Date.now()-Date.parse(p.obs_time)>1800000));
  return `<div class="panel monitor-head"><div class="row-head"><h3>${routeName(s.route_id)} · ${mode}</h3>
    <span>${running?(stale?"更新逾時":monitor.connected?"監控中":"連線確認中"):"已暫停"}</span></div>
    <p>${live?"每 10 分鐘自動檢查測站，缺測時 5 分鐘後重查。":"虛擬裝置 TG001 · 模擬 MQTT 發布／訂閱，每 5 秒傳送。所有讀值均為合成資料。"}</p>
    <div class="schedule">
      <div>預計結束（台灣時間）<strong>${clockTW(s.expiry)}</strong></div>
      <div>剩餘監控時間<strong role="timer" id="monitor-remaining">${remainingTime(s.expiry)}</strong></div>
    </div>
    <p><small>${live && s.base.return_at===s.expiry?"依啟動時的所選方案，監控至預計下山時間。":""}暫停期間繼續倒數，結束時自動刪除紀錄。</small></p>
    <div class="presets">${agentButton(running?"pause":"resume",running?"暫停監控":"繼續監控")}${agentButton("schedule","調整結束時間")}${agentButton("stop","停止並刪除紀錄")}</div></div>
    ${stale || !running || !monitor.connected?'<p class="alert">以下為上次紀錄，請先確認連線與觀測時間。</p>':""}
    ${!p ? "<p>等待第一筆資料…</p>" : `
    <article class="panel"><div class="row-head"><h3>${esc(p.source)} · ${levels[a.level]}</h3>
      <small>${esc(p.obs_time || clockTW(p.at))}${p.distance!=null?` · 距代表點 ${p.distance} km`:""}</small></div>
      ${a.reasons.length?`<div class="alert ${a.level==="watch"?"watch":""}">${a.reasons.map(esc).join("<br>")}
        ${s.events.at(-1).at>(s.ack||0)?agentButton("ack","已讀"):""}</div>`:""}
      <div class="monitor-values">${keys.map(k=>`<div><small>${metrics[k][0]}</small><b>${esc(p[k]??"—")} <small>${metrics[k][1]}</small></b></div>`).join("")}</div>
    </article>
    <div class="two"><article class="panel"><div class="row-head"><h3>感測趨勢</h3>
    <select id="metric" aria-label="趨勢項目">${keys.map(k=>opt(k,metrics[k][0],monitor.metric)).join("")}</select></div>${trendChart(s,monitor.metric)}</article>
    <article class="panel"><h3>行程重新評估</h3>
      ${s.base.status?`<p>${esc(s.base.date)} · ${esc(s.base.name)} · 第 ${s.base.day} 天</p>
      <b>${s.base.status} → ${d.status}</b>
      <p>原餘裕 ${s.base.buffer} 分 → ${d.buffer==null?"資料不足":d.buffer+" 分"}</p>
      <small>以原方案餘裕最少的一天，套用當下風速及模擬速度做壓力試算。未取得實際位置，不代表剩餘時間或出發日預報。</small>`:
      `<p>${d.status==="UNASSESSED"?"僅監測環境，未判定行程。":d.status+" · 請暫停並重新評估。"}</p>
      <small>從規劃結果建立任務，可比較原行程的時間餘裕。</small>`}
      <p><a href="#plan" data-view="plan">回到規劃行程 →</a></p></article></div>
    <article class="panel"><h3>判斷與警示紀錄</h3>${s.notification?`<p>最近外部通知：${esc(s.notification)}</p>`:""}
    ${[...s.events].reverse().map(e=>`<p><small>${clockTW(e.at)} · ${levels[e.level]}${s.base.status?` · ${esc(e.status)}`:""}</small><br>${esc(e.text)}</p>`).join("")}</article>`}`;
}

function viewMonitor() {
  const s = monitor.session;
  const linked = linkedCandidate();
  return `<section class="section agent-page"><h2>自主監控</h2>
    <p class="muted">監控與行前規劃分開執行。網頁關閉後無法接收站內警示。緊急狀況請撥 119。</p>
    ${STATIC_SITE?`<article class="panel">靜態版未執行背景任務。<a href="https://aiot-final-project.onrender.com/#monitor">開啟 FastAPI 版 →</a></article>`:`
    ${monitor.error?`<p class="alert">${esc(monitor.error)}</p>`:""}
    ${s ? monitorDashboard(s) : monitor.token ? "<p>正在恢復監控任務…</p>" : `<article class="panel">
      <h3>建立監控任務</h3><div class="grid-3">
      <label>監控路線<select id="monitor-route">${ROUTES.map(([id,n])=>opt(id,n,monitor.route)).join("")}</select></label>
      <label>資料來源與情境<select id="monitor-scene">${Object.entries(modes).map(([id,n])=>opt(id,id==="live"?n:"模擬 · "+n,monitor.scene)).join("")}</select></label>
      ${monitor.scene!=="live"?`<label>模擬速度<select id="monitor-speed">${[1,5,10,30].map(v=>opt(v,v+"×",monitor.speed)).join("")}</select></label>`:""}
      </div>
      <p>${monitor.scene==="live"?"取得鄰近測站觀測。缺測時不以模擬數據替代。":"七種合成情境供展示。模擬速度不影響監控倒數。"}</p>
      ${linked?`<p>將附上 ${esc(state.brief.start_date)} 的${esc(linked.name)}方案與原判定。</p>`:
        "<p>僅監測環境；如要連結行程，請從規劃結果設定。</p>"}
      ${scheduleOptions(linked)}
      <small>僅保存路線、排程摘要、讀值及事件。停止時刪除。正式測站警示可能轉送至站方設定的通知端點。</small>
      <div class="actions">${agentButton("start",monitor.busy?"建立中…":"確認啟動監控","btn dark")}</div>
    </article>`}`}</section>`;
}

function redrawMonitor() {
  updateIndicator();
  if (state.view==="monitor") render();
}

function forgetMonitor() {
  clearTimeout(monitor.timer);
  clearInterval(monitor.countdown);
  document.querySelector("#schedule-editor")?.close();
  monitor.customEnd = false;
  monitor.endInput = "";
  monitor.token = "";
  monitor.socket?.close();
  monitor.socket = monitor.session = null;
  monitor.connected = false;
  localStorage.removeItem("tg-monitor");
}

function subscribeMonitor() {
  runCountdown();
  const ws = new WebSocket(`${location.protocol==="https:"?"wss":"ws"}://${location.host}/ws/monitor`);
  monitor.socket = ws;
  ws.onopen = () => ws.send(monitor.token);
  ws.onmessage = event => {
    if (monitor.socket!==ws) return;
    const data = JSON.parse(event.data);
    monitor.connected = true;
    monitor.error = "";
    if (!data.heartbeat) monitor.session = data;
    redrawMonitor();
  };
  ws.onclose = event => {
    if (monitor.socket!==ws) return;
    monitor.connected = false;
    if (event.code===4404) {
      const ended = monitor.session && monitor.session.expiry<=nowSeconds();
      forgetMonitor();
      monitor.error = ended ? "已到預計結束時間，本次監控已結束。" : "監控已停止或服務重啟，請重新建立。";
    } else {
      monitor.error = "監控連線中斷，將自動重連。";
      monitor.timer = setTimeout(restoreMonitor,5000);
    }
    redrawMonitor();
  };
}

async function restoreMonitor() {
  monitor.token = localStorage.getItem("tg-monitor") || "";
  if (!monitor.token) return;
  monitor.busy = true;
  try {
    monitor.session = await api("/api/monitor/status",{headers:{Authorization:`Bearer ${monitor.token}`}});
    subscribeMonitor();
  } catch(e) {
    monitor.error = e.message;
    if (e.status===404) forgetMonitor();
    else monitor.timer = setTimeout(restoreMonitor,10000);
  } finally {
    monitor.busy = false;
    redrawMonitor();
  }
}

async function controlMonitor(action) {
  if (monitor.busy || (action==="start" && monitor.token)) return;
  let endAt = null;
  if (action==="start" && monitor.customEnd) {
    const input = document.querySelector("#monitor-end");
    if (!input?.reportValidity()) return;
    monitor.endInput = input.value;
    endAt = parseTW(monitor.endInput);
  }
  if (action==="stop" && !confirm("確定停止監控並刪除這次的觀測與警示紀錄？")) return;
  monitor.error = "";
  monitor.busy = true;
  redrawMonitor();
  try {
    if (action==="start") {
      const bind = linkedCandidate();
      const data = await api("/api/monitor/start",sendJSON({route_id:monitor.route,scene:monitor.scene,
        speed:monitor.speed,brief:bind?payload():null,candidate:bind?.id,end_at:endAt}));
      monitor.session = data.session;
      monitor.token = data.token;
      monitor.metric = "wind";
      localStorage.setItem("tg-monitor",data.token);
      subscribeMonitor();
    } else {
      const data = await api(`/api/monitor/${action}`,{method:"POST",headers:{Authorization:`Bearer ${monitor.token}`}});
      if (action==="stop") forgetMonitor();
      else monitor.session = data;
    }
  } catch(e) {
    if (e.status===404) forgetMonitor();
    monitor.error = e.message;
  } finally {
    monitor.busy = false;
    redrawMonitor();
  }
}

document.addEventListener("submit", e=>{
  if (e.target.id==="chat-form") {
    e.preventDefault();
    sendChat(document.querySelector("#chat-input").value);
  }
});
document.addEventListener("keydown", e=>{
  if (e.target.id==="chat-input" && e.key==="Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    e.target.form.requestSubmit();
  }
});
document.addEventListener("input", e=>{
  if (e.target.id==="chat-input") chat.draft = e.target.value;
  if (e.target.id==="monitor-end") {
    const hint = document.querySelector(".schedule-hint");
    const trip = monitor.session ? monitor.session.scene==="live" && monitor.session.base.return_at :
      linkedCandidate()?.return_at;
    if (hint) hint.textContent = scheduleHint(parseTW(e.target.value),trip);
  }
});
document.addEventListener("change", ({target:t})=>{
  if (t.id==="monitor-route") { monitor.route = t.value; monitor.link = false; }
  if (t.id==="monitor-scene") monitor.scene = t.value;
  if (t.id==="monitor-scene" || t.id==="monitor-route") {
    monitor.customEnd = false;
    monitor.endInput = "";
  }
  if (t.id==="monitor-duration") monitor.customEnd = t.value==="custom";
  if (t.id==="monitor-end" && !monitor.session) monitor.endInput = t.value;
  if (t.id==="monitor-speed") monitor.speed = Number(t.value);
  if (t.id==="metric") monitor.metric = t.value;
  if (["monitor-route","monitor-scene","monitor-duration","metric"].includes(t.id)) render();
});
document.addEventListener("click", e=>{
  const sayText = e.target.closest("[data-say]")?.dataset.say;
  if (sayText && chat.mode==="form") {
    const option = ROUTES.find(([,name])=>name===sayText);
    if (!option || state.loading) return;
    const route = document.querySelector("#route_id");
    route.value = option[0];
    return route.dispatchEvent(new Event("change", {bubbles:true}));
  }
  if (sayText) return sendChat(sayText);
  const action = e.target.closest("[data-agent]")?.dataset.agent;
  if (!action) return;
  if (action==="chat" || action==="form") {
    if (action==="form" && e.target.closest("#result")) {
      const alreadyEditing = chat.mode==="form";
      switchPlanMode("form");
      const field = document.getElementById(chat.question?.slot || "route_id");
      field?.focus({preventScroll:!alreadyEditing && window.innerWidth>980});
      return;
    }
    return switchPlanMode(action);
  }
  if (action==="date") return sendChat(document.querySelector("#chat-date").value);
  if (action==="show-result") return document.querySelector("#result").scrollIntoView();
  if (action==="check-gear") {
    switchPlanMode("form");
    const toggle = document.querySelector("#gear_known");
    if (!toggle.checked) toggle.click();
    document.querySelector("#gear-heading").scrollIntoView({block:"start"});
    return toggle.focus({preventScroll:true});
  }
  if (action==="monitor") {
    discardPreview();
    if (chat.mode==="form") {
      scrape();
      if (JSON.stringify(payload())!==JSON.stringify(chat.formResult)) {
        state.error = "條件已變動，請先重新計算。";
        return render();
      }
    }
    monitor.route = state.brief.route_id || "yushan_main";
    monitor.link = !!state.result?.candidates?.length;
    monitor.scene = "live";
    monitor.customEnd = false;
    monitor.endInput = "";
    return go("monitor");
  }
  if (action==="schedule") return editSchedule();
  if (["start","pause","resume","ack","stop"].includes(action)) return controlMonitor(action);
  if (action==="accept") {
    setBrief(chat.preview);
    chat.formResult = payload();
    chat.question = state.result.clarifying_question;
    chat.preview = chat.original = null;
    state.transcript.push({role:"agent",text:chat.question?.text || "已套用試算條件。"});
  } else {
    discardPreview();
    if (action==="reset") {
      state.brief = blankBrief();
      state.result = chat.question = null;
      state.transcript = [];
      chat.draft = state.error = "";
    }
  }
  render();
});
