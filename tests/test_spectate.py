"""Public projection, loopback HTTP, and completion behavior."""
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from test_debate import A, N, SKILL, add, complete_public, jsonline, new_debate, vote
from report import collect
from spectate import Server, project, publish_completed


def observation(debate, kind, actor="moderator", **payload):
    event = dict(kind=kind, phase=debate.awaiting()["phase"], actor=actor, payload=payload)
    debate.add(event)


def journal(debate):
    return (jsonline(debate.header) + "".join(map(jsonline, debate.events))).encode()


@contextmanager
def spectator(session, publish=False):
    with Server(session, 0, 100, "ja") as server:
        stop = threading.Event()
        serving = threading.Thread(target=server.serve_forever)
        serving.start()
        publisher = threading.Thread(target=publish_completed, args=(server, stop))
        if publish:
            publisher.start()
        try:
            yield server
        finally:
            stop.set()
            server.shutdown()
            serving.join()
            if publish:
                publisher.join()


def get(server, path, headers=None):
    connection = http.client.HTTPConnection(*server.server_address, timeout=2)
    try:
        connection.request("GET", path, headers=headers or {})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


class SpectatorTest(unittest.TestCase):
    def test_committed_records_and_derived_sequences(self):
        debate = new_debate()
        observation(debate, "research_started", A)
        observation(debate, "research_completed", A, start_line=2, queries_used=0,
                    limit_reached=False, source_fetch_failures=0)
        latest = project(journal(debate))
        self.assertEqual(latest["state"]["phase"], 0)
        self.assertEqual([e["type"] for e in latest["updates"]],
                         ["DEBATE_STARTED", "RESEARCH_STARTED", "RESEARCH_COMPLETED"])
        observation(debate, "error")
        self.assertEqual(project(journal(debate))["state"]["status"], "interrupted")
        observation(debate, "resume")
        resumed = project(journal(debate))
        self.assertEqual(resumed["updates"][-1]["type"], "DEBATE_RESUMED")
        self.assertEqual(resumed["state"]["status"], "live")
        self.assertEqual(project(journal(debate) + b'{"unfinished":'), resumed)
        self.assertEqual(len({e["id"] for e in resumed["updates"]}), len(resumed["updates"]))

        debate = complete_public()
        phases = project(journal(debate))
        stages = phases["updates"]
        for kind in ("QUESTION_ASKED", "QUESTION_ANSWERED", "EVIDENCE_SUBMITTED", "DEFENSE_PRESENTED"):
            self.assertIn(kind, [e["type"] for e in stages])
        self.assertEqual([e["phase"] for e in stages if e["type"] == "PHASE_STARTED"], list(range(1,11)))
        self.assertEqual([e["phase"] for e in stages if e["type"] == "PHASE_COMPLETED"], list(range(1,10)))
        self.assertEqual([e["sequence"] for e in stages], list(range(1,len(stages)+1)))

    def test_loopback_allowlist_delta_and_embargo(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            log = session / "transcript.jsonl"
            debate = complete_public(3)
            add(debate, payload=dict(text="比較します。", references=["A-1"]))
            observation(debate, "judge_started", "J1")
            secret = vote(N)
            secret["comparison"] = "独立評決・公開前の内容"
            add(debate, payload=secret)
            log.write_bytes(journal(debate))
            (session / "private.txt").write_text("private", encoding="utf-8")
            (session / "private.wav").write_bytes(b"RIFFprivate")
            (session / "judgments.json").write_text(json.dumps({"J1":secret}), encoding="utf-8")

            with spectator(session) as server:
                self.assertEqual(server.server_address[0], "127.0.0.1")
                status, raw = get(server, "/events")
                first = json.loads(raw)
                self.assertEqual(status, 200)
                self.assertEqual(first["state"]["judged"], 1)
                self.assertEqual(first["state"]["startedJudges"], 1)
                self.assertEqual(first["state"]["status"], "judging")
                self.assertIsNone(first["audio"])
                self.assertNotIn(secret["comparison"].encode(), raw)
                self.assertNotIn(b'"J1"', raw)
                self.assertFalse(any(item["kind"] == "vote" for item in collect(session,"ja")["events"]))
                for path in ("/transcript.jsonl", "/private.txt", "/private.wav", "/%2E%2E/private.txt",
                             "/judgments.json", "/report.html"):
                    self.assertEqual(404, get(server, path)[0])
                self.assertEqual(403, get(server, "/", {"Host":"example.org"})[0])
                self.assertEqual(403, get(server, "/events", {"Sec-Fetch-Site":"cross-site"})[0])
                self.assertEqual(400, get(server, "/events?after=-1")[0])
                self.assertNotIn(secret["comparison"].encode(), get(server, "/")[1])

                url = f"/events?after={first['cursor']}&stream={first['stream']}"
                log.write_bytes(journal(debate) + b'{"kind":"vote"')
                self.assertFalse(json.loads(get(server, url)[1])["updates"])
                add(debate, payload=vote(A))
                add(debate, payload=vote(N))
                log.write_bytes(journal(debate))
                later = json.loads(get(server, url)[1])
                self.assertEqual(later["winner"], N)
                self.assertEqual(later["state"]["status"], "complete")
                votes = [e for e in later["updates"] if e["type"] == "JUDGMENT_ISSUED"]
                self.assertEqual([e["actor"] for e in votes], ["J1","J2","J3"])
                self.assertEqual(votes[0]["speech"]["payload"]["comparison"], secret["comparison"])
                self.assertEqual(later["updates"][-1]["type"], "DEBATE_COMPLETED")
                self.assertFalse(json.loads(get(server, f"/events?after={later['cursor']}&stream={later['stream']}")[1])["updates"])
                self.assertEqual(len(json.loads(get(server,"/events")[1])["updates"]), later["cursor"])

    def test_real_writer_stamps_events_and_server_generates_completed_report(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            engine = [sys.executable, str(SKILL/"scripts/debate.py"), str(session)]
            subprocess.run([*engine,"init","観戦テスト"], check=True, capture_output=True)
            subprocess.run([*engine,"add","research_started","0",A], input="{}", text=True,
                           check=True, capture_output=True)
            log = session/"transcript.jsonl"
            header, observed = map(json.loads, log.read_text().splitlines())
            self.assertEqual(header["meta"]["sequence"], 1)
            self.assertEqual(observed["meta"]["sequence"], 2)
            self.assertNotEqual(header["meta"]["id"], observed["meta"]["id"])
            self.assertIn("+00:00", observed["meta"]["timestamp"])
            self.assertTrue(project(log.read_bytes())["updates"][-1]["timestamp"])

            debate = complete_public()
            add(debate, payload=dict(text="比較します。", references=["A-1"]))
            log.write_bytes(journal(debate))
            with spectator(session, publish=True) as server:
                add(debate, payload=vote(N))
                log.write_bytes(journal(debate))
                (session/"audio-digest.wav").write_bytes(b"RIFFpublic")
                subprocess.run([*engine,"add","audio_digest_generated","11","moderator"],
                               input='{"filename":"audio-digest.wav"}', text=True, check=True, capture_output=True)
                payload = json.loads(get(server,"/events")[1])
                self.assertEqual(payload["updates"][-1]["type"], "AUDIO_DIGEST_GENERATED")
                self.assertTrue(payload["audio"].startswith("data:audio/wav;"))
                deadline = time.monotonic() + 4
                output = session/"report.html"
                while time.monotonic() < deadline:
                    if output.exists() and "data:audio/wav;" in output.read_text():
                        break
                    time.sleep(.025)
                self.assertTrue(output.exists())
                html = output.read_text()
                self.assertIn("data:audio/wav;", html)
                self.assertNotIn('fetch("events?', html)

    def test_mobile_paths_require_token_and_report_requires_final_result(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)
            log = session / "transcript.jsonl"
            debate = complete_public()
            add(debate, payload=dict(text="比較します。", references=["A-1"]))
            log.write_bytes(journal(debate))
            with spectator(session) as server:
                prefix = server.path_prefix = "/viewer-token"
                for path in ("/", "/events", "/report.html", f"{prefix}/transcript.jsonl", f"{prefix}123/"):
                    self.assertEqual(get(server, path)[0], 404)
                status, live = get(server, f"{prefix}/")
                self.assertEqual(status, 200)
                self.assertIn(b'fetch("events?"', live)
                self.assertIn(b'href="report.html"', live)
                self.assertEqual(get(server, f"{prefix}/events")[0], 200)
                self.assertEqual(get(server, f"{prefix}/report.html")[0], 404)

                add(debate, payload=vote(N))
                log.write_bytes(journal(debate))
                (session / "overview-summary.json").write_text('{"ja":["判定の総評"]}', encoding="utf-8")
                status, report = get(server, f"{prefix}/report.html")
                self.assertEqual(status, 200)
                self.assertIn("判定の総評".encode(), report)
                self.assertIn(b'"winner": "negative"', report)
                self.assertNotIn(b'fetch("events?', report)


if __name__ == "__main__":
    unittest.main()
