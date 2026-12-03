/* Included only in the live version of the report. */
Object.assign(labels, {
  live:["LIVE","LIVE"], judging:["判定中","Judging"], complete:["完了","Complete"], interrupted:["中断","Interrupted"],
  preparation:["準備","Preparation"], elapsed:["経過時間","Elapsed"], lastUpdate:["最終更新","Last update"],
  reconnecting:["接続が切れました。再接続しています。","Connection lost. Reconnecting…"],
  autoScroll:["議事録を自動スクロール","Auto-scroll transcript"], progress:["フェーズの進捗","Phase progress"],
  judgesProgress:["確定した判定","Ballots recorded"], judgesStarted:["開始した審判","Judges started"],
  openReport:["完成レポートを開く","Open completed report"]
});
let live = data.live.state;
let stream = data.live.stream;
let cursor = 0;
let initialSync = true;
let lastSync = null;
let disconnected = false;
let failures = 0;
let follow = false;

function buildStatus() {
  const box = document.getElementById("live-status");
  const steps = Array.from({length:data.phaseLabels.length}, (_,i) => {
    const n = i + 1;
    return `<li data-phase="${n}" title="${h(phaseName(n))}">${n}</li>`;
  }).join("");
  box.innerHTML = `<div class="live-row"><span id="live-badge" class="pill" role="status"></span>
    <strong id="live-phase"></strong><label class="live-follow"><input type="checkbox" id="live-follow"> ${msg("autoScroll")}</label></div>
    <ol class="live-steps" aria-label="${msg("progress")}">${steps}</ol>
    <div class="live-row meta"><span id="live-elapsed"></span><span id="live-updated"></span><span id="live-judges"></span>
    <a id="live-report" href="report.html" hidden>${msg("openReport")}</a></div>
    <p id="live-connection" role="status" hidden>${msg("reconnecting")}</p>`;
  document.getElementById("live-follow").checked = follow;
  updateStatus();
}

function setLabel(id,value) {
  const node = document.getElementById(id);
  if (node.textContent !== value) node.textContent = value;
}

function clockStatus() {
  const start = Date.parse(live.startedAt);
  const end = live.status === "complete" ? Date.parse(live.completedAt) : Date.now();
  const elapsed = Math.max(0, Math.floor((end-start)/1000));
  const duration = Number.isFinite(elapsed) ? [Math.floor(elapsed/3600), Math.floor(elapsed/60)%60, elapsed%60]
    .map(n => String(n).padStart(2,"0")).join(":") : "—";
  setLabel("live-elapsed", `${t("elapsed")} · ${duration}`);
}

function updateStatus() {
  const badge = document.getElementById("live-badge");
  badge.dataset.status = live.status;
  setLabel("live-badge",t(live.status));
  setLabel("live-phase", live.phase === 0 ? t("preparation") : live.phase === data.phaseLabels.length + 1
    ? t(live.status === "complete" ? "decision" : "judging") : `${live.phase} · ${phaseName(live.phase)}`);
  for (const step of document.querySelectorAll(".live-steps li")) {
    const number = Number(step.dataset.phase);
    const done = number <= live.completedPhases;
    const current = number === live.phase && !done;
    if (step.dataset.done !== String(done)) step.dataset.done = String(done);
    if (current && !step.hasAttribute("aria-current")) step.setAttribute("aria-current","step");
    if (!current && step.hasAttribute("aria-current")) step.removeAttribute("aria-current");
    const text = done ? `✓ ${number}` : String(number);
    if (step.textContent !== text) step.textContent = text;
  }
  const time = Date.parse(live.lastEventAt ?? lastSync);
  setLabel("live-updated", `${t("lastUpdate")} · ${Number.isFinite(time) ? new Date(time).toLocaleTimeString(state.lang) : "—"}`);
  setLabel("live-judges", live.phase === data.phaseLabels.length + 1
    ? `${t("judgesProgress")} · ${live.judged}/${live.judgeCount}　${t("judgesStarted")} · ${live.startedJudges}/${live.judgeCount}` : "");
  document.getElementById("live-connection").hidden = !disconnected;
  document.getElementById("live-report").hidden = !data.live.reportAvailable || live.status !== "complete";
  clockStatus();
}

