"""Public views derived from the validated debate state."""
from html import escape
import json

SIDES = {"affirmative": "肯定側", "negative": "否定側"}
LABELS = {
    "inherency": "内因性", "significance": "深刻性", "solvency": "問題解決性",
    "uniqueness": "固有性", "link": "発生過程", "impact": "深刻性",
    "question": "質問", "answer": "回答", "stop": "質疑終了",
    "established": "成立", "partial": "部分成立", "failed": "不成立",
    "verified": "原文照合済み", "unverified": "未検証", "contradicted": "原文と不一致",
    "authenticity": "真正性", "authority": "専門性", "methodology": "方法論", "recency": "鮮度",
    "independence": "独立性", "relevance": "関連性", "fidelity": "忠実性", "sufficiency": "十分性",
    "corroboration": "裏付け", "reason": "立証理由", "evidence": "証拠評価", "clash": "攻防評価",
    "magnitude": "影響の大きさ", "likelihood": "発生可能性", "timeframe": "時間軸", "weighing": "比較衡量",
    "logical_refutation": "論理的反駁", "counter_evidence": "反証", "source_credibility": "出典の信頼性",
    "methodological_flaw": "方法上の問題", "misrepresentation": "引用・解釈の誤り",
    "insufficient_evidence": "証拠不足", "turnaround": "反転",
    "claim": "主張", "data": "根拠", "warrant": "理由付け",
    "general_knowledge": "一般知識", "assumption": "仮定", "inference": "推論",
}


def name(key):
    return LABELS.get(key, key)


def transcript(debate, phases):
    lines = ["# ディベート議事録", "", debate.header["topic"], ""]
    lines += [f"- 条件　{c}" for c in debate.header["conditions"]]
    lines += [f"- 共通資料　<{u}>" for u in debate.header["common_urls"]]
    if debate.plan:
        lines += ["", "## 確定プラン", "", debate.plan["definition"], "", debate.plan["implementation"]]
    phase = None
    for line, event in enumerate(debate.events, 2):
        kind, current, actor, payload = (event[key] for key in ("kind", "phase", "actor", "payload"))
        if kind not in {"opening", "question", "answer", "stop", "attack", "defense", "summary", "rebuttal", "ruling", "restart"}:
            continue
        if kind == "ruling":
            lines += ["", f"> 裁定（正本 {payload['event_line']} 行） {payload['rule']}　"
                      f"「{payload['passage']}」　{payload['effect']}"]
            continue
        if kind == "restart":
            lines += ["", f"> 再生成記録　フェーズ {current} / {SIDES.get(actor, actor)} / {payload['reason']}"]
            continue
        if phase != current:
            phase = current
            lines += ["", f"## {phase}. {phases[phase - 1][2]}"]
        if kind in ("question", "answer"):
            lines += ["", f"**{SIDES[actor]}・{name(kind)} {payload['exchange']}**"]
        if kind == "answer" and debate.modern:
            lines.append(f"回答ID Q-{current}-{payload['exchange']}")
        if debate.modern and kind != "stop":
            lines.append(f"正本 {line} 行")
        if payload.get("qa_refs"):
            lines.append("援用した回答 " + ", ".join(payload["qa_refs"]))
        if kind == "stop":
            lines += ["", "質疑終了"]
        else:
            lines += ["", payload["text"]]
        if payload.get("weighing"):
            lines += ["", "比較基準　" + payload["weighing"]]
        for issue in payload.get("issues", []):
            lines += ["", f"- {issue['id']}　{issue['label']}"]
            for key, point in issue["points"].items():
                lines.append(f"  - {name(key)}　{point['claim']}（{issue['id']}.{key}）")
        for rebuttal in payload.get("rebuttals", []):
            target = rebuttal["target_id"]
            if "target_evidence_id" in rebuttal:
                target += f" / {rebuttal['target_evidence_id']}"
            lines.append(f"- {rebuttal['id']} → {target}　{name(rebuttal['attack_type'])}")
        for item in payload.get("clarifications", []):
            lines.append(f"- {item['evidence_id']} の原文補足　{item['text']}")
        submitted = payload.get("evidence", [])
        if submitted:
            lines += ["", "提出証拠　" + ", ".join(item["id"] for item in submitted)]
    lines += ["", "## 記録上、攻撃で直接反論されていない証明点", "",
              "、".join(debate.unattacked()) or "該当なし", "",
              "[証拠台帳](evidence.md) · [判定](result.md) · [フローシート](flow-sheet.html)"]
    return "\n".join(lines) + "\n"


