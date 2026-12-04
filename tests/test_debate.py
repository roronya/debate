"""Regression tests for the public protocol and fixed-transcript judging."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from html.parser import HTMLParser
import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

SKILL = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "debate"
sys.path.insert(0, str(SKILL / "scripts"))
from debate import A, AXES, N, PHASES, POINTS, Debate, jsonline, load  # noqa: E402
from render import render  # noqa: E402

CONFIG = tomllib.loads((SKILL / "config.toml").read_text())
TOPIC = "公立図書館は同意した利用者に期限通知を送るべきである"


def grounds(evidence=None):
    if evidence:
        return [dict(type="evidence", content="期限通知機能の事例", evidence_ids=[evidence])]
    return [dict(type="inference", content="対象と条件についての推論", evidence_ids=[])]


def evidence(identifier="E-1"):
    return dict(id=identifier, source=dict(type="web", title="資料 <script>", uri="https://example.org/study",
                                           retrieved_at="2026-01-01"),
                excerpt="原文抜粋", context="資料の前後の文脈", location="§2")


def opening(side):
    issue = "A-1" if side == A else "N-1"
    result = dict(text="立論",
                  issues=[dict(id=issue, label="検証用論点",
                               points={point: dict(claim=f"{point} の主張", warrant="理由付け",
                                                   grounds=grounds("E-1" if side == A else None))
                                       for point in POINTS[side]})],
                  evidence=[])
    if side == A:
        result.update(plan=dict(definition="通知を希望した利用者", implementation="二日前にメールで一度通知"),
                      evidence=[evidence()])
    return result


def rebuttal(identifier, target, target_evidence=None):
    item = dict(id=identifier, target_id=target, target_type="warrant", attack_type="logical_refutation",
                claim="反駁の主張", warrant="対象集団にそのまま一般化できない", grounds=grounds())
    if target_evidence:
        item.update(target_evidence_id=target_evidence, attack_type="source_credibility")
    return item


def vote(winner=N, status="unverified"):
    findings = {
        axis: "提出資料から検証できた範囲の記録"
        for axis in AXES
    }
    assessments = {
        "E-1": {
            "status": status, "axes": findings,
            "checks": [dict(uri=None, query="架空の資料名", finding="資料未発見")] if status == "unverified"
            else [dict(uri="https://example.org/study", finding="資料は原文の主張と異なる")],
            "effect": "当該根拠の重みを下げた",
        },
    }
    issues = {}
    for key, side in (("A-1", A), ("N-1", N)):
        state = "established" if side == winner else "failed"
        issues[key] = dict(status=state, reason="立証理由", evidence="資料の評価", clash="攻防評価",
                           magnitude="影響", likelihood="蓋然性", timeframe="短期", weighing="比較理由",
                           points={point: dict(status=state, reason="証明点の理由") for point in POINTS[side]})
    return dict(winner=winner, comparison="残った影響を比較した判定理由",
                decisive_ids=["A-1.solvency"], uncertainties=["対象外の利用者"], issues=issues,
                assessments=assessments)


def new_debate(judges=1, version=1):
    return Debate(dict(kind="start", version=version, config=dict(deepcopy(CONFIG), judges=judges),
                       topic=TOPIC, created_at="2026-01-01T10:00:00+00:00",
                       conditions=["利用者の同意が条件"], common_urls=[]))


def add(debate, kind=None, actor=None, payload=None):
    turn = debate.awaiting()
    event = dict(kind=kind or turn["kind"], phase=turn["phase"], actor=actor or turn["actors"][0],
                 payload=payload if payload is not None else {})
    debate.add(event)


def prepare(debate):
    add(debate)
    add(debate)


def strategy(debate):
    if debate.awaiting()["kind"] == "strategy":
        add(debate)
        add(debate)


def complete_public(judges=1):
    debate = new_debate(judges)
    prepare(debate)
    add(debate, payload=opening(A))
    strategy(debate)
    add(debate, payload=dict(text="参加希望者だけですか？", exchange=1, targets=["PLAN"]))
    add(debate, payload=dict(text="はい。", exchange=1))
    add(debate, kind="stop")
    strategy(debate)
    add(debate, payload=dict(text="資料は対象を限定している。",
                             rebuttals=[rebuttal("R-2", "A-1.solvency", "E-1")], evidence=[]))
    add(debate, payload=opening(N))
    strategy(debate)
    add(debate, kind="stop")
    strategy(debate)
    add(debate, payload=dict(text="規模が一般化されている。",
                             rebuttals=[rebuttal("R-1", "N-1.impact")], evidence=[]))
    strategy(debate)
    defense = rebuttal("R-3", "R-2")
    defense["grounds"] = grounds("E-1")
    add(debate, payload=dict(text="資料の範囲は限定して使用した。", rebuttals=[defense],
                             clarifications=[dict(evidence_id="E-1", text="文脈を補足")]))
    add(debate, payload=dict(text="異なる対象には限定した。", rebuttals=[rebuttal("R-4", "R-1")],
                             clarifications=[]))
    strategy(debate)
    add(debate, payload=dict(text="既出論点を比較する。", references=["R-3", "N-1"]))
    return debate


class ProtocolTest(unittest.TestCase):
    def test_research_budget_follows_the_plan_and_rebuttals(self):
        debate = new_debate(version=2)

        def available():
            return debate.next_with_research(debate.awaiting()).get("research_queries", {})

        research = CONFIG["research"]
        preparation = research["preparation_queries"]
        attack = research["attack_queries"]
        second_rebuttal = research["second_rebuttal_queries"]
        self.assertEqual(available(), {A: preparation, N: preparation})
        prepare(debate)
        add(debate, payload=opening(A))
        strategy(debate)
        self.assertEqual(available(), {})
        add(debate, kind="stop")
        strategy(debate)
        self.assertEqual(available(), {N: attack})
        add(debate, kind="research_started")
        add(debate, kind="research_completed", payload=dict(
            start_line=len(debate.events)+1, queries_used=2, limit_reached=False, source_fetch_failures=1))
        add(debate, payload=opening(N))
        strategy(debate)
        add(debate, kind="stop")
        strategy(debate)
        self.assertEqual(available(), {N: attack - 2})
        add(debate, kind="research_started")
        with self.assertRaisesRegex(ValueError, "実行検索数"):
            add(debate, kind="research_completed", payload=dict(
                start_line=len(debate.events)+1, more_queries_needed=True, queries_used=attack - 1, limit_reached=True, source_fetch_failures=0))
        add(debate, kind="research_completed", payload=dict(
            start_line=len(debate.events)+1, more_queries_needed=False, queries_used=attack - 2, limit_reached=True, source_fetch_failures=0))
        self.assertEqual(available(), {})
        for side, expected in ((N, {}), (A, {A: attack}), (N, {N: second_rebuttal}), (A, {A: second_rebuttal})):
            strategy(debate)
            self.assertEqual(debate.awaiting()["actors"], [side])
            self.assertEqual(available(), expected)
            add(debate, payload=dict(text="比較します。", rebuttals=[], evidence=[]))
        self.assertFalse(any(event["kind"].startswith("research_") for event in debate.public()["events"]))

    def test_research_completion_matches_one_start(self):
        debate = new_debate(version=2)
        report = dict(start_line=2, queries_used=1, limit_reached=False, source_fetch_failures=0)
        with self.assertRaises(ValueError):
            add(debate, "research_completed", A, report)
        add(debate, "research_started", A)
        for payload in ({}, dict(report, queries_used=10, limit_reached=True)):
            with self.assertRaises(ValueError):
                add(debate, "research_completed", A, payload)
        with self.assertRaises(ValueError):
            add(debate, "prepare", A)
        add(debate, "research_completed", A, report)
        add(debate, "research_started", A)
        with self.assertRaises(ValueError):
            add(debate, "research_completed", A, report)
        self.assertEqual(debate.research_remaining(debate.awaiting(), A), CONFIG["research"]["preparation_queries"] - 1)

    def test_new_format_rebuttal_qa_ruling_and_weighing(self):
        debate = new_debate(version=2)
        prepare(debate)
        add(debate, payload=opening(A))
        opening_line = len(debate.events) + 1
        strategy(debate)
        add(debate, payload=dict(text="対象は？", exchange=1, targets=["PLAN"]))
        add(debate, payload=dict(text="希望者です。", exchange=1))
        add(debate, kind="stop")
        strategy(debate)
        self.assertEqual(debate.awaiting()["kind"], "opening")
        with self.assertRaisesRegex(ValueError, "回答参照"):
            add(debate, payload=dict(opening(N), qa_refs=["Q-2-2"]))
        add(debate, payload=dict(opening(N), qa_refs=["Q-2-1"]))
        strategy(debate)
        add(debate, kind="stop")
        for phase, side, arguments in (
            (5, N, [rebuttal("R-2", "A-1.solvency")]),
            (6, A, [rebuttal("R-1", "R-2")]),
            (7, N, [rebuttal("R-4", "R-1")]),
            (8, A, [rebuttal("R-3", "R-4")]),
        ):
            strategy(debate)
            self.assertEqual(debate.awaiting()["phase"], phase)
            self.assertEqual(debate.awaiting()["actors"], [side])
            if phase == 7:
                with self.assertRaisesRegex(ValueError, "遅すぎる"):
                    add(debate, payload=dict(text="新規反論", evidence=[],
                                             rebuttals=[rebuttal("R-6", "A-1.significance")]))
            add(debate, payload=dict(text="応答します。", rebuttals=arguments, evidence=[]))
        add(debate, kind="ruling", actor="moderator",
            payload=dict(event_line=opening_line, passage=opening(A)["text"], rule="引用",
                         effect="証拠としての評価を下げる"))
        self.assertEqual(debate.awaiting()["phase"], 9)
        with self.assertRaises(ValueError):
            add(debate, payload=vote(N))
        add(debate, payload=dict(vote(N), weighing_basis=dict(source="judge", criterion="効果",
                                                              reason="示された効果を比較",
                                                              effect="否定側に投票")))
        self.assertEqual(debate.winner(), N)
        outputs = render(debate, debate.phases, A, N)
        self.assertIn("Q-2-1", outputs["transcript.md"])
        self.assertIn("裁定", outputs["flow-sheet.html"])
        rows = outputs["flow-sheet.html"].split("</tr>")
        solvency = next(row for row in rows if 'id="A-1.solvency"' in row)
        self.assertIn("問題解決性</th>", solvency)
        self.assertIn('href="#R-4"', solvency)
        self.assertEqual(["R-2", "R-1", "R-4", "R-3"], re.findall(r'id="(R-\d+)"', solvency))
        significance = next(row for row in rows if 'id="A-1.significance"' in row)
        self.assertNotIn('id="R-', significance)
        self.assertIn("比較基準", outputs["result.md"])

    def test_rejudge_assigns_independent_tasks_and_requires_review(self):
        with tempfile.TemporaryDirectory() as temporary:
            original = Path(temporary) / "original"
            original.mkdir()
            debate = complete_public()
            add(debate, payload=dict(text="比較します。", references=["A-1"]))
            add(debate, payload=vote(N))
            (original / "transcript.jsonl").write_text(
                "".join(map(jsonline, [debate.header, *debate.events])), encoding="utf-8"
            )
            target = Path(temporary) / "rejudged"
            cmd = [sys.executable, str(SKILL / "scripts/debate.py"), str(target)]
            result = subprocess.run([*cmd, "rejudge", str(original), "--judges", "13"],
                                    check=True, capture_output=True, text=True)
            tasks = json.loads(result.stdout)["judge_tasks"]
            self.assertEqual(len({tuple(value) for value in tasks.values()}), 13)
            panel, _ = load(target / "transcript.jsonl")
            with self.assertRaises(ValueError):
                add(panel, payload=vote(N))
            review = dict(tasks=tasks["J2"], focus_ids=["A-1.solvency"], focus="因果を再確認",
                          opposing_argument="手続きなしに便益が届く",
                          flip_condition="便益の規模が裏付けられれば変わり得る")
            with self.assertRaisesRegex(ValueError, "割り当て"):
                add(panel, payload=dict(vote(N), review=review))
            for judge, task in tasks.items():
                add(panel, actor=judge, payload=dict(vote(N), review=dict(review, tasks=task)))
            self.assertEqual(panel.winner(), N)
            outputs = render(panel, panel.phases, A, N)
            self.assertIn("反対側の最も強い論拠", outputs["result.md"])
            self.assertIn("判定が変わり得る条件", outputs["result.md"])

    def test_exact_protocol_and_preparation(self):
        debate = complete_public()
        add(debate, payload=dict(text="比較します。", references=["A-1", "R-4"]))
        self.assertEqual(list(dict.fromkeys(e["phase"] for e in debate.public()["events"])), list(range(1, 11)))
        self.assertEqual({e["phase"] for e in debate.events if e["kind"] == "strategy"}, {2, 3, 5, 6, 7, 9})
        self.assertNotIn("A-1.solvency", debate.unattacked())
        self.assertIn("A-1.inherency", debate.unattacked())
        self.assertEqual(debate.awaiting()["kind"], "vote")

    def test_question_and_answer_alternate_to_configured_limit(self):
        debate = new_debate()
        prepare(debate)
        add(debate, payload=opening(A))
        strategy(debate)
        self.assertEqual(debate.awaiting()["max_exchanges"], CONFIG["max_exchanges"])
        for exchange in range(1, CONFIG["max_exchanges"] + 1):
            question = dict(text="再確認します。", exchange=exchange, targets=["PLAN"])
            with self.assertRaisesRegex(ValueError, "担当"):
                add(debate, actor=A, payload=question)
            add(debate, payload=question)
            with self.assertRaisesRegex(ValueError, "操作"):
                add(debate, kind="stop")
            add(debate, payload=dict(text="回答します。", exchange=exchange))
        self.assertEqual(debate.awaiting()["phase"], 3)

    def test_limits_and_new_points(self):
        debate = new_debate()
        prepare(debate)
        too_long = dict(opening(A), text="あ" * 1501)
        with self.assertRaisesRegex(ValueError, "1500"):
            add(debate, payload=too_long)
        invalid = opening(A)
        invalid["issues"] *= debate.config["max_issues"] + 1
        with self.assertRaisesRegex(ValueError, "論点数"):
            add(debate, payload=invalid)
        debate = new_debate()
        prepare(debate)
        max_issues = CONFIG["max_issues"]
        self.assertEqual(debate.awaiting()["max_issues"], max_issues)
        payload = opening(A)
        issue = payload["issues"][0]
        payload["issues"] = [dict(issue, id=f"A-{i}") for i in range(1, max_issues + 1)]
        add(debate, payload=payload)

        debate = complete_public()
        with self.assertRaisesRegex(ValueError, "未許可"):
            add(debate, payload=dict(text="新規資料", references=["A-1"], evidence=[evidence("E-2")]))
        with self.assertRaisesRegex(ValueError, "参照"):
            add(debate, payload=dict(text="新論点", references=["N-2"]))
        add(debate, payload=dict(text="比較します。", references=["A-1"]))

    def test_internal_source_type_is_accepted_and_unknown_is_rejected(self):
        for source_type, ok in (("internal", True), ("rumor", False)):
            debate = new_debate()
            prepare(debate)
            payload = opening(A)
            payload["evidence"][0]["source"]["type"] = source_type
            if ok:
                add(debate, payload=payload)
                self.assertEqual(debate.public()["evidence"]["E-1"]["source"]["type"], "internal")
            else:
                with self.assertRaises(ValueError):
                    add(debate, payload=payload)

    def test_defense_cannot_introduce_sources_or_attack_opening(self):
        debate = new_debate()
        prepare(debate)
        add(debate, payload=opening(A))
        strategy(debate)
        add(debate, kind="stop")
        strategy(debate)
        add(debate, payload=dict(text="反論", rebuttals=[rebuttal("R-2", "A-1.solvency")], evidence=[]))
        add(debate, payload=opening(N))
        strategy(debate)
        add(debate, kind="stop")
        strategy(debate)
        add(debate, payload=dict(text="反論", rebuttals=[], evidence=[]))
        strategy(debate)
        with self.assertRaisesRegex(ValueError, "未許可"):
            add(debate, payload=dict(text="防御", rebuttals=[], clarifications=[], evidence=[evidence("E-3")]))
        with self.assertRaisesRegex(ValueError, "反駁対象"):
            add(debate, payload=dict(text="防御", rebuttals=[rebuttal("R-1", "N-1.impact")], clarifications=[]))
        add(debate, payload=dict(text="防御", rebuttals=[rebuttal("R-1", "R-2")], clarifications=[]))

    def test_five_votes_3_to_2_preserve_reasons_and_evidence_status(self):
        debate = complete_public(5)
        add(debate, payload=dict(text="比較します。", references=["A-1.solvency"]))
        public = debate.public()
        for index, winner in enumerate((N, A, N, A, N), 1):
            judgement = vote(winner, status="contradicted" if index == 2 else "unverified")
            judgement["comparison"] = f"独立の判定理由 {index}"
            add(debate, payload=judgement)
            self.assertEqual(debate.public(), public)
            if index < 5:
                self.assertIsNone(debate.winner())
                self.assertNotIn("judgments.json", render(debate, PHASES, A, N))
        self.assertEqual(debate.winner(), N)
        outputs = render(debate, PHASES, A, N)
        self.assertIn("肯定 2 票・否定 3 票", outputs["result.md"])
        self.assertIn("原文と不一致", outputs["result.md"])
        for index in range(1, 6):
            self.assertIn(f"独立の判定理由 {index}", outputs["result.md"])
        self.assertEqual(len(json.loads(outputs["judgments.json"])), 5)

    def test_no_affirmative_vote_without_established_benefit(self):
        debate = complete_public()
        add(debate, payload=dict(text="比較します。", references=["A-1"]))
        invalid = dict(vote(N), winner=A)
        with self.assertRaisesRegex(ValueError, "すべて不成立"):
            add(debate, payload=invalid)
        add(debate, payload=vote(N))
        self.assertEqual(debate.winner(), N)

    def test_flow_has_target_links_and_escapes_web_content(self):
        debate = complete_public()
        html = render(debate, PHASES, A, N)["flow-sheet.html"]

        class Anchors(HTMLParser):
            def __init__(self):
                super().__init__()
                self.anchors = set()
                self.fragments = set()
                self.tags = set()

            def handle_starttag(self, tag, attrs):
                self.tags.add(tag)
                attrs = dict(attrs)
                if "id" in attrs:
                    self.anchors.add(attrs["id"])
                if attrs.get("href", "").startswith("#"):
                    self.fragments.add(attrs["href"][1:])

        parser = Anchors()
        parser.feed(html)
        self.assertTrue({"A-1.solvency", "R-2", "E-1"} <= parser.fragments <= parser.anchors)
        self.assertNotIn("script", parser.tags)
        self.assertIn("&lt;script&gt;", html)

    def test_cli_serializes_writers_and_preserves_log_on_rejection(self):
        with tempfile.TemporaryDirectory() as temporary:
            session = Path(temporary) / "match"
            log = session / "transcript.jsonl"
            cmd = [sys.executable, str(SKILL / "scripts/debate.py"), str(session)]
            subprocess.run([*cmd, "init", TOPIC], check=True, capture_output=True)

            def submit(side):
                subprocess.run([*cmd, "add", "prepare", "0", side], input="{}", text=True,
                               check=True, capture_output=True)

            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(submit, (A, N)))
            initial = log.read_bytes()
            event_cmd = [*cmd, "add", "opening", "1", A]
            invalid = dict(opening(A), text="あ" * 1501)
            rejected = subprocess.run(event_cmd, input=jsonline(invalid), text=True, capture_output=True)
            self.assertEqual(rejected.returncode, 1)
            self.assertEqual(log.read_bytes(), initial)
            subprocess.run(event_cmd, input=jsonline(opening(A)), text=True, check=True, capture_output=True)
            self.assertTrue(log.read_bytes().startswith(initial))
            debate, _ = load(log)
            self.assertEqual(debate.awaiting()["kind"], "strategy")
            metadata = [record["meta"] for record in [debate.header, *debate.events]]
            self.assertEqual([entry["sequence"] for entry in metadata], [1, 2, 3, 4])
            self.assertEqual(len({entry["id"] for entry in metadata}), len(metadata))
            self.assertTrue(all(entry["timestamp"].endswith("+00:00") for entry in metadata))

    def test_replay_drops_votes_and_resume_keeps_exact_question(self):
        with tempfile.TemporaryDirectory() as temporary:
            original = Path(temporary) / "original"
            original.mkdir()
            debate = new_debate()
            prepare(debate)
            add(debate, payload=opening(A))
            strategy(debate)
            raw_question = dict(text="区切り\u2028を含む質問\nはい・いいえ？", exchange=1, targets=["PLAN"])
            add(debate, payload=raw_question)
            add(debate, kind="restart", actor=A, payload=dict(reason="agent_unavailable"))
            log = original / "transcript.jsonl"
            log.write_text(jsonline(debate.header) + "".join(map(jsonline, debate.events)), encoding="utf-8")
            resumed, _ = load(log)
            self.assertEqual(resumed.awaiting()["kind"], "answer")
            self.assertEqual(resumed.public()["events"][-1]["payload"], raw_question)
            self.assertIn("再生成記録", render(resumed, PHASES, A, N)["transcript.md"])

            debate = complete_public()
            add(debate, payload=dict(text="比較します。", references=["A-1"]))
            add(debate, payload=vote())
            log.write_text(jsonline(debate.header) + "".join(map(jsonline, debate.events)), encoding="utf-8")
            rejudged = Path(temporary) / "rejudged"
            cmd = [sys.executable, str(SKILL / "scripts/debate.py"), str(rejudged), "rejudge", str(original), "--judges"]
            result = subprocess.run([*cmd, "5"], check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(result.stdout)["actors"], ["J1", "J2", "J3", "J4", "J5"])
            shadow, _ = load(rejudged / log.name)
            self.assertFalse(shadow.votes)
            self.assertEqual(shadow.public()["events"], debate.public()["events"])
            rejected = subprocess.run([*cmd[:2], str(Path(temporary) / "invalid"), *cmd[3:], "4"],
                                      capture_output=True, text=True)
            self.assertEqual(rejected.returncode, 1)
            self.assertIn("奇数", rejected.stderr)


if __name__ == "__main__":
    unittest.main()