function domKey(node) {
  return node.nodeType === Node.ELEMENT_NODE && (node.id || node.dataset.remember) || null;
}
function sameKind(left,right) {
  return left.nodeType === right.nodeType && left.nodeName === right.nodeName;
}
function patchNode(current,fresh) {
  if (current.isEqualNode(fresh)) return;
  if (current.nodeType !== Node.ELEMENT_NODE) {
    current.nodeValue = fresh.nodeValue;
    return;
  }
  // These attributes belong to the viewer, not to the render template.
  const local = new Set(["open","hidden","data-current"]);
  for (const {name} of [...current.attributes]) {
    if (!local.has(name) && !fresh.hasAttribute(name)) current.removeAttribute(name);
  }
  for (const {name,value} of fresh.attributes) {
    if (!local.has(name) && current.getAttribute(name) !== value) current.setAttribute(name,value);
  }
  patchChildren(current,fresh);
}
function patchChildren(parent,fresh) {
  const original = [...parent.childNodes];
  const keyed = new Map(original.filter(domKey).map(node => [domKey(node),node]));
  const reusable = original.filter(node => !domKey(node));
  const kept = new Set();
  let caret = parent.firstChild;
  for (const incoming of [...fresh.childNodes]) {
    const key = domKey(incoming);
    let current = key ? keyed.get(key) : reusable.find(node => !kept.has(node) && sameKind(node,incoming));
    if (current && !sameKind(current,incoming)) current = null;
    if (current) {
      if (current !== caret) parent.insertBefore(current,caret);
      patchNode(current,incoming);
    } else {
      current = parent.insertBefore(incoming.cloneNode(true),caret);
    }
    kept.add(current);
    caret = current.nextSibling;
  }
  for (const child of original) if (!kept.has(child)) child.remove();
}

function updateViews(newSpeeches,reset) {
  const scroll = window.scrollY;
  indexRecords();
  const views = {overview, clash, flow, evidence, transcript};
  for (const [tab,render] of Object.entries(views)) {
    const markup = document.createElement("template");
    markup.innerHTML = render();
    patchChildren(document.getElementById("panel-"+tab),markup.content);
  }
  filterInputs();
  flowMode(state.mode);
  if (reset) {
    navigate(); // A direct link may target a record that only arrived on the first fetch.
  } else if (follow && state.tab === "transcript") {
    const latest = [...newSpeeches].reverse().map(e => document.getElementById(e.id)).find(e => e && !e.hidden);
    if (latest) latest.scrollIntoView({block:"end"});
    else window.scrollTo(0,scroll);
  } else {
    window.scrollTo(0,scroll);
  }
}

async function poll() {
  try {
    const query = new URLSearchParams({after:String(cursor), stream:initialSync ? "" : stream});
    const response = await fetch("events?"+query,{cache:"no-store",signal:AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error("HTTP "+response.status);
    const incoming = await response.json();
    const reset = incoming.reset || stream !== incoming.stream;
    const fresh = new Map((reset ? [] : list(data.events)).map(event => [event.id,event]));
    const added = [];
    for (const update of incoming.updates) {
      if (update.speech && !fresh.has(update.speech.id)) {
        fresh.set(update.speech.id,update.speech);
        added.push(update.speech);
      }
    }
    if (reset || added.length || incoming.winner !== data.winner ||
        incoming.updates.some(event => event.type === "AUDIO_DIGEST_GENERATED")) {
      data.events = [...fresh.values()];
      data.winner = incoming.winner;
      if (reset || incoming.updates.some(event => event.type === "AUDIO_DIGEST_GENERATED")) data.audio = incoming.audio;
      if (reset && incoming.header) {
        data.header = incoming.header;
        root.querySelector("h1").textContent = data.header.topic;
      }
      updateViews(added,reset);
    }
    live = incoming.state;
    stream = incoming.stream;
    cursor = incoming.cursor;
    initialSync = false;
    lastSync = new Date().toISOString();
    failures = 0;
    disconnected = false;
  } catch {
    failures++;
    disconnected = true;
  }
  updateStatus();
  const interval = data.live.interval;
  const delay = failures ? Math.max(interval,Math.min(10000,500 * 2 ** Math.min(failures,5))) : interval;
  setTimeout(poll,delay);
}

root.addEventListener("report-built",buildStatus);
root.addEventListener("change",event => {
  if (event.target.id === "live-follow") follow = event.target.checked;
});
buildStatus();
setInterval(clockStatus,1000);
poll();