def evidence_ledger(debate):
    lines = ["# 証拠台帳", ""]
    for key, item in debate.evidence.items():
        source = item["source"]
        lines += [f"## {key}　{source['title']}", "",
                  f"- 出典　<{source['uri']}>",
                  f"- 提出　フェーズ {item['submitted_at_phase']}・{SIDES[item['submitted_by']]}",
                  f"- 資料区分　{source['type']}",
                  f"- 著者 / 発行元　{source.get('author', '記録なし')} / {source.get('publisher', '記録なし')}",
                  f"- 公開日 / 取得日　{source.get('published_at', '記録なし')} / {source['retrieved_at']}",
                  f"- 該当箇所　{item.get('location', '記録なし')}", "",
                  "原文", "", *(f"> {line}" for line in item["excerpt"].splitlines()), "",
                  f"前後の文脈　{item['context']}", ""]
    if not debate.evidence:
        lines.append("提出された証拠はありません。")
    return "\n".join(lines) + "\n"


def result_view(debate, affirmative, negative):
    lines = ["# ディベート判定", "", debate.header["topic"], ""]
    winner = debate.winner()
    if not winner:
        count = len(debate.votes)
        total = debate.config["judges"]
        lines.append(f"判定確定前（{count} / {total} 票）")
        return "\n".join(lines) + "\n"
    totals = {side: sum(v["winner"] == side for v in debate.votes.values()) for side in SIDES}
    lines += [f"**{SIDES[winner]}の勝利**",
              f"肯定 {totals[affirmative]} 票・否定 {totals[negative]} 票", ""]
    for judge, vote in sorted(debate.votes.items(), key=lambda item: int(item[0][1:])):
        lines += [f"## {judge}　{SIDES[vote['winner']]}に投票", "", vote["comparison"], "",
                  f"決定的な論点　{'、'.join(vote['decisive_ids'])}", "",
                  "残る不確実性", ""]
        lines += [f"- {text}" for text in vote["uncertainties"]] or ["- 記載なし"]
        if basis := vote.get("weighing_basis"):
            lines += ["", "### 比較基準", "", f"- 提示者　{SIDES.get(basis['source'], {'both': '両側', 'judge': 'ジャッジ'}.get(basis['source']))}",
                      f"- 基準　{basis['criterion']}", f"- 採用理由　{basis['reason']}", f"- 勝敗への影響　{basis['effect']}"]
        if review := vote.get("review"):
            lines += ["", "### ジャッジの重点検討", "",
                      f"- 検討課題　{'、'.join(review['tasks'])}",
                      f"- 重点論点（{'、'.join(review['focus_ids'])}）　{review['focus']}",
                      f"- 反対側の最も強い論拠　{review['opposing_argument']}",
                      f"- 判定が変わり得る条件　{review['flip_condition']}"]
        for key, issue in vote["issues"].items():
            lines += ["", f"### {key}　{debate.issues[key]['label']}・{name(issue['status'])}", ""]
            for field in ("reason", "evidence", "clash", "magnitude", "likelihood", "timeframe", "weighing"):
                lines.append(f"- {name(field)}　{issue[field]}")
            for point, finding in issue["points"].items():
                lines.append(f"- {name(point)}・{name(finding['status'])}　{finding['reason']}")
        if vote.get("plan_evaluation"):
            lines += ["", "### プランへの反駁の評価", ""]
            for key, finding in vote["plan_evaluation"].items():
                lines.append(f"- {key}・{name(finding['status'])}　{finding['reason']}")
                lines.append(f"  - 判定への影響　{finding['effect']}")
        if vote["assessments"]:
            lines += ["", "### 証拠の独立検証"]
        for key, assessment in vote["assessments"].items():
            lines += ["", f"**{key}　{name(assessment['status'])}**", "", f"判定への影響　{assessment['effect']}", ""]
            for axis, finding in assessment["axes"].items():
                lines.append(f"- {name(axis)}　{finding}")
            for check in assessment["checks"]:
                location = f"<{check['uri']}>" if check["uri"] else check.get("query", "")
                lines.append(f"- 検証記録　{location}　{check['finding']}")
        lines.append("")
    return "\n".join(lines) + "\n"


def anchor(key, label=None):
    return f'<a href="#{escape(key)}">{escape(label or key)}</a>'


