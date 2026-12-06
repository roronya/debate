"use strict";

const data = JSON.parse(document.getElementById("report-data").textContent);
const root = document.getElementById("report");
const tabs = ["overview", "clash", "flow", "evidence", "transcript"];
const phases = data.phaseLabels.length === 8 ? ["Affirmative case", "Negative questions", "Negative case", "Affirmative questions",
  "Negative first rebuttal", "Affirmative first rebuttal", "Negative second rebuttal", "Affirmative second rebuttal"] : ["Affirmative case", "Negative questions", "Negative attack", "Negative case",
  "Affirmative questions", "Affirmative attack", "Affirmative defense", "Negative defense",
  "Affirmative summary", "Negative summary"];
const labels = {
  judgeTasks:["検討課題","Review assignments"], judgeFocus:["重点論点","Focus arguments"],
  opposingArgument:["反対側の最も強い論拠","Strongest argument for the other side"],
  flipCondition:["判定が変わり得る条件","What could change the verdict"],
  rebuttal:["反駁","Rebuttal"], ruling:["裁定","Ruling"], criterion:["比較基準","Weighing criterion"],
  passage:["該当箇所","Passage"], rule:["適用規則","Rule"],
  both:["両側","Both sides"], basisSource:["提示者","Presented by"],
  overview:["概要","Overview"], clash:["争点","Clash"], flow:["フロー","Flow"], evidence:["証拠","Evidence"],
  transcript:["議事録","Transcript"], report:["ディベートレポート","Debate report"], topicMissing:["論題の記録なし","Motion unavailable"],
  translatedExcerpt:["引用の英訳","Translated excerpt"],
  translationMissing:["英訳なし","English translation unavailable"],
  translationNotice:["一部の英訳がありません。原文は日本語表示で確認できます。","Some English translations are unavailable. Switch to Japanese to read the original text."],
  language:["表示言語","Display language"], affirmative:["肯定側","Affirmative"], negative:["否定側","Negative"],
  assessment:["総評","Overall assessment"], reflection:["試合後の振り返り","Post-debate review"],
  affirmativeAdvice:["肯定側への助言","Advice for the affirmative"], negativeAdvice:["否定側への助言","Advice for the negative"],
  topicAdvice:["論題提出者への助言","Advice for the motion setter"], skillReview:["ディベートスキルの振り返り","Debate skill review"],
  judge:["ジャッジ","Judge"], decision:["競技判定","Debate verdict"], pending:["判定未確定","Verdict pending"],
  wins:["の勝利"," wins"], votes:["得票","Votes"], plan:["肯定側の具体的プラン","Affirmative plan"],
  definition:["対象と定義","Scope and definition"], implementation:["実施方法","Implementation"],
  conditions:["条件","Conditions"], issues:["論点の成立状況","Issue findings"], merit:["メリット","Benefit"],
  drawback:["デメリット","Drawback"], concerns:["要確認の証拠","Evidence to review"],
  concernRule:["未検証・誤引用、明示された懸念、証拠への反駁のいずれかがある資料を1件ずつ数えます。","Counts each source once when it is unverified, misquoted, explicitly flagged, or challenged."],
  decisive:["勝敗を分けた論点","Decisive arguments"], judgments:["ジャッジの判定理由","Judges’ reasons"],
  noFinding:["判断の記録なし","No finding recorded"],
  affirmativeEdge:["肯定側が優勢","Affirmative edge"], negativeEdge:["否定側が優勢","Negative edge"],
  dividedClash:["評価が分かれた","Judges divided"], unresolvedClash:["決着なし","Unresolved"],
  judgmentExcerpts:["確定票の記述では","The ballots record"],
  planClashes:["プランへの反駁","Plan challenges"],
  openFlow:["該当する攻防をフローで見る","Open the exchange in Flow"],
  noRebuttal:["対応する反駁の記録なし","No linked rebuttal recorded"],
  openingPoints:["立論の要素ごとの争点","Clashes by element of the case"],
  planEvaluation:["プランへの反論についての判定理由","Judges’ findings on plan challenges"],
  differences:["ジャッジ間の見解の相違","Differences between judges"],
  splitVotes:["投票先が分かれました。各ジャッジの比較衡量を参照できます。","The vote was split. Each judge’s weighing is shown."],
  agreed:["記録された投票先と立証状況は一致しています。各ジャッジの評価理由は下に表示します。","Recorded votes and findings agree. Individual reasons are available below."],
  warning:["一部の記録が欠けています。取得できた内容を表示しています。","Some records are missing. Available material is shown."],
  none:["記録なし","No record"], noneFound:["一致する発言はありません。","No matching speeches."],
  reference:["参照","Reference"], original:["元の発言","Original speech"], related:["関連する論証と発言","Related arguments and speeches"],
  challenge:["証拠への反駁","Evidence challenges"], evidenceJudgment:["ジャッジの信頼性評価","Judges’ evidence assessments"],
  source:["原典を開く","Open original source"], author:["著者","Author"], publisher:["発行主体","Publisher"], published_at:["発行日","Published"],
  retrieved_at:["取得日","Retrieved"], location:["引用箇所","Location"], context:["前後の文脈","Context"],
  review:["懸念あり","Concern"], contradict:["原文と不一致・誤引用","Mismatch / misquotation"],
  unverified:["未検証","Unverified"], verified:["原文照合済み","Source checked"], unrated:["評価記録なし","No assessment recorded"],
  established:["成立","Established"], partial:["部分成立","Partly established"], failed:["不成立","Not established"],
  opening:["立論","Case"], qa:["質疑応答","Cross-examination"], question:["質問","Question"], answer:["回答","Answer"],
  stop:["質疑終了","Cross-examination ended"], attack:["攻撃","Attack"], defense:["防御","Defense"], summary:["総括","Summary"],
  vote:["判定発言","Ballot"], warrant:["理由付け","Warrant"], claim:["主張","Claim"], data:["根拠","Grounds"],
  general_knowledge:["一般知識","General knowledge"], assumption:["仮定","Assumption"], inference:["推論","Inference"],
  logical_refutation:["論理的反駁","Logical refutation"], counter_evidence:["反証","Counter-evidence"],
  source_credibility:["出典の信頼性","Source credibility"], methodological_flaw:["方法上の問題","Methodological flaw"],
  misrepresentation:["引用・解釈の誤り","Misrepresentation"], insufficient_evidence:["証拠不足","Insufficient evidence"], turnaround:["反転","Turnaround"],
  inherency:["内因性","Inherency"], significance:["深刻性","Significance"], solvency:["問題解決性","Solvency"],
  uniqueness:["固有性","Uniqueness"], link:["発生過程","Link"], impact:["深刻性","Impact"],
  authenticity:["真正性","Authenticity"], authority:["専門性","Authority"], methodology:["方法論","Methodology"], recency:["鮮度","Recency"],
  independence:["独立性","Independence"], relevance:["関連性","Relevance"], fidelity:["忠実性","Fidelity"], sufficiency:["十分性","Sufficiency"],
  corroboration:["裏付け","Corroboration"], reason:["立証理由","Reason"], weighing:["比較衡量","Weighing"], magnitude:["影響の大きさ","Magnitude"],
  likelihood:["発生可能性","Likelihood"], timeframe:["時間軸","Time frame"], evidenceFinding:["証拠評価","Evidence evaluation"],
  clashFinding:["攻防の評価","Assessment of clash"], uncertainty:["残る不確実性","Uncertainties"], checks:["検証先と記録","Verification records"],
  effect:["判定への影響","Effect on verdict"], vertical:["縦型フロー","Vertical flow"], horizontal:["横型フローシート","Horizontal flowsheet"],
  matrixHint:["表は横にスクロールできます。","Scroll sideways to read all phases."],
  phase:["フェーズ","Phase"], speaker:["発言者","Speaker"], search:["キーワードまたは発言ID","Keyword or speech ID"], all:["すべて","All"],
  displayed:["件表示","shown"], structured:["構造化された論証","Structured arguments"],
  noText:["本文の記録なし","Speech text unavailable"], generalSummary:["論点IDのない総括","Summary without linked issue IDs"]
};
const symbols = {
  established:["✓","good"], partial:["◐","caution"], failed:["×","bad"], unverified:["?","caution"],
  verified:["✓","good"], contradict:["!","bad"], unrated:["–",""], review:["!","caution"]
};
const points = {
  affirmative:["inherency","significance","solvency"],
  negative:["uniqueness","link","impact"]
};
const links = {issues:new Map(), nodes:new Map(), evidence:new Map(), speeches:new Map(), votes:new Map()};
const state = {lang:data.language === "en" ? "en" : "ja", tab:"overview", mode:"vertical", phase:"", speaker:"", query:"", expanded:new Map(), scroll:new Map()};
const obj = value => value && typeof value === "object" && !Array.isArray(value) ? value : {};
const list = value => Array.isArray(value) ? value : [];
const str = value => typeof value === "string" ? value : "";
const h = value => (["string","number","boolean"].includes(typeof value) ? String(value) : "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const t = key => labels[str(key)]?.[state.lang === "en" ? 1 : 0] ?? str(key);
const msg = key => h(t(key));
const translations = obj(data.translations);
const needsTranslation = value => state.lang === "en" && Object.hasOwn(translations,value);
const translate = value => needsTranslation(value) ? translations[value] ?? t("translationMissing") : value;
const copy = value => h(translate(value));
const sideClass = side => side === "affirmative" ? "aff" : side === "negative" ? "neg" : "";
const pct = n => new Intl.NumberFormat(state.lang, {style:"percent",maximumFractionDigits:1}).format(n);
const nums = n => new Intl.NumberFormat(state.lang).format(n);
const block = (value, css="text") => str(value) ? `<p class="${css}">${copy(value)}</p>` : "";
const empty = (key="none") => `<p class="muted">${msg(key)}</p>`;
const status = key => {
  const label = Object.hasOwn(symbols,str(key)) ? key : "unrated";
  const [icon, color] = symbols[label];
  return `<span class="pill ${color}"><span aria-hidden="true">${icon}</span>${msg(label)}</span>`;
};
const sidePill = side => `<span class="pill ${sideClass(side)}">${msg(side === "affirmative" || side === "negative" ? side : "judge")}</span>`;
const route = (tab, id="") => `#${tab}${id ? "/" + encodeURIComponent(id) : ""}`;
const anchor = (tab, id, label=id) => `<a href="${h(route(tab, id))}">${h(label)}</a>`;
const items = (values, render) => values.length ? `<ul>${values.map(value => `<li>${render(value)}</li>`).join("")}</ul>` : "";
const speechLink = event => event ? anchor("transcript", event.id, `${t("original")} · ${event.id}`) : "";
const evidenceLinks = ids => ids.length ? `<div class="chips">${ids.map(id => anchor("evidence", id)).join("")}</div>` : "";
const meta = value => `<p class="meta">${h(value)}</p>`;
const panel = (id, body) => `<section role="tabpanel" id="panel-${id}" aria-labelledby="tab-${id}" hidden>${body}</section>`;

function phaseName(number) {
  if (!Number.isInteger(number)) return t("none");
  if (number === data.phaseLabels.length + 1) return t("vote");
  return state.lang === "en" ? (phases[number - 1] ?? t("none")) : (list(data.phaseLabels)[number - 1] ?? t("none"));
}

function safeUrl(value) {
  if (typeof value !== "string" || !/^https?:\/\//i.test(value)) return "";
  try {
    const url = new URL(value);
    return url.username || url.password ? "" : url.href;
  } catch {
    return "";
  }
}

function sourceLink(value, label) {
  const url = safeUrl(value);
  return url ? `<a href="${h(url)}" target="_blank" rel="noopener noreferrer">${h(label)}</a>` : "";
}

function relatedIds(payload) {
  return [str(payload.target_id), ...list(payload.targets), ...list(payload.references)].filter(x => str(x));
}

function groundIds(record) {
  return list(obj(record).grounds).flatMap(g => list(obj(g).evidence_ids)).filter(id => str(id));
}

function putEvidence(id, record={}) {
  if (!str(id)) return;
  const previous = links.evidence.get(id) ?? {id};
  links.evidence.set(id, {...previous, ...record});
}

const answerId = event => event.kind === "answer" ? `Q-${event.phase}-${event.payload.exchange}` : "";
let publicEvents, plan, votes, qs, summaries;
function indexRecords() {
  for (const index of Object.values(links)) index.clear();
  publicEvents = list(data.events).map(e => ({...obj(e), actor:str(e?.actor), payload:obj(e?.payload)}));
  plan = {};
  for (const event of publicEvents) {
    const p = event.payload;
    links.speeches.set(event.id, event);
    const qaId = answerId(event);
    if (qaId) links.speeches.set(qaId, event);
    for (const raw of list(p.evidence)) {
      const item = obj(raw);
      putEvidence(item.id, {...item, actor:event.actor, phase:event.phase, speech:event.id});
    }
    if (event.kind === "vote" && str(event.actor)) links.votes.set(event.actor, {record:p, event});
    if (event.kind !== "opening") continue;
    if (p.plan && typeof p.plan === "object") {
      plan = obj(p.plan);
      links.issues.set("PLAN", {id:"PLAN", label:"", side:event.actor, points:{}, origin:event});
      links.nodes.set("PLAN", {id:"PLAN", issue:"PLAN", root:"PLAN", side:event.actor, event, kind:"opening", grounds:[]});
    }
    for (const raw of list(p.issues)) {
      const issue = obj(raw);
      if (!str(issue.id)) continue;
      const entries = obj(issue.points);
      links.issues.set(issue.id, {...issue, points:entries, side:event.actor, origin:event});
      for (const key of Object.hasOwn(points,event.actor) ? points[event.actor] : Object.keys(entries)) {
        if (!(key in entries)) continue;
        const id = `${issue.id}.${key}`;
        links.nodes.set(id, {...obj(entries[key]), id, issue:issue.id, root:id, side:event.actor, event, kind:"opening", key});
      }
    }
  }

  for (const event of publicEvents) {
    for (const raw of list(event.payload.rebuttals)) {
      const rebuttal = obj(raw);
      if (!str(rebuttal.id)) continue;
      const target = links.nodes.get(rebuttal.target_id);
      links.nodes.set(rebuttal.id, {...rebuttal, issue:target?.issue ?? "", root:target?.root, event, side:event.actor, kind:event.kind});
    }
  }
  for (const item of list(data.backupEvidence).map(obj)) {
    if (str(item.id) && !links.evidence.has(item.id)) {
      putEvidence(item.id, {...item, actor:item.submitted_by, phase:item.submitted_at_phase});
    }
  }
  votes = [...links.votes].sort(([a],[b]) => a.localeCompare(b, undefined, {numeric:true}));
  for (const node of links.nodes.values()) {
    for (const id of [...groundIds(node), node.target_evidence_id]) putEvidence(id);
  }
  for (const event of publicEvents) {
    for (const id of relatedIds(event.payload).filter(x => /^E-\d+$/.test(x))) putEvidence(id);
  }
  for (const [,vote] of votes) for (const id of Object.keys(obj(vote.record.assessments))) putEvidence(id);
  qs = publicEvents.filter(e => e.kind === "question").map(q => ({q, a:publicEvents.find(a =>
    a.kind === "answer" && a.phase === q.phase && a.payload.exchange === q.payload.exchange)}));
  summaries = publicEvents.filter(e => e.kind === "summary");
}


function reference(id) {
  if (links.votes.has(id)) return anchor("overview", `judge-${id}`, id);
  if (links.evidence.has(id)) return anchor("evidence", id);
  if (links.nodes.has(id) || links.issues.has(id)) return anchor("flow", id);
  const speech = links.speeches.get(id);
  if (speech) return anchor("transcript", speech.id, id);
  return h(id);
}

function referencedParagraphs(paragraphs) {
  return list(paragraphs).filter(str).map(paragraph => {
    const linkedText = translate(paragraph).split(/(\b(?:PLAN|Q-\d+-\d+|[ERS]-\d+|J\d+|[AN]-\d+(?:\.(?:inherency|significance|solvency|uniqueness|link|impact))?)\b)/)
      .map((part, index) => index % 2 ? reference(part) : h(part)).join("");
    return `<p>${linkedText}</p>`;
  }).join("");
}

function postDebateReview(summary) {
  const reflection = obj(obj(summary.reflection)[state.lang]);
  const groups = [["affirmative", "affirmativeAdvice"], ["negative", "negativeAdvice"],
    ["topic", "topicAdvice"], ["skill", "skillReview"]];
  const sections = groups.map(([key, label]) => {
    const paragraphs = referencedParagraphs(reflection[key]);
    return paragraphs ? `<h3>${msg(label)}</h3>${paragraphs}` : "";
  }).join("");
  return sections ? `<section class="card"><h2>${msg("reflection")}</h2>${sections}</section>` : "";
}

function mentionedIds(payload) {
  const pattern = /\b(?:PLAN|E-\d+|R-\d+|[AN]-\d+(?:\.(?:inherency|significance|solvency|uniqueness|link|impact))?)\b/g;
  return (str(payload.text).match(pattern) ?? []).filter(id =>
    links.evidence.has(id) || links.nodes.has(id) || links.issues.has(id));
}

function issueLabel(issue) { return issue.id === "PLAN" ? t("plan") : translate(str(issue.label)) || issue.id; }
const argumentsFor = issue => [...links.nodes.values()].filter(node => node.issue === issue.id && node.id !== "PLAN");
const evidencesFor = issue => [...new Set(argumentsFor(issue).flatMap(node => [...groundIds(node), str(node.target_evidence_id)].filter(Boolean)))];
function rootIssues(ids) {
  return new Set(ids.flatMap(id => {
    if (links.issues.has(id)) return [id];
    if (links.nodes.has(id)) return [links.nodes.get(id).issue];
    if (links.evidence.has(id)) return [...links.nodes.values()].filter(n =>
      groundIds(n).includes(id) || n.target_evidence_id === id).map(n => n.issue);
    return [];
  }));
}

function qaFor(issue) { return qs.filter(({q}) => rootIssues(relatedIds(q.payload)).has(issue.id)); }
function summariesFor(issue) { return summaries.filter(e => rootIssues(relatedIds(e.payload)).has(issue.id)); }
const credibility = new Set(["source_credibility","misrepresentation","methodological_flaw","insufficient_evidence"]);
const explicitConcern = /懸念がある|懸念が残|懸念あり|重大な限界|利益相反がある|選択バイアスが|raises? (?:a |serious )?concerns?|(?:has|shows) a conflict of interest|serious limitation/i;
function assessments(id) {
  return votes.flatMap(([judge, vote]) => {
    const finding = obj(obj(vote.record.assessments)[id]);
    return Object.keys(finding).length ? [{judge, vote, finding}] : [];
  });
}
function challenges(id) {
  return [...links.nodes.values()].filter(node => node.target_evidence_id === id);
}
function concern(id) {
  const notes = assessments(id);
  const review = challenges(id).some(node => credibility.has(node.attack_type)) || notes.some(({finding}) =>
    [finding.effect, ...Object.values(obj(finding.axes))].some(x => explicitConcern.test(str(x))));
  return {review, check:review || notes.some(({finding}) => ["unverified","contradicted"].includes(finding.status))};
}
function evidenceStatus(value) { return status(value === "contradicted" ? "contradict" : value); }

function fields(rows) {
  return `<dl>${rows.filter(([,value]) => str(value)).map(([key,value]) => `<dt>${msg(key)}</dt><dd>${copy(value)}</dd>`).join("")}</dl>`;
}
function details(key, title, body, open=false, extra="") {
  return `<details class="card ${extra}" data-remember="${h(key)}"${state.expanded.get(key) ?? open ? " open" : ""}><summary>${title}</summary>${body}</details>`;
}

function nodeLink(node) { return anchor("flow", node.id); }
function planText() { return fields([["definition",plan.definition],["implementation",plan.implementation]]); }
function argument(node, target=false) {
  const grounds = list(node.grounds);
  const targetLink = node.target_id ? `<div class="meta">↳ ${reference(node.target_id)} · ${msg(node.attack_type)} · ${msg(node.target_type)}</div>` : "";
  const reasoning = fields([["warrant",node.warrant]]) +
    items(grounds, g => `${msg(obj(g).type ?? "data")} · ${copy(obj(g).content)} ${list(obj(g).evidence_ids).map(reference).join(" ")}`);
  const body = node.id === "PLAN" ? planText() : block(node.claim) + reasoning;
  return `<article class="argument" data-side="${h(node.side)}"${target ? ` id="${h(node.id)}" tabindex="-1"` : ""}>
    <div class="meta">${node.key ? `${msg(node.key)} · ` : ""}${h(node.id)} · ${target ? h(phaseName(node.event.phase)) + " · " : ""}${speechLink(node.event)}</div>
    ${targetLink}${body}${node.target_evidence_id ? evidenceLinks([node.target_evidence_id]) : ""}</article>`;
}
function findingDetails(finding) {
  return fields([["reason",finding.reason],["evidenceFinding",finding.evidence],["clashFinding",finding.clash],
    ["magnitude",finding.magnitude],["likelihood",finding.likelihood],["timeframe",finding.timeframe],["weighing",finding.weighing]])
    + items(Object.entries(obj(finding.points)), ([point, value]) => `${msg(point)} ${status(obj(value).status)} ${copy(obj(value).reason)}`);
}
function issueFindings(issue, prefix) {
  return votes.length ? votes.map(([id,v]) => {
    const finding = obj(obj(v.record.issues)[issue.id]);
    return details(`${prefix}-${issue.id}-${id}`, `${h(id)} ${status(finding.status)}`,
      (Object.keys(finding).length ? findingDetails(finding) : empty()) + speechLink(v.event));
  }).join("") : empty();
}
function planFindings(prefix) {
  return votes.map(([id, vote]) => {
    const findings = Object.entries(obj(vote.record.plan_evaluation));
    if (!findings.length) return "";
    const entries = findings.map(([attack, finding]) => `<section class="subcard">
      <div>${reference(attack)} ${status(finding.status)}</div>
      ${fields([["reason",finding.reason],["effect",finding.effect]])}</section>`).join("");
    return details(`${prefix}-PLAN-${id}`, `${msg("judge")} ${h(id)}`, entries + speechLink(vote.event));
  }).join("");
}
function wholeJudge(id, vote) {
  const p = vote.record;
  const reason = (block(p.comparison) || empty()) + basisView(p.weighing_basis) + reviewView(p.review);
  const extra = `<p class="meta">${msg("decisive")} · ${list(p.decisive_ids).map(reference).join(" ") || msg("none")}</p>
    <p class="meta">${msg("uncertainty")}</p>${items(list(p.uncertainties), copy) || empty()}`;
  return `<article id="judge-${h(id)}" tabindex="-1">${details(`judge-${id}`,
    `${msg("judge")} ${h(id)} ${sidePill(p.winner)}`, reason + extra + speechLink(vote.event), votes.length === 1)}</article>`;
}

function overview() {
  const size = votes.filter(([,v]) => ["affirmative","negative"].includes(v.record.winner)).length;
  const aff = votes.filter(([,v]) => v.record.winner === "affirmative").length;
  const neg = size - aff;
  const sources = [...links.evidence.values()].filter(item => str(obj(item.source).title) || str(item.excerpt));
  const concernCount = sources.filter(item => concern(item.id).check).length;
  const title = ["affirmative","negative"].includes(data.winner) ? h(t(data.winner) + t("wins")) : msg("pending");
  const count = (n, side) => `<span class="pill ${sideClass(side)}">${msg(side)} · ${nums(n)}${size ? ` · ${pct(n/size)}` : ""}</span>`;
  const bar = size ? `<div class="vote-bar" aria-hidden="true"><span style="width:${100*aff/size}%"></span><span style="width:${100*neg/size}%"></span></div>` : "";
  const summaryCards = `<div class="metrics">
    <article class="card"><h2>${msg("decision")}</h2><p class="metric">${title}</p>${bar}${count(aff,"affirmative")}${count(neg,"negative")}</article>
    <article class="card"><h2>${msg("evidence")}</h2><p class="metric">${nums(sources.length)}</p>
    <p>${anchor("evidence", "", t("concerns"))} · ${nums(concernCount)}</p>
    <p class="meta">${msg("concernRule")}</p></article></div>`;
  const rows = [...links.issues.values()].filter(issue => issue.id !== "PLAN");
  const issueList = items(rows, issue => `${sidePill(issue.side)} ${anchor("clash", issue.id, issueLabel(issue))}
    <div class="chips">${votes.map(([id,v]) => `<span>${h(id)} ${status(obj(obj(v.record.issues)[issue.id]).status)}</span>`).join("")}</div>`);
  const differences = [];
  for (const issue of rows) {
    const results = votes.flatMap(([id,v]) => {
      const finding = obj(obj(v.record.issues)[issue.id]);
      if (!str(finding.status)) return [];
      return [[id, finding]];
    });
    if (new Set(results.map(([,f]) => f.status)).size > 1) {
      differences.push(`<article class="subcard"><h3>${anchor("clash",issue.id,issueLabel(issue))}</h3>
        ${items(results, ([id,f]) => `${h(id)} ${status(f.status)} ${copy(f.reason)}`)}</article>`);
    }
    for (const point of Object.keys(issue.points)) {
      const findings = results.flatMap(([id, f]) => str(obj(obj(f.points)[point]).status) ? [[id, obj(f.points[point])]] : []);
      if (new Set(findings.map(([,f]) => f.status)).size <= 1) continue;
      differences.push(`<article class="subcard"><h3>${anchor("flow",`${issue.id}.${point}`,`${issueLabel(issue)} · ${t(point)}`)}</h3>
        ${items(findings, ([id,f]) => `${h(id)} ${status(f.status)} ${copy(f.reason)}`)}</article>`);
    }
  }
  const disagreement = votes.length > 1 ? `<section class="card"><h2>${msg("differences")}</h2>
    ${aff && neg ? `<p>${msg("splitVotes")}</p>` : ""}
    ${differences.length || (aff && neg) ? differences.join("") : `<p>${msg("agreed")}</p>`}
    ${aff && neg ? `<div class="chips">${votes.map(([id,v]) => `${anchor("overview","judge-"+id,id)} ${sidePill(v.record.winner)}`).join(" ")}</div>` : ""}</section>` : "";
  const decisions = new Map();
  for (const [id,v] of votes) for (const ref of list(v.record.decisive_ids).filter(str)) {
    if (!decisions.has(ref)) decisions.set(ref, []);
    if (!decisions.get(ref).includes(id)) decisions.get(ref).push(id);
  }
  const decisiveList = items([...decisions].sort((a,b) => b[1].length-a[1].length), ([id,judges]) => {
    const finding = links.issues.get(id);
    return `${finding ? anchor("clash",id,issueLabel(finding)) : reference(id)} <span class="muted">· ${h(judges.join(", "))}</span>`;
  });
  const conditions = list(obj(data.header).conditions);
  const summary = obj(data.summary);
  const paragraphs = referencedParagraphs(summary[state.lang]);
  const assessment = paragraphs ? `<section class="card"><h2>${msg("assessment")}</h2>${paragraphs}</section>` : "";
  return `${summaryCards}${assessment}${postDebateReview(summary)}<section class="card"><h2>${msg("plan")}</h2>
    ${Object.keys(plan).length ? planText() + speechLink(links.nodes.get("PLAN")?.event) : empty()}
    ${conditions.length ? `<h3>${msg("conditions")}</h3>${items(conditions,copy)}` : ""}</section>
    <section class="card"><h2>${msg("issues")}</h2>${issueList || empty()}</section>
    <section class="card"><h2>${msg("decisive")}</h2>${decisiveList || empty()}</section>${disagreement}
    <section><h2>${msg("judgments")}</h2>${votes.map(([id,v]) => wholeJudge(id,v)).join("") || empty()}</section>`;
}
function clashJudgment(side, note, findingFor, fallback="") {
  const summary = str(note.summary).trim();
  const narrative = reason => (summary ? "" : fallback) +
    block([summary, reason].filter(Boolean).join(state.lang === "en" ? " " : ""));
  if (!votes.length) return empty("pending") + narrative("");
  const counts = {established:0, partial:0, failed:0, noFinding:0};
  const excerpts = new Map();
  for (const [, vote] of votes) {
    const finding = obj(findingFor(vote.record));
    const outcome = ["established","partial","failed"].includes(finding.status) ? finding.status : "noFinding";
    counts[outcome]++;
    if (outcome !== "noFinding" && !excerpts.has(outcome) && str(finding.reason).trim()) {
      excerpts.set(outcome, finding.reason);
    }
  }
  const opposingSide = side === "affirmative" ? "negative" : "affirmative";
  const leader = counts.established > votes.length / 2 ? side
    : counts.failed > votes.length / 2 ? opposingSide : "";
  const recorded = ["established","partial","failed"].filter(key => counts[key]);
  const outcome = leader ? leader + "Edge"
    : recorded.length > 1 ? "dividedClash"
    : recorded.length ? "unresolvedClash" : "noFinding";
  const breakdown = [...recorded, "noFinding"].filter(key => counts[key])
    .map(key => state.lang === "en" ? `${t(key)} (${nums(counts[key])})` : `${t(key)} ${nums(counts[key])}名`);
  const reasons = recorded.filter(key => excerpts.has(key)).map(key => {
    const text = translate(excerpts.get(key));
    return state.lang === "en" ? `${t(key)} “${text}”` : `${t(key)}「${text}」`;
  });
  const reason = recorded.length ? str(note.judgment).trim() || (reasons.length
    ? t("judgmentExcerpts") + (state.lang === "en" ? ` ${reasons.join(", ")}.` : `${reasons.join("、")}。`) : "") : "";
  return `<div class="clash-outcome">
    <div class="chips"><strong class="pill ${sideClass(leader)}">${msg(outcome)}</strong>
    ${recorded.length ? `<span class="meta">${h(new Intl.ListFormat(state.lang).format(breakdown))}</span>` : ""}</div></div>${narrative(reason)}`;
}

function clash() {
  const summaries = obj(obj(data.clashSummary)[state.lang]);
  return [...links.issues.values()].map(issue => {
    const notes = obj(summaries[issue.id]);
    const records = argumentsFor(issue);
    const isPlan = issue.id === "PLAN";
    const attacks = records.filter(node => node.target_id === "PLAN");
    const issueFinding = vote => obj(obj(vote.issues)[issue.id]);
    const narrative = isPlan ? block(notes.summary) || planText() : clashJudgment(issue.side, notes, issueFinding);
    const elements = (isPlan ? attacks : flowPoints(issue)).map(node => {
      const key = isPlan ? node.id : node.key;
      const note = obj(obj(notes.points)[key]);
      const replies = records.filter(reply => reply.target_id === node.id);
      const digest = block(node.claim) +
        (replies.length ? items(replies, reply => `${sidePill(reply.side)} ${copy(reply.claim)}`) : empty("noRebuttal"));
      const exchange = isPlan ? clashJudgment(node.side, note, vote => obj(vote.plan_evaluation)[key], digest)
        : votes.length ? clashJudgment(issue.side, note, vote => obj(issueFinding(vote).points)[key], digest)
        : block(note.summary) || digest;
      const label = isPlan ? t("rebuttal") : t(key);
      return `<section class="clash-point">${str(note.title) ? meta(label) : ""}
        <h4>${h(str(note.title) || label)}</h4>${exchange}
        <p class="clash-flow">${anchor("flow",node.id,t("openFlow"))}</p></section>`;
    }).join("");
    const title = str(notes.title);
    const caseLabel = isPlan ? "" : `${t(issue.side)} · ${t(issue.side === "affirmative" ? "merit" : "drawback")}`;
    const evidence = evidenceLinks(evidencesFor(issue));
    return `<article class="card clash-card" id="clash-${h(issue.id)}" tabindex="-1">
      ${caseLabel ? meta(caseLabel) : ""}
      <h2>${h(title || issueLabel(issue))}</h2>
      ${narrative}
      ${elements ? `<section class="clash-section"><h3>${msg(isPlan ? "planClashes" : "openingPoints")}</h3>${elements}</section>` : ""}
      ${evidence ? `<section class="clash-section"><h3>${msg("evidence")}</h3>${evidence}</section>` : ""}
      <p class="clash-flow">${anchor("flow",issue.id,t("openFlow"))}</p></article>`;
  }).join("") || empty();
}
function exchangeView({q,a}) {
  return `<div class="exchange"><div class="meta">${msg("question")} ${h(q.payload.exchange)} · ${speechLink(q)}</div>
  ${block(q.payload.text) || empty("noText")}${a ? `<div class="meta">${msg("answer")} · ${speechLink(a)}</div>
  ${block(a.payload.text) || empty("noText")}` : empty()}</div>`;
}
function flowPoints(issue) {
  return issue.id === "PLAN" ? [links.nodes.get("PLAN")] : argumentsFor(issue).filter(n => n.kind === "opening");
}
function flowBranch(node, replies) {
  const children = replies.get(node.id) ?? [];
  return argument(node,node.id !== "PLAN") + (children.length
    ? `<ul class="flow-replies">${children.map(child => `<li>${flowBranch(child,replies)}</li>`).join("")}</ul>`
    : "");
}
function flowCard(issue, initiallyOpen) {
  const replies = new Map();
  for (const node of argumentsFor(issue)) {
    if (!node.target_id) continue;
    if (!replies.has(node.target_id)) replies.set(node.target_id, []);
    replies.get(node.target_id).push(node);
  }
  const points = flowPoints(issue).map(point => point.id === "PLAN"
    ? flowBranch(point,replies)
    : `<section class="step"><h3>${msg(point.key)}</h3>${flowBranch(point,replies)}</section>`).join("");
  const step = (key, content) => `<section class="step"><h3>${msg(key)}</h3>${content || empty()}</section>`;
  const findings = issue.id === "PLAN" ? planFindings("flow") : issueFindings(issue,"flow");
  const body = `<div class="timeline">${points}${step("qa",qaFor(issue).map(exchangeView).join(""))}
    ${step("summary",summariesFor(issue).map(e => details(`flow-${issue.id}-${e.id}`, sidePill(e.actor), block(e.payload.text) + speechLink(e))).join(""))}
    ${findings ? step(issue.id === "PLAN" ? "planEvaluation" : "judgments",findings) : ""}</div>`;
  return `<article id="${h(issue.id)}" tabindex="-1">${details("flow-"+issue.id,
    `${sidePill(issue.side)} ${h(issueLabel(issue))}`, body, initiallyOpen)}</article>`;
}
function matrix() {
  const cols = Array.from({length:data.phaseLabels.length}, (_,i) => i+1);
  const head = cols.map(p => `<th scope="col">${p} · ${h(phaseName(p))}</th>`).join("");
  const st = short => `<div class="subcard">${short}</div>`;
  const row = (heading, entries) => {
    const staged = new Map();
    for (const [phase, content] of entries) staged.set(phase, (staged.get(phase) ?? "") + content);
    return `<tr><th scope="row">${heading}</th>
      ${cols.map(p => `<td>${staged.get(p) ?? "—"}</td>`).join("")}</tr>`;
  };
  const rows = [...links.issues.values()].map(issue => {
    const records = argumentsFor(issue);
    const issueLink = anchor("flow",issue.id,issueLabel(issue));
    const dialogue = qaFor(issue).map(entry => [entry.q.phase,exchangeView(entry)]);
    const close = summariesFor(issue).map(event => [event.phase,st(speechLink(event)+block(event.payload.text))]);
    const pointRows = flowPoints(issue).map(point => {
      const isPlan = point.id === "PLAN";
      const entries = records.filter(node => node.root === point.id).map(node => [
        node.event.phase,
        st(reference(node.id) + (node.target_id ? ` → ${reference(node.target_id)}` : "") + block(node.claim))
      ]);
      if (isPlan) entries.unshift([point.event.phase,st(speechLink(point.event))], ...dialogue, ...close);
      const heading = isPlan ? issueLink : `${issueLink}<br>${anchor("flow",point.id,t(point.key))}`;
      return row(heading, entries);
    }).join("");
    const related = [...dialogue, ...close];
    return pointRows + (issue.id !== "PLAN" && related.length ? row(issueLink, related) : "");
  }).join("");
  return rows ? `<p class="meta">${msg("matrixHint")}</p><div class="scroll" tabindex="0"><table><thead><tr>
    <th scope="col">${msg("issues")}</th>${head}</tr></thead><tbody>${rows}</tbody></table></div>` : empty();
}
function flow() {
  const orphans = [...links.nodes.values()].filter(node => !links.issues.has(node.issue));
  const unrelated = summaries.filter(e => !rootIssues(relatedIds(e.payload)).size);
  const issueList = [...links.issues.values()];
  const first = issueList.find(issue => issue.id !== "PLAN") ?? issueList[0];
  return `<div class="filters"><label>${msg("flow")} <select id="flow-mode"><option value="vertical">${msg("vertical")}</option>
    <option value="horizontal">${msg("horizontal")}</option></select></label></div>
    <div id="vertical">${issueList.map(issue => flowCard(issue,issue === first)).join("") || empty()}
    ${orphans.map(n => argument(n,true)).join("")}
    ${unrelated.length ? `<h3>${msg("generalSummary")}</h3>${items(unrelated,speechLink)}` : ""}</div>
    <div id="horizontal" hidden>${matrix()}</div>`;
}
function evidenceCard(id, item) {
  const source = obj(item.source);
  const found = assessments(id);
  const flagged = concern(id).review;
  const related = [...links.nodes.values()].filter(node => groundIds(node).includes(id));
  const usedIn = publicEvents.filter(e => [...relatedIds(e.payload), ...mentionedIds(e.payload)].includes(id));
  const targeted = challenges(id);
  const showTitle = `${h(id)} · ${copy(str(source.title) || t("none"))}`;
  const badges = [...new Set(found.map(({finding}) => finding.status))].map(evidenceStatus).join("") || status("unrated");
  const body = `<div class="chips">${item.actor ? sidePill(item.actor) : ""}${item.phase ? h(phaseName(item.phase)) : ""} ${badges}${flagged ? status("review") : ""}</div>
    ${fields([["author",source.author],["publisher",source.publisher],["published_at",source.published_at],["retrieved_at",source.retrieved_at],["location",item.location]]
      .map(([key,value]) => [key,str(value) || t("none")]))}
    ${sourceLink(source.uri,t("source"))} ${speechLink(links.speeches.get(item.speech))}
    ${str(item.excerpt) ? `${needsTranslation(item.excerpt) && translations[item.excerpt]
      ? `<p class="meta">${msg("translatedExcerpt")}</p>` : ""}<blockquote>${copy(item.excerpt)}</blockquote>` : empty()}
    ${fields([["context",item.context]])}
    <h3>${msg("related")}</h3>${items([...related.map(n => nodeLink(n)+" · "+speechLink(n.event)), ...usedIn.map(speechLink)],x=>x) || empty()}
    <h3>${msg("challenge")}</h3>${items(targeted, node => `${nodeLink(node)} · ${msg(node.attack_type)} · ${copy(node.claim)} · ${speechLink(node.event)}`) || empty()}
    <h3>${msg("evidenceJudgment")}</h3>${found.map(({judge,vote,finding}) => details(`evidence-${id}-${judge}`,
      `${h(judge)} ${evidenceStatus(finding.status)}`,
      fields([...Object.entries(obj(finding.axes)),["effect",finding.effect]]) +
      (list(finding.checks).length ? `<h4>${msg("checks")}</h4>${items(finding.checks, raw => {
        const check = obj(raw);
        return `${sourceLink(check.uri,t("source"))} ${copy(check.query || "")} ${copy(check.finding || "")}`;
      })}` : "") + speechLink(vote.event))).join("") || empty()}`;
  return `<article id="${h(id)}" tabindex="-1">${details(`evidence-${id}`, showTitle + " " + badges + (flagged ? status("review") : ""), body)}</article>`;
}
function evidence() { return [...links.evidence].map(([id,item]) => evidenceCard(id,item)).join("") || empty(); }

function basisView(basis) {
  return basis ? fields([["basisSource", t(basis.source)], ["criterion", basis.criterion],
    ["reason", basis.reason], ["effect", basis.effect]]) : "";
}

function reviewView(review) {
  if (!review) return "";
  return fields([["judgeTasks", list(review.tasks).map(translate).join(" · ")], ["judgeFocus", review.focus],
    ["opposingArgument", review.opposing_argument], ["flipCondition", review.flip_condition]]) +
    `<p class="meta">${list(review.focus_ids).map(reference).join(" ")}</p>`;
}

function eventView(event) {
  const p = event.payload;
  const nodes = [...links.nodes.values()].filter(node => node.event.id === event.id);
  const ids = [...new Set([...relatedIds(p), ...mentionedIds(p), ...nodes.flatMap(node => [node.id,...groundIds(node),node.target_evidence_id]).filter(str),
    ...list(p.evidence).map(e => obj(e).id).filter(str), ...list(p.decisive_ids).filter(str), ...Object.keys(obj(p.assessments))])];
  const title = event.kind === "vote" ? `${msg("judge")} ${h(event.actor)}` : event.kind === "ruling" ? msg("ruling") : sidePill(event.actor);
  const position = event.kind === "vote" ? block(p.comparison) + basisView(p.weighing_basis) + reviewView(p.review) +
    `<p>${msg("votes")} · ${sidePill(p.winner)}</p><p class="meta">${msg("uncertainty")}</p>${items(list(p.uncertainties),copy) || empty()}`
    : event.kind === "stop" ? "" : event.kind === "ruling"
    ? speechLink(publicEvents.find(e => e.id === "S-"+String(p.event_line).padStart(4,"0"))) +
      fields([["rule",p.rule],["passage",p.passage],["effect",p.effect]])
    : (block(p.text) || empty("noText")) + fields([["criterion",p.weighing]]);
  const qa = list(p.qa_refs).map(reference).join(" ");
  const context = list(p.clarifications).map(raw => {
    const item = obj(raw);
    return `<div>${reference(item.evidence_id)} ${copy(item.text)}</div>`;
  }).join("");
  return `<article class="card" id="${h(event.id)}" data-speech="${h(event.id)}" tabindex="-1">
    <div class="meta">${anchor("transcript",event.id)} · ${h(phaseName(event.phase))} · ${msg(event.kind)}
      ${p.exchange ? " " + h(p.exchange) : ""}${answerId(event) ? ` · ${reference(answerId(event))}` : ""}</div>
    <h3>${title}</h3>${position}${context}${qa}
    ${ids.length ? `<div class="chips">${ids.map(reference).join("")}</div>` : ""}</article>`;
}
function transcript() {
  const options = (values, title) => `<option value="">${msg("all")}</option>` +
    values.map(value => `<option value="${h(value)}">${h(title(value))}</option>`).join("");
  const phaseOptions = [...new Set(publicEvents.map(e => e.phase).filter(p => Number.isInteger(p) && p>=1 && p<=11))];
  const eventOptions = ["affirmative","negative","judge",...votes.map(([id]) => id)];
  return `<div class="filters">
    <label>${msg("phase")} <select id="phase-filter">${options(phaseOptions,p => `${p} · ${phaseName(p)}`)}</select></label>
    <label>${msg("speaker")} <select id="speaker-filter">${options(eventOptions,t)}</select></label>
    <label>${msg("search")} <input id="query" type="search" autocomplete="off"></label>
    </div><p class="meta" id="search-total" aria-live="polite"></p>
    <div id="speeches">${publicEvents.map(eventView).join("")}</div><p id="no-match" class="muted" hidden>${msg("noneFound")}</p>`;
}

function remember() {
  for (const element of root.querySelectorAll("details[data-remember]")) {
    state.expanded.set(element.dataset.remember, element.open);
  }
}
function filter() {
  const needle = state.query.trim().normalize("NFC").toLocaleLowerCase(state.lang);
  let total = 0;
  for (const event of publicEvents) {
    const matchesSpeaker = !state.speaker || (state.speaker === "judge" ? event.kind === "vote" : event.actor === state.speaker);
    const card = document.getElementById(event.id);
    const text = `${event.id} ${event.actor} ${JSON.stringify(event.payload)} ${card?.textContent ?? ""}`
      .normalize("NFC").toLocaleLowerCase(state.lang);
    const visible = matchesSpeaker && (!state.phase || state.phase === String(event.phase)) && text.includes(needle);
    if (card) card.hidden = !visible;
    if (visible) total += 1;
  }
  document.getElementById("search-total").textContent = `${nums(total)} / ${nums(publicEvents.length)} ${t("displayed")}`;
  document.getElementById("no-match").hidden = total !== 0;
}
function flowMode(mode) {
  state.mode = mode;
  document.getElementById("flow-mode").value = mode;
  document.getElementById("vertical").hidden = mode !== "vertical";
  document.getElementById("horizontal").hidden = mode !== "horizontal";
}
function filterInputs() {
  document.getElementById("phase-filter").value = state.phase;
  document.getElementById("speaker-filter").value = state.speaker;
  document.getElementById("query").value = state.query;
  filter();
}
function navigate() {
  const [key,idRaw] = location.hash.slice(1).split("/");
  let id = "";
  try { id = decodeURIComponent(idRaw || ""); } catch { /* malformed link */ }
  const tab = tabs.includes(key) ? key : "overview";
  if (state.tab !== tab) state.scroll.set(state.tab,window.scrollY);
  state.tab = tab;
  for (const name of tabs) {
    const button = document.getElementById("tab-"+name);
    button.setAttribute("aria-selected",String(name === tab));
    button.tabIndex = name === tab ? 0 : -1;
    document.getElementById("panel-"+name).hidden = name !== tab;
  }
  for (const node of root.querySelectorAll('[data-current="true"]')) delete node.dataset.current;
  const target = id && document.getElementById(tab === "clash" ? "clash-"+id : id);
  if (!target || !document.getElementById("panel-"+tab).contains(target)) {
    if (!(tab === "overview" && !location.hash)) window.scrollTo(0,state.scroll.get(tab) ?? 0);
    return;
  }
  if (tab === "flow") flowMode("vertical");
  if (tab === "transcript" && target.hidden) {
    state.phase = ""; state.speaker = ""; state.query = ""; filterInputs();
  }
  if (target.firstElementChild?.matches("details")) target.firstElementChild.open = true;
  for (let ancestor=target.parentElement; ancestor; ancestor=ancestor.parentElement) {
    if (ancestor.matches("details")) ancestor.open = true;
  }
  target.dataset.current = "true";
  target.focus({preventScroll:true});
  target.scrollIntoView({block:"start"});
}
function build() {
  document.documentElement.lang = state.lang;
  document.title = t("report");
  const heading = translate(str(obj(data.header).topic)) || t("topicMissing");
  const buttons = tabs.map(id => `<button role="tab" id="tab-${id}" type="button" aria-controls="panel-${id}" aria-selected="false" tabindex="-1">${msg(id)}</button>`).join("");
  root.innerHTML = `<header><div><p class="eyebrow">${msg("report")}</p><h1>${h(heading)}</h1></div>
      <div class="controls"><button id="language" type="button" aria-label="${msg("language")}"${state.lang === "ja" ? ' lang="en"' : ""}>${state.lang === "en" ? "Japanese" : "English"}</button></div></header>
    <nav class="tabs" role="tablist" aria-label="${msg("report")}">${buttons}</nav>
    ${data.incomplete ? `<p class="notice" role="status">${msg("warning")}</p>` : ""}
    ${state.lang === "en" && Object.values(translations).includes(null) ? `<p class="notice" role="status">${msg("translationNotice")}</p>` : ""}
    ${panel("overview",overview())}${panel("clash",clash())}${panel("flow",flow())}${panel("evidence",evidence())}${panel("transcript",transcript())}`;
  filterInputs();
  flowMode(state.mode);
  navigate();
}
root.addEventListener("click", event => {
  const tab = event.target.closest('[role="tab"]');
  if (tab) {
    location.hash = route(tab.id.slice(4));
    return;
  }
  if (event.target.id === "language") {
    remember();
    state.scroll.set(state.tab,window.scrollY);
    state.lang = state.lang === "en" ? "ja" : "en";
    build();
    document.getElementById("language").focus({preventScroll:true});
    return;
  }
  const link = event.target.closest('a[href^="#"]');
  if (link && link.hash === location.hash) {
    event.preventDefault();
    navigate();
  }
});
root.addEventListener("keydown", event => {
  const tab = event.target.closest('[role="tab"]');
  if (!tab || !["ArrowLeft","ArrowRight","Home","End"].includes(event.key)) return;
  event.preventDefault();
  const index = tabs.indexOf(tab.id.slice(4));
  const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length-1 :
    (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
  document.getElementById("tab-"+tabs[next]).focus();
  location.hash = route(tabs[next]);
});
root.addEventListener("change", event => {
  const {id,value} = event.target;
  if (id === "flow-mode") flowMode(value);
  if (id === "phase-filter") { state.phase = value; filter(); }
  if (id === "speaker-filter") { state.speaker = value; filter(); }
});
root.addEventListener("input", event => {
  if (event.target.id === "query") { state.query = event.target.value; filter(); }
});
window.addEventListener("hashchange",navigate);
indexRecords();
build();
