"""Generate an offline HTML report from a debate session without changing its records."""
import argparse
import json
from pathlib import Path
import re
import sys

from debate import AXES, Debate, JUDGE_TASKS, KO_SHIEN_PHASES, PHASES, atomic_write

ASSETS = Path(__file__).resolve().parents[1] / "assets"
PUBLIC = {"opening", "question", "answer", "stop", "attack", "defense", "summary", "rebuttal", "ruling", "vote"}
JAPANESE = re.compile(r"[\u3005\u3040-\u30ff\u31f0-\u31ff\u3400-\u9fff\uf900-\ufaff\uff66-\uff9f\U00020000-\U000323af]")
TASK_TRANSLATIONS = dict(zip(JUDGE_TASKS, (
    "Causality and the scope of the evidence",
    "Comparison with the status quo and conditions for implementation",
    "Magnitude, distribution, and timing of impacts",
    "How rebuttals and responses change what was established",
    "How uncertainty affects the weighing of arguments",
), strict=True))
PAGE_TEXT = {
    "ja": ("ディベートレポート", "このレポートの閲覧にはJavaScriptが必要です。"),
    "en": ("Debate report", "This report requires JavaScript."),
}
REFLECTION_GROUPS = ("affirmative", "negative", "topic", "skill")
TEXT_FIELDS = {
    "topic", "conditions", "text", "definition", "implementation", "label",
    "claim", "content", "warrant", "weighing", "rule", "passage", "effect",
    "title", "author", "publisher", "published_at", "retrieved_at", "location",
    "excerpt", "context", "comparison", "uncertainties", "criterion", "reason",
    "focus", "opposing_argument", "flip_condition", "tasks", "evidence", "clash",
    "magnitude", "likelihood", "timeframe", "query", "finding", *AXES,
}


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


def speech_record(item, line):
    fields = ("kind", "phase", "actor", "payload")
    return dict({key: item[key] for key in fields if key in item}, id=f"S-{line:04d}")


def overview_summary(session):
    path = session / "overview-summary.json"
    summary = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(summary, dict):
        return {}
    reflection = summary.get("reflection")
    groups = {lang: reflection.get(lang, {}) if isinstance(reflection, dict) else {}
              for lang in PAGE_TEXT}
    return {
        "ja": paragraphs(summary, "ja"),
        "en": english_paragraphs(paragraphs(summary, "ja"), paragraphs(summary, "en")),
        "reflection": {
            "ja": {group: paragraphs(groups["ja"], group) for group in REFLECTION_GROUPS},
            "en": {group: english_paragraphs(paragraphs(groups["ja"], group),
                                             paragraphs(groups["en"], group))
                   for group in REFLECTION_GROUPS},
        },
    }


def paragraphs(section, key):
    values = section.get(key) if isinstance(section, dict) else None
    return values if isinstance(values, list) else []


def english_text(value):
    return isinstance(value, str) and bool(value.strip()) and not JAPANESE.search(value)


def japanese_texts(value, field=None):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from japanese_texts(child, key)
    if isinstance(value, list):
        for child in value:
            yield from japanese_texts(child, field)
    if field in TEXT_FIELDS and isinstance(value, str) and JAPANESE.search(value):
        yield value


def english_paragraphs(japanese, english):
    return [
        english[i] if i < len(english) and english_text(english[i]) else paragraph
        for i, paragraph in enumerate(japanese)
    ] + [text for text in english[len(japanese):] if isinstance(text, str)]


def report_translations(session, header, events, evidence, summary):
    path = session / "report-translations.en.json"
    saved = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(saved, dict):
        raise ValueError(f"{path.name} must map source strings to translations")
    public = [{"topic": header.get("topic"), "conditions": header.get("conditions")},
              events, evidence]
    required = dict.fromkeys(japanese_texts(public))
    english_reflection = summary.get("reflection", {}).get("en", {})
    summary_text = [*summary.get("en", []), *(p for group in english_reflection.values() for p in group)]
    for text in summary_text:
        if isinstance(text, str) and JAPANESE.search(text):
            required[text] = None
    for text in required:
        translation = TASK_TRANSLATIONS.get(text, saved.get(text))
        if english_text(translation):
            required[text] = translation
    return required


def clash_summary(session):
    try:
        summary = json.loads((session / "clash-summary.json").read_text(encoding="utf-8"),
                             parse_constant=invalid_constant)
    except (OSError, ValueError):
        return {}
    return summary if isinstance(summary, dict) else {}


def collect(session, language):
    lines, malformed = records(session / "transcript.jsonl")
    header = next((item for _, item in lines if item.get("kind") == "start"), {})
    events = [speech_record(item, line) for line, item in lines
              if isinstance(item.get("kind"), str) and item["kind"] in PUBLIC]
    winner = None
    incomplete = False
    try:
        if malformed or not lines or lines[0][1].get("kind") != "start":
            raise ValueError("Missing or damaged transcript")
        debate = Debate(header)
        for _, item in lines[1:]:
            debate.add(item, replay=True)
        winner = debate.winner()
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        incomplete = True

    fallback_evidence = []
    if incomplete:
        evidence_rows, _ = records(session / "evidence.jsonl")
        fallback_evidence = [item for _, item in evidence_rows]
    if winner is None:
        events = [event for event in events if event["kind"] != "vote"]
    summary = overview_summary(session) if winner else {}
    return {
        "summary": summary,
        "translations": report_translations(session, header, events, fallback_evidence, summary),
        "clashSummary": clash_summary(session) if winner else {},
        "language": language, "header": header, "events": events, "winner": winner,
        "phaseLabels": [item[2] for item in (KO_SHIEN_PHASES if header.get("version") == 2 else PHASES)], "incomplete": incomplete,
        "malformed": malformed, "backupEvidence": fallback_evidence,
    }


def render_report(session, language="ja", require_english=False):
    data = collect(session, language)
    missing = sum(value is None for value in data["translations"].values())
    if require_english and missing:
        raise ValueError(f"{missing} English translations missing or incomplete. Run --translation-template.")
    return render_html(data, language)


def render_html(data, language):
    title, noscript = PAGE_TEXT[language]
    settings = json.dumps(data, ensure_ascii=False, allow_nan=False)
    # The script element is a raw-text HTML context, including for JSON.
    settings = settings.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return (
        "<!doctype html>\n"
        f'<html lang="{language}"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="referrer" content="no-referrer">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
        "script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
        "base-uri 'none'; form-action 'none'\">"
        f"<title>{title}</title><style>"
        + (ASSETS / "report.css").read_text(encoding="utf-8")
        + '</style></head><body><main id="report"></main>'
        f'<noscript>{noscript}</noscript>'
        '<script id="report-data" type="application/json">' + settings + "</script><script>"
        + (ASSETS / "report.js").read_text(encoding="utf-8") + "\n</script></body></html>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path, help="directory containing transcript.jsonl")
    parser.add_argument("--lang", choices=("ja", "en"), default="ja")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--translation-template", action="store_true",
                       help="print the public source strings and their existing English translations as JSON")
    modes.add_argument("--require-english", action="store_true",
                       help="fail if any English translation is missing or incomplete")
    args = parser.parse_args()
    if not args.session.is_dir():
        parser.error("session directory not found")
    output = args.session / "report.html"
    try:
        if args.translation_template:
            json.dump(collect(args.session, args.lang)["translations"], sys.stdout, ensure_ascii=False, indent=2)
            print()
            return
        atomic_write(output, render_report(args.session, args.lang, args.require_english))
    except (OSError, ValueError) as error:
        sys.exit(f"report: {error}")
    print(output)


if __name__ == "__main__":
    main()
