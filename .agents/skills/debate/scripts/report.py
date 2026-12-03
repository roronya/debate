"""Generate an offline HTML report from a debate session without changing its records."""
import argparse
import base64
import json
from pathlib import Path
import sys

from debate import Debate, DIGEST_TYPES, KO_SHIEN_PHASES, PHASES, atomic_write

ASSETS = Path(__file__).resolve().parents[1] / "assets"
PUBLIC = {"opening", "question", "answer", "stop", "attack", "defense", "summary", "rebuttal", "ruling", "vote"}



def invalid_constant(value):
    raise ValueError(f"Invalid JSON constant: {value}")


def records(path):
    if not path.is_file():
        return [], None
    good, missing = [], 0
    for line, text in enumerate(path.read_text(encoding="utf-8", errors="replace").split("\n"), 1):
        if not text.strip():
            continue
        try:
            item = json.loads(text, parse_constant=invalid_constant)
            if not isinstance(item, dict):
                raise ValueError()
            good.append((line, item))
        except ValueError:
            missing += 1
    return good, missing


def digest(session):
    for stem in ("audio-digest", "digest", "audio_digest"):
        for suffix, mime in DIGEST_TYPES.items():
            path = session / f"{stem}.{suffix}"
            encoded = audio_data(path, mime)
            if encoded:
                return encoded
    available = [p for p in session.iterdir() if p.suffix.lower().lstrip(".") in DIGEST_TYPES
                 and p.is_file() and not p.is_symlink()]
    if len(available) == 1:
        path = available[0]
        return audio_data(path, DIGEST_TYPES[path.suffix.lower()[1:]])
    return None


def audio_data(path, mime):
    if path.is_symlink() or not path.is_file():
        return None
    try:
        payload = path.read_bytes()
    except OSError:
        return None
    if payload:
        return f"data:{mime};base64," + base64.b64encode(payload).decode("ascii")
    return None


def speech_record(item, line):
    fields = ("kind", "phase", "actor", "payload")
    return dict({key: item[key] for key in fields if key in item}, id=f"S-{line:04d}")


def overview_summary(session):
    path = session / "overview-summary.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def collect(session, language):
    lines, malformed = records(session / "transcript.jsonl")
    header = next((item for _, item in lines if item.get("kind") == "start"), {})
    events = [speech_record(item, line) for line, item in lines
              if isinstance(item.get("kind"), str) and item["kind"] in PUBLIC]
    winner = None
    incomplete = False
    registered_audio = None
    try:
        if malformed or not lines or lines[0][1].get("kind") != "start":
            raise ValueError("Missing or damaged transcript")
        debate = Debate(header)
        for _, item in lines[1:]:
            debate.add(item, replay=True)
        winner = debate.winner()
        registered_audio = debate.audio_digest
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        incomplete = True

    fallback_evidence = []
    if incomplete:
        evidence_rows, _ = records(session / "evidence.jsonl")
        fallback_evidence = [item for _, item in evidence_rows]
    if winner is None:
        events = [event for event in events if event["kind"] != "vote"]
    audio = None
    if winner and registered_audio:
        audio = audio_data(session / registered_audio, DIGEST_TYPES[registered_audio.rsplit(".", 1)[1]])
    elif winner and "meta" not in header:
        audio = digest(session)  # Keep the original audio convention for archived reports.
    return {
        "summary": overview_summary(session) if winner else {},
        "language": language, "header": header, "events": events, "winner": winner,
        "phaseLabels": [item[2] for item in (KO_SHIEN_PHASES if header.get("version") == 2 else PHASES)], "incomplete": incomplete,
        "malformed": malformed, "backupEvidence": fallback_evidence,
        "audio": audio,
    }


def render_report(session, language="ja"):
    return render_html(collect(session, language), language)


def render_html(data, language, live=False):
    settings = json.dumps(data, ensure_ascii=False, allow_nan=False)
    connect = "connect-src 'self'; " if live else ""
    client = ((ASSETS / "spectate.js").read_text(encoding="utf-8") if live else "")
    # The script element is a raw-text HTML context, including for JSON.
    settings = settings.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return (
        "<!doctype html>\n"
        f'<html lang="{language}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="referrer" content="no-referrer">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src data:; "
        + connect + "base-uri 'none'; form-action 'none'\">"
        "<title>ディベートレポート · Debate report</title><style>"
        + (ASSETS / "report.css").read_text(encoding="utf-8")
        + '</style></head><body><main id="report"></main>'
        '<noscript>このレポートの閲覧にはJavaScriptが必要です。 This report requires JavaScript.</noscript>'
        '<script id="report-data" type="application/json">' + settings + "</script><script>"
        + (ASSETS / "report.js").read_text(encoding="utf-8") + "\n" + client + "</script></body></html>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path, help="directory containing transcript.jsonl")
    parser.add_argument("--lang", choices=("ja", "en"), default="ja")
    args = parser.parse_args()
    if not args.session.is_dir():
        parser.error("session directory not found")
    output = args.session / "report.html"
    try:
        atomic_write(output, render_report(args.session, args.lang))
    except (OSError, ValueError) as error:
        sys.exit(f"report: {error}")
    print(output)


if __name__ == "__main__":
    main()