def node_view(key, node):
    parts = [f'<div id="{escape(key)}" class="{node["side"]}"><strong>{escape(key)}</strong>']
    if "target_id" in node:
        parts.append(f'<small>→ {anchor(node["target_id"])} · {escape(name(node["attack_type"]))} · {escape(name(node["target_type"]))}</small>')
    if "target_evidence_id" in node:
        parts.append(f'<small>対象証拠　{anchor(node["target_evidence_id"])}</small>')
    parts += [f'<p>{escape(node["claim"])}</p><small>理由付け　{escape(node["warrant"])}</small>', "<ul>"]
    for ground in node["grounds"]:
        links = " ".join(anchor(e) for e in ground["evidence_ids"])
        kind = "証拠" if ground["type"] == "evidence" else name(ground["type"])
        parts.append(f'<li>{escape(kind)}　{escape(ground["content"])} {links}</li>')
    parts += ["</ul>", "</div>"]
    return "".join(parts)


STYLE = """
:root{color:#202321;background:#f8f8f4;font:16px/1.6 system-ui,sans-serif}
body{max-width:1450px;margin:auto;padding:2rem clamp(1rem,4vw,4rem)}
h1{font-size:clamp(1.7rem,4vw,2.6rem);margin:.1rem 0} h2{margin-top:2rem}
a{color:#205d68;text-underline-offset:.2em} nav a:not(:last-child){margin-right:1rem}
.scroll{overflow:auto;border:1px solid #d5dad4;border-radius:.5rem;background:white}
table{width:100%;min-width:1740px;table-layout:fixed;border-collapse:collapse}
th,td{text-align:left;vertical-align:top;padding:.65rem .85rem;border-bottom:1px solid #d5dad4}
thead th{background:#e8ede8} thead th:first-child{width:8rem}
td+td,th+th{border-left:1px solid #e3e7e2}
.affirmative{color:#202321}.negative{color:#982b35}
td > div+div{margin-top:.7rem;border-top:1px dashed #d5dad4;padding-top:.7rem}
small{display:block;color:inherit;opacity:.86;overflow-wrap:anywhere}
.section th{background:#edf1ed}.inactive{background:#f4f6f3}
thead th:first-child, th[scope="row"]:not([colspan]){position:sticky;left:0;z-index:1}
th[scope="row"]:not([colspan]){background:white}
.matrix-note{font-size:.875rem;color:#465348}.matrix-copy{font-size:.85rem}
p{margin:.35rem 0;white-space:pre-wrap;overflow-wrap:anywhere}
ul{padding-left:1.2rem;margin:.45rem 0} summary{cursor:pointer;padding:.55rem .7rem}
details{border-bottom:1px solid #d5dad4;background:white;padding:0 .6rem .45rem}
.status{color:#465348}.evidence-url{overflow-wrap:anywhere}
:target, th[scope="row"]:target:not([colspan]){scroll-margin:1rem;background:#fff2c9}
@media print{body{padding:0;font-size:10pt}.scroll{overflow:visible}table{min-width:0}th,td{padding:.3rem}a{color:inherit}}
"""


def rebuttal_matrix(debate, phases, events):
    nodes_by_point = {}
    roots = {}
    for key, node in debate.nodes.items():
        root = roots[node["target_id"]] if "target_id" in node else key
        roots[key] = root
        nodes_by_point.setdefault(root, {})[key] = node

    replies = {(e["phase"], e["payload"]["exchange"]): e["payload"]["text"]
               for e in events if e["kind"] == "answer"}
    questions = [e for e in events if e["kind"] == "question"]

    def row(heading, nodes, extra_targets=()):
        question_targets = nodes.keys() | set(extra_targets) | {
            evidence for node in nodes.values() for evidence in node["evidence_ids"]
        }
        cells = {}
        for key, node in nodes.items():
            content = node_view(key, node) if key != "PLAN" else anchor("PLAN", "確定プラン")
            cells.setdefault(node["phase"], []).append(content)
        for event in questions:
            payload = event["payload"]
            if question_targets.intersection(payload["targets"]):
                phase = event["phase"]
                reply = replies.get((phase, payload["exchange"]), "未回答")
                cells.setdefault(phase, []).append(f'<p>{escape(payload["text"])}</p><p>{escape(reply)}</p>')
        return heading + "".join(f'<td>{"".join(cells.get(phase, []))}</td>'
                                 for phase in range(1, len(phases) + 1)) + "</tr>"

    parts = ['<h2>論点別フロー</h2><div class="scroll"><table><thead><tr><th scope="col">論点</th>']
    parts.extend(f'<th scope="col">{escape(label)}</th>' for _, _, label, _ in phases)
    parts.append("</tr></thead><tbody>")
    if "PLAN" in nodes_by_point:
        parts.append(row('<tr><th scope="row">定義とプラン</th>', nodes_by_point["PLAN"]))
    for issue_id, issue in debate.issues.items():
        label = escape(issue["label"])
        for index, key in enumerate(issue["points"]):
            point = f"{issue_id}.{key}"
            marker = f' id="issue-{escape(issue_id)}"' if index == 0 else ""
            heading = f'<tr{marker}><th scope="row"><strong>{label}</strong><br>{escape(name(key))}</th>'
            parts.append(row(heading, nodes_by_point[point]))
        if any(issue_id in event["payload"]["targets"] for event in questions):
            parts.append(row(f'<tr><th scope="row">{label}（論点全体）</th>', {}, {issue_id}))
    return "".join(parts) + "</tbody></table></div>"


