"""Serve the public debate projection and completed report in a browser."""
import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address, IPv4Network
import json
import math
import os
from secrets import token_urlsafe
from socketserver import TCPServer
from pathlib import Path
import threading
from urllib.parse import parse_qs, urlsplit

from debate import Debate, DIGEST_TYPES, atomic_write
from report import audio_data, invalid_constant, overview_summary, render_html, render_report, speech_record

PRIVATE_NETWORKS = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")))

SPEECH_TYPES = {
    "opening": "ARGUMENT_PRESENTED", "question": "QUESTION_ASKED", "answer": "QUESTION_ANSWERED",
    "stop": "QUESTIONS_COMPLETED", "attack": "REBUTTAL_PRESENTED", "defense": "DEFENSE_PRESENTED",
    "summary": "SUMMARY_PRESENTED",
}


def project(raw):
    """Replay only committed lines and derive a stable, public sequence from them."""
    lines = raw.split(b"\n")[:-1]
    if not lines:
        return None

    def parse(line):
        return json.loads(line.decode("utf-8"), parse_constant=invalid_constant)

    header = parse(lines[0])
    debate = Debate(header)
    stream = header.get("meta", {}).get("id") or sha256(lines[0]).hexdigest()
    updates, ballots = [], []
    judges_started = set()

    def emit(kind, record, source, phase=None, actor=None, **extra):
        metadata = record.get("meta", {})
        sequence = len(updates) + 1
        updates.append(dict(
            id=f"{metadata.get('id', f'{stream}-{source}')}/{kind}/{sequence}",
            sequence=sequence, sourceSequence=source, type=kind,
            timestamp=metadata.get("timestamp", header["created_at"] if source == 1 else None),
            phase=record.get("phase", 0) if phase is None else phase, actor=actor, **extra,
        ))

    emit("DEBATE_STARTED", header, 1)
    completed_at = None
    for source, line in enumerate(lines[1:], 2):
        record = parse(line)
        before = debate.awaiting()
        was_interrupted = debate.interrupted
        debate.add(record, replay=True)
        after = debate.awaiting()
        kind, actor = record["kind"], record["actor"]
        if was_interrupted and not debate.interrupted:
            emit("DEBATE_RESUMED", record, source)
        if kind in SPEECH_TYPES or kind in ("rebuttal", "ruling"):
            emit(SPEECH_TYPES.get(kind, "PUBLIC_SPEECH"), record, source, actor=actor, speech=speech_record(record, source))
            for evidence in record["payload"].get("evidence", []):
                emit("EVIDENCE_SUBMITTED", record, source, actor=actor, evidenceId=evidence["id"])
        elif kind == "vote":
            ballots.append((record, source))
            # The public feed gives only an aggregate count until the entire panel finishes.
            emit("JUDGE_PROGRESS", record, source, count=len(ballots))
        elif kind == "judge_started":
            if actor not in judges_started:
                judges_started.add(actor)
                emit("JUDGE_STARTED", record, source)
        elif kind in ("research_started", "research_completed"):
            emit(kind.upper(), record, source, actor=actor)
        elif kind == "error":
            emit("ERROR_OCCURRED", record, source)
        elif kind == "audio_digest_generated":
            emit("AUDIO_DIGEST_GENERATED", record, source)

        if before["phase"] != after["phase"]:
            if 1 <= before["phase"] < debate.judging_phase:
                emit("PHASE_COMPLETED", record, source, phase=before["phase"])
            if 1 <= after["phase"] < debate.judging_phase:
                emit("PHASE_STARTED", record, source, phase=after["phase"])
            if after["phase"] == debate.judging_phase:
                emit("JUDGING_STARTED", record, source, phase=debate.judging_phase)
        if before["kind"] != "complete" and after["kind"] == "complete":
            for vote, number in ballots:
                emit("JUDGMENT_ISSUED", vote, number, actor=vote["actor"], speech=speech_record(vote, number))
            emit("DEBATE_COMPLETED", record, source, phase=debate.judging_phase)
            completed_at = record.get("meta", {}).get("timestamp")

    phase = debate.awaiting()["phase"]
    winner = debate.winner()
    status = "complete" if winner else "interrupted" if debate.interrupted else "judging" if phase == debate.judging_phase else "live"
    live_state = dict(status=status, phase=phase, completedPhases=max(0, min(len(debate.phases), phase - 1)),
                      judged=len(ballots), judgeCount=header["config"]["judges"],
                      startedJudges=max(len(judges_started), len(ballots)),
                      startedAt=header["created_at"], completedAt=completed_at,
                      lastEventAt=next((event["timestamp"] for event in reversed(updates) if event["timestamp"]), None))
    # Client-facing data is constructed from a narrow list, never from fallback files.
    public_header = {field: header[field] for field in ("topic", "conditions", "common_urls", "created_at")}
    return dict(stream=stream, updates=updates, state=live_state, winner=winner, header=public_header,
                phase_labels=[item[2] for item in debate.phases], audio_name=debate.audio_digest)


