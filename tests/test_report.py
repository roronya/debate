"""Tests for the standalone report's data and safe HTML packaging."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_debate import A, N, SKILL, Debate, add, complete_public, jsonline, vote
from debate import stamp
from report import collect, render_report


def finish(judges):
    debate = complete_public(judges)
    add(debate, payload=dict(text="比較します。", references=["R-4", "A-1"]))
    winners = [N, A, N, A, N][:judges]
    for index, winner in enumerate(winners, 1):
        ballot = vote(winner)
        ballot["comparison"] = f"独立の判定理由 {index}"
        add(debate, payload=ballot)
    return debate


def save(session, debate):
    log = session / "transcript.jsonl"
    log.write_text(jsonline(debate.header) + "".join(map(jsonline, debate.events)), encoding="utf-8")
    return log


def contested_plan():
    original = complete_public()
    revised = Debate(deepcopy(original.header))
    for event in deepcopy(original.events):
        if event["kind"] == "attack" and event["actor"] == N:
            challenge = event["payload"]["rebuttals"][0]
            challenge.update(target_id="PLAN", attack_type="logical_refutation")
            challenge.pop("target_evidence_id")
        revised.add(event)
    add(revised, payload=dict(text="比較します。", references=["R-2", "PLAN"]))
    ballot = vote(N)
    ballot["plan_evaluation"] = {"R-2": dict(status="partial", reason="実施時期に制約がある", effect="便益の実現時期に影響する")}
    return revised, ballot


class ReportTest(unittest.TestCase):
    def test_one_and_five_judges_preserve_individual_findings(self):
        for count in (1, 5):
            with self.subTest(count=count), tempfile.TemporaryDirectory() as folder:
                session = Path(folder)
                log = save(session, finish(count))
                before = log.read_bytes()
                report = collect(session, "en")
                self.assertEqual(N, report["winner"])
                ballots = [item["payload"] for item in report["events"] if item["kind"] == "vote"]
                self.assertEqual(count, len(ballots))
                self.assertEqual(count, len({v["comparison"] for v in ballots}))
                if count == 5:
                    self.assertEqual({"failed", "established"}, {v["issues"]["A-1"]["status"] for v in ballots})
                self.assertFalse(any(e["kind"] in {"prepare", "strategy", "restart"} for e in report["events"]))
                self.assertEqual(before, log.read_bytes())
                html = render_report(session, "en")
                self.assertIn('<html lang="en">', html)
                self.assertIn("Content-Security-Policy", html)
                self.assertIn("S-0004", html)

    def test_ballots_are_hidden_until_all_judges_vote(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            debate = complete_public(3)
            add(debate, payload=dict(text="比較します。", references=["R-4", "A-1"]))
            reason = "未公開の個別判定理由"
            add(debate, payload=dict(vote(N), comparison=reason))
            save(session, debate)
            data = collect(session, "ja")
            self.assertIsNone(data["winner"])
            self.assertFalse(any(event["kind"] == "vote" for event in data["events"]))
            self.assertNotIn(reason, render_report(session))

            add(debate, payload=vote(A))
            add(debate, payload=vote(N))
            save(session, debate)
            self.assertEqual(N, collect(session, "ja")["winner"])
            self.assertIn(reason, render_report(session))

    def test_missing_and_malformed_records_use_backups_without_declaring_a_winner(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            (session / "evidence.jsonl").write_text(jsonline({"id":"E-8", "source":{"title":"保全資料"}}))
            (session / "judgments.json").write_text(json.dumps({"J1":vote()}))
            data = collect(session, "ja")
            self.assertTrue(data["incomplete"])
            self.assertIsNone(data["winner"])
            self.assertFalse(data["events"])
            self.assertEqual(data["backupEvidence"][0]["id"], "E-8")
            self.assertNotIn("J1", render_report(session).split('<script id="report-data" type="application/json">', 1)[1].split("</script>", 1)[0])

            log = save(session, finish(1))
            with log.open("a", encoding="utf-8") as handle:
                handle.write('{"kind":"attack","payload":{"text":NaN}}\n{"kind":')
            broken = collect(session, "ja")
            self.assertTrue(broken["incomplete"])
            self.assertEqual(2, broken["malformed"])
            self.assertIsNone(broken["winner"])
            self.assertTrue(any(e["kind"] == "opening" for e in broken["events"]))
            self.assertIn("保全資料", render_report(session))

    def test_untrusted_markup_cannot_terminate_the_data_element(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            debate = finish(1)
            stimulus = '</script><img src=x onerror="alert(1)"> & data'
            debate.header["topic"] = stimulus
            save(session, debate)
            result = render_report(session)
            self.assertNotIn(stimulus, result)
            opening = '<script id="report-data" type="application/json">'
            embedded = result.split(opening, 1)[1].split("</script>", 1)[0]
            self.assertEqual(stimulus, json.loads(embedded)["header"]["topic"])

    def test_english_report_checks_public_translations_before_writing(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            source = "原文の抜粋"
            (session / "evidence.jsonl").write_text(jsonline({
                "id": "E-1", "excerpt": source,
                "source": {"title": "Example", "uri": "https://example.org/資料"},
            }), encoding="utf-8")
            command = [sys.executable, str(SKILL / "scripts/report.py"), str(session)]
            template = subprocess.run([*command, "--translation-template"], check=True,
                                      capture_output=True, text=True)
            self.assertEqual({source: None}, json.loads(template.stdout))
            output = session / "report.html"
            output.write_text("Previous report", encoding="utf-8")

            translations = session / "report-translations.en.json"
            translations.write_text(jsonline({source: "Excerpt 原文"}), encoding="utf-8")
            rejected = subprocess.run([*command, "--require-english"], capture_output=True, text=True)
            self.assertNotEqual(0, rejected.returncode)
            self.assertIn("1 English translations missing or incomplete", rejected.stderr)
            self.assertEqual("Previous report", output.read_text(encoding="utf-8"))

            malicious = 'Translated </script><img src=x onerror="alert(1)">'
            translations.write_text(jsonline({source: malicious}), encoding="utf-8")
            subprocess.run([*command, "--lang", "en", "--require-english"],
                           check=True, capture_output=True)
            html = output.read_text(encoding="utf-8")
            self.assertIn("<title>Debate report</title>", html)
            self.assertIn("<noscript>This report requires JavaScript.</noscript>", html)
            self.assertNotIn(malicious, html)
            self.assertEqual({source: malicious}, collect(session, "en")["translations"])

    def test_plan_attack_requires_findings_for_new_votes_and_replays_older_votes(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            debate, ballot = contested_plan()
            save(session, debate)
            engine = [sys.executable, str(SKILL / "scripts/debate.py"), str(session), "add", "vote", "11", "J1"]
            rejected = subprocess.run(engine, input=jsonline(vote(N)), text=True, capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("plan_evaluation", rejected.stderr)
            mismatched = dict(ballot, plan_evaluation={"R-1": ballot["plan_evaluation"]["R-2"]})
            rejected = subprocess.run(engine, input=jsonline(mismatched), text=True, capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            subprocess.run(engine, input=jsonline(ballot), text=True, check=True, capture_output=True)
            data = collect(session, "ja")
            self.assertEqual(N, data["winner"])
            self.assertEqual(ballot["plan_evaluation"], data["events"][-1]["payload"]["plan_evaluation"])

            add(debate, payload=vote(N))
            save(session, debate)
            legacy = collect(session, "ja")
            self.assertEqual(N, legacy["winner"])
            self.assertNotIn("plan_evaluation", legacy["events"][-1]["payload"])

    def test_archived_audio_records_allow_text_reports_but_cannot_be_added(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            debate = finish(1)
            debate.header["meta"] = stamp(1)
            log = save(session, debate)
            original = log.read_text(encoding="utf-8")
            payload = {"filename": "audio-digest.wav"}
            (session / payload["filename"]).write_bytes(b"RIFFtest")
            (session / "overview-summary.json").write_text(jsonline({
                "ja": ["判定の総評"],
                "reflection": {
                    "ja": {"affirmative": ["肯定側への具体的な助言"], "skill": ["進行の改善案"]},
                    "en": {"skill": ["A proposal to improve moderation"]},
                },
            }), encoding="utf-8")

            engine = [sys.executable, str(SKILL / "scripts/debate.py"), str(session)]
            kind = "audio_digest_generated"
            phase = debate.judging_phase
            rejected = subprocess.run([*engine, "add", kind, str(phase), "moderator"],
                                      input=jsonline(payload), text=True, capture_output=True)
            self.assertNotEqual(0, rejected.returncode)
            self.assertIn("音声登録は廃止", rejected.stderr)
            self.assertEqual(original, log.read_text(encoding="utf-8"))

            historical = dict(kind=kind, phase=phase, actor="moderator", payload=payload,
                              meta=stamp(len(debate.events) + 2))
            archived = original + jsonline(historical)
            log.write_text(archived, encoding="utf-8")
            validated = subprocess.run([*engine, "validate"], check=True, capture_output=True, text=True)
            self.assertEqual("complete", json.loads(validated.stdout)["kind"])
            public = subprocess.run([*engine, "public"], check=True, capture_output=True, text=True)
            self.assertFalse(any(event["kind"] == kind for event in json.loads(public.stdout)["events"]))
            subprocess.run([sys.executable, str(SKILL / "scripts/report.py"), str(session)],
                           check=True, capture_output=True)
            html = (session / "report.html").read_text(encoding="utf-8")
            self.assertNotIn("data:audio/", html)
            self.assertNotIn("<audio", html)
            self.assertIn("判定の総評", html)
            data = collect(session, "ja")
            self.assertEqual(N, data["winner"])
            self.assertIn("肯定側への具体的な助言", data["translations"])
            self.assertNotIn("進行の改善案", data["translations"])
            self.assertEqual(["A proposal to improve moderation"],
                             data["summary"]["reflection"]["en"]["skill"])
            self.assertEqual(archived, log.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