def matrix(debate, phases, events):
    if debate.modern:
        return rebuttal_matrix(debate, phases, events)
    columns = {"affirmative": (1, 2, 3, 7), "negative": (4, 5, 6, 8)}
    replies = {(e["phase"], e["payload"]["exchange"]): e["payload"]["text"]
               for e in events if e["kind"] == "answer"}
    questions = [e for e in events if e["kind"] == "question"]
    summaries = {e["phase"]: e for e in events if e["kind"] == "summary"}
    rows = []
    for side, caption in (("affirmative", "メリット"), ("negative", "デメリット")):
        issues = [(key, issue) for key, issue in debate.issues.items() if issue["side"] == side]
        if not issues:
            continue
        rows.append((f'<th scope="row" colspan="9">{caption}</th>', {}, "section"))
        for issue_id, issue in issues:
            for index, key in enumerate(issue["points"]):
                point = f"{issue_id}.{key}"
                heading = f'<strong>{escape(issue["label"])}</strong><br>' if index == 0 else ""
                issue_anchor = f' id="{issue_id}"' if index == 0 else ""
                row_head = f'<th scope="row"{issue_anchor}>{heading}{escape(name(key))}</th>'
                rows.append((row_head, flow_cells(debate, columns[side], point, questions, replies), ""))
        if side == "affirmative" and (
            any("PLAN" in q["payload"]["targets"] for q in questions)
            or any(node.get("target_id") == "PLAN" for node in debate.nodes.values())
        ):
            row = flow_cells(debate, columns[side], "PLAN", questions, replies)
            rows.append((f'<th scope="row">{anchor("PLAN", "定義とプラン")}</th>', row, ""))

    parts = ['<h2>メリット・デメリットシート</h2>',
             '<p class="matrix-note">横にスクロールすると質疑、攻撃、防御、総括まで辿れます。</p>',
             '<div class="scroll" tabindex="0"><table><thead><tr><th scope="col">論点</th>']
    parts += [f'<th scope="col">{number}. {label}</th>' for number, (_, _, label, _) in enumerate(phases, 1)]
    parts.append("</tr></thead><tbody>")
    for index, (heading, cells, kind) in enumerate(rows):
        parts += [f'<tr class="{kind}">', heading]
        if not kind:
            for number in range(1, 9):
                content = cells.get(number)
                parts.append(f'<td>{content or "—"}</td>' if number in cells else '<td class="inactive"></td>')
        if index == 0:
            for number in (9, 10):
                summary = summaries.get(number)
                content = ""
                if summary:
                    data = summary["payload"]
                    links = " ".join(anchor(key) for key in data["references"])
                    content = f'<div class="{summary["actor"]}"><p>{escape(data["text"])}</p>{links}</div>'
                parts.append(f'<td class="matrix-copy" rowspan="{len(rows)}">{content or "—"}</td>')
        parts.append("</tr>")
    parts.append("</tbody></table></div>")
    return "".join(parts)