class Feed:
    def __init__(self, session, interval, language):
        self.session = session
        self.interval = interval
        self.language = language
        self.lock = threading.Lock()
        self.snapshot = None
        self.signature = None

    def read(self):
        log = self.session / "transcript.jsonl"
        with self.lock:
            with log.open("rb") as handle:
                # The writer replaces the log atomically. Use metadata for this opened inode.
                identity = os.fstat(handle.fileno())
                signature = (identity.st_ino, identity.st_size, identity.st_mtime_ns)
                if signature == self.signature:
                    return self.snapshot
                projected = project(handle.read())
            if projected is None:
                return self.snapshot
            projected["audio"] = None
            if projected["audio_name"]:
                filename = projected["audio_name"]
                projected["audio"] = audio_data(self.session / filename, DIGEST_TYPES[filename.rsplit(".", 1)[1]])
            self.snapshot = projected
            self.signature = signature
            return projected

    def page(self, snapshot):
        payload = dict(language=self.language, header=snapshot["header"], events=[],
                       phaseLabels=snapshot["phase_labels"], winner=None, audio=None,
                       live={"interval": self.interval, "stream": snapshot["stream"], "state": snapshot["state"],
                             "reportAvailable": True})
        return render_html(payload, self.language, live=True)

    def report(self, snapshot):
        payload = dict(language=self.language, header=snapshot["header"],
                       phaseLabels=snapshot["phase_labels"], winner=snapshot["winner"],
                       events=[update["speech"] for update in snapshot["updates"] if "speech" in update],
                       audio=snapshot["audio"], summary=overview_summary(self.session))
        return render_html(payload, self.language)

    def events(self, snapshot, stream, after):
        updates = snapshot["updates"]
        reset = stream != snapshot["stream"] or after > len(updates)
        selected = updates if reset else updates[after:]
        return dict(stream=snapshot["stream"], cursor=len(updates), reset=reset,
                    updates=selected, state=snapshot["state"], winner=snapshot["winner"],
                    header=snapshot["header"] if reset else None,
                    audio=snapshot["audio"] if reset or any(e["type"] == "AUDIO_DIGEST_GENERATED" for e in selected) else None)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, session, port, interval, language, listen="127.0.0.1"):
        self.feed = Feed(session, interval, language)
        self.path_prefix = "" if listen == "127.0.0.1" else f"/{token_urlsafe(24)}"
        super().__init__((listen, port), Handler)

    def server_bind(self):
        # HTTPServer's normal bind performs a reverse DNS lookup.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, content_type):
        content = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        host = self.server.server_name
        if self.headers.get("Host") not in (f"{host}:{self.server.server_port}", host):
            self.send_error(403)
            return
        try:
            target = urlsplit(self.path)
        except ValueError:
            self.send_error(400)
            return
        prefix = self.server.path_prefix
        if target.scheme or target.netloc or not target.path.startswith(prefix + "/"):
            self.send_error(404)
            return
        path = target.path[len(prefix):]
        if path not in ("/", "/events", "/report.html"):
            self.send_error(404)
            return
        if path == "/events" and self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.send_error(403)
            return
        try:
            snapshot = self.server.feed.read()
        except (ValueError, KeyError, TypeError, RecursionError, OSError):
            self.send_error(503, "Event log temporarily unavailable")
            return
        if not snapshot:
            self.send_error(503, "Waiting for the first committed event")
            return
        if path == "/":
            self.send(200, self.server.feed.page(snapshot), "text/html; charset=utf-8")
        elif path == "/report.html":
            if not snapshot["winner"]:
                self.send_error(404, "Report available after the result is final")
                return
            try:
                report = self.server.feed.report(snapshot)
            except (ValueError, OSError):
                self.send_error(503, "Report temporarily unavailable")
                return
            self.send(200, report, "text/html; charset=utf-8")
        else:
            try:
                query = parse_qs(target.query, max_num_fields=4)
                after = int(query.get("after", ["0"])[0])
                if after < 0:
                    raise ValueError()
            except ValueError:
                self.send_error(400, "Invalid cursor")
                return
            result = self.server.feed.events(snapshot, query.get("stream", [""])[0], after)
            self.send(200, json.dumps(result, ensure_ascii=False), "application/json; charset=utf-8")

    def log_message(self, *_):
        pass


def publish_completed(server, stop):
    """Generate the offline file separately from both HTTP requests and the debate writer."""
    published = None
    while not stop.is_set():
        try:
            snapshot = server.feed.read()
            if snapshot and snapshot["winner"]:
                revision = (snapshot["stream"], len(snapshot["updates"]))
                if revision != published:
                    session = server.feed.session
                    atomic_write(session / "report.html", render_report(session, server.feed.language))
                    published = revision
        except (ValueError, KeyError, TypeError, OSError):
            pass  # The match and the server continue; try again on the next poll.
        stop.wait(server.feed.interval / 1000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    parser.add_argument("--port", type=int, default=8765, help="use 0 for an available port")
    parser.add_argument("--listen", type=IPv4Address, default="127.0.0.1",
                        help="private IPv4 address for a token-protected viewing URL")
    parser.add_argument("--interval", type=float, default=1, help="poll interval in seconds")
    parser.add_argument("--lang", choices=("ja", "en"), default="ja")
    args = parser.parse_args()
    if not args.session.is_dir() or not (args.session / "transcript.jsonl").is_file():
        parser.error("initialize the session before starting the spectator server")
    if not math.isfinite(args.interval) or not 0.1 <= args.interval <= 60:
        parser.error("--interval must be between 0.1 and 60 seconds")
    if str(args.listen) != "127.0.0.1" and not any(args.listen in network for network in PRIVATE_NETWORKS):
        parser.error("--listen must be 127.0.0.1 or a private IPv4 address")
    with Server(args.session, args.port, round(args.interval * 1000), args.lang, str(args.listen)) as server:
        print(f"http://{server.server_name}:{server.server_port}{server.path_prefix}/", flush=True)
        stop = threading.Event()
        publisher = threading.Thread(target=publish_completed, args=(server, stop), daemon=True)
        publisher.start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            publisher.join()


if __name__ == "__main__":
    main()