def flow_cells(debate, columns, point, questions, replies):
    opening, qa, attack, defense = columns
    attacks = [key for key, node in debate.nodes.items() if node.get("target_id") == point]
    defenses = [key for key, node in debate.nodes.items() if node.get("target_id") in attacks]
    relevant = {point, *debate.nodes[point]["evidence_ids"]}
    exchanges = []
    for event in questions:
        data = event["payload"]
        if event["phase"] != qa or not relevant.intersection(data["targets"]):
            continue
        answer = replies.get((qa, data["exchange"]), "未回答")
        answering = "negative" if event["actor"] == "affirmative" else "affirmative"
        exchanges.append(f'<div class="matrix-copy"><p class="{event["actor"]}">質問 {data["exchange"]}　{escape(data["text"])}</p>'
                         f'<p class="{answering}">回答　{escape(answer)}</p></div>')
    return {
        opening: node_view(point, debate.nodes[point]) if point != "PLAN" else anchor("PLAN", "確定プラン"),
        qa: "".join(exchanges),
        attack: "".join(node_view(key, debate.nodes[key]) for key in attacks),
        defense: "".join(node_view(key, debate.nodes[key]) for key in defenses),
    }


def flow_sheet(debate, phases):
    title = escape(debate.header["topic"])
    winner = debate.winner()
    status = f"{SIDES[winner]}の勝利" if winner else "実行中・判定確定前"
    parts = [f'''<!doctype html>
<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ディベート フローシート</title><style>{STYLE}</style>
<body><header><p class="status">{status}</p><h1>{title}</h1>
<nav><a href="transcript.md">議事録</a><a href="result.md">判定</a><a href="#evidence">証拠</a></nav></header>''']
    if debate.plan:
        parts += [f'<section id="PLAN"><h2>肯定側の確定プラン</h2><p>{escape(debate.plan["definition"])}</p>',
                  f'<p>{escape(debate.plan["implementation"])}</p></section>']
    events = debate.public()["events"]
    if debate.issues or (debate.modern and debate.plan):
        parts.append(matrix(debate, phases, events))
    parts.append("<h2>発言の時系列</h2>")
    for number, (_, _, label, _) in enumerate(phases, 1):
        parts.append(f"<details><summary>{number}. {label}</summary>")
        for event in events:
            if event["phase"] != number or event["kind"] == "ruling":
                continue
            data = event["payload"]
            prefix = f'{name(event["kind"])} {data["exchange"]}　' if "exchange" in data else ""
            ids = [*data.get("targets", []), *data.get("references", [])]
            parts.append(f'<p class="{event["actor"]}">{escape(prefix + data.get("text", "質疑終了"))}</p>')
            parts.append(" ".join(anchor(key) for key in ids if key in debate.nodes or key in debate.evidence or key in debate.issues))
            for item in data.get("clarifications", []):
                parts.append(f'<p>{anchor(item["evidence_id"])}　{escape(item["text"])}</p>')
        parts.append("</details>")
    rulings = [e["payload"] for e in events if e["kind"] == "ruling"]
    if rulings:
        parts.append("<h2>裁定</h2>")
        for ruling in rulings:
            parts.append(f'<p>正本 {ruling["event_line"]} 行 · {escape(ruling["rule"])} '
                         f'「{escape(ruling["passage"])}」 · {escape(ruling["effect"])}</p>')
    parts.append('<h2 id="evidence">証拠台帳</h2>')
    for key, item in debate.evidence.items():
        source = item["source"]
        location = f' · {escape(item["location"])}' if item.get("location") else ""
        parts.append(f'<details><summary>{key}　{escape(source["title"])}</summary><div id="{key}">'
                     f'<small>{SIDES[item["submitted_by"]]} · フェーズ {item["submitted_at_phase"]}{location}</small>'
                     f'<p>{escape(item["excerpt"])}</p><p>{escape(item["context"])}</p>'
                     f'<a class="evidence-url" href="{escape(source["uri"])}" rel="noreferrer">提出された原文を開く</a></div></details>')
    if not debate.evidence:
        parts.append("<p>提出された証拠はありません。</p>")
    parts.append("</body></html>\n")
    return "\n".join(parts)


def render(debate, phases, affirmative, negative):
    files = {
        "transcript.md": transcript(debate, phases),
        "evidence.md": evidence_ledger(debate),
        "evidence.jsonl": "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in debate.evidence.values()),
        "result.md": result_view(debate, affirmative, negative),
        "flow-sheet.html": flow_sheet(debate, phases),
    }
    if debate.winner():
        files["judgments.json"] = json.dumps(debate.votes, ensure_ascii=False, indent=2) + "\n"
    return files
