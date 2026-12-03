"""Validate the public event log and regenerate all views, using the Python standard library."""
import argparse
from datetime import date, datetime, timezone
import fcntl
from itertools import permutations
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import tomllib
from urllib.parse import urlsplit
from uuid import uuid4

from render import render

SKILL = Path(__file__).resolve().parents[1]
A, N = "affirmative", "negative"
SIDES = (A, N)
OBSERVATIONS = {"research_started", "research_completed", "judge_started", "error", "resume",
                "audio_digest_generated"}
DIGEST_TYPES = {"mp3": "audio/mpeg", "m4a": "audio/mp4", "ogg": "audio/ogg",
                "wav": "audio/wav", "webm": "audio/webm"}
DIGEST_NAME = re.compile(r"(audio-digest|audio_digest|digest)\.(mp3|m4a|ogg|wav|webm)")
PHASES = (
    (A, "opening", "肯定側メリット", 3),
    (N, "qa", "否定側質疑", 3),
    (N, "attack", "否定側攻撃", 2),
    (N, "opening", "否定側デメリット", 3),
    (A, "qa", "肯定側質疑", 3),
    (A, "attack", "肯定側攻撃", 2),
    (A, "defense", "肯定側防御", 2),
    (N, "defense", "否定側防御", 2),
    (A, "summary", "肯定側総括", 2),
    (N, "summary", "否定側総括", 2),
)
# Original strategy periods, indexed by the next public phase.
STRATEGY = {2: 1, 3: 1, 5: 1, 6: 1, 7: 2, 9: 2}
KO_SHIEN_PHASES = (
    (A, "opening", "肯定側立論", 6),
    (N, "qa", "否定側質疑", 3),
    (N, "opening", "否定側立論", 6),
    (A, "qa", "肯定側質疑", 3),
    (N, "rebuttal", "否定側第1反駁", 4),
    (A, "rebuttal", "肯定側第1反駁", 4),
    (N, "rebuttal", "否定側第2反駁", 4),
    (A, "rebuttal", "肯定側第2反駁", 4),
)
KO_SHIEN_STRATEGY = {2: 1, 3: 1, 4: 1, 5: 1, 6: 2, 7: 2, 8: 2}
POINTS = {A: ("inherency", "significance", "solvency"),
          N: ("uniqueness", "link", "impact")}
AXES = ("authenticity", "authority", "methodology", "recency", "independence",
        "relevance", "fidelity", "sufficiency", "corroboration")
ATTACKS = ("logical_refutation", "counter_evidence", "source_credibility",
           "methodological_flaw", "misrepresentation", "insufficient_evidence", "turnaround")


JUDGE_TASKS = (
    "因果と証拠の適用範囲",
    "現状との比較と実施条件",
    "影響の大きさ・分布・時間軸",
    "反駁と再反論による立証の変化",
    "不確実性が比較衡量に及ぼす影響",
)
JUDGE_ASSIGNMENTS = tuple(task for size in range(1, len(JUDGE_TASKS) + 1)
                          for task in permutations(JUDGE_TASKS, size))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, required, optional=()):
    require(isinstance(obj, dict), "JSONオブジェクトが必要です")
    keys = set(obj)
    missing = set(required) - keys
    extra = keys - set(required) - set(optional)
    require(not missing and not extra, f"フィールド不足 {sorted(missing)} / 未許可 {sorted(extra)}")


def clock():
    return datetime.now(timezone.utc).isoformat()


def stamp(sequence):
    return dict(id=uuid4().hex, sequence=sequence, timestamp=clock())


def validate_meta(record, sequence):
    if "meta" not in record:
        return
    meta = record["meta"]
    fields(meta, ("id", "sequence", "timestamp"))
    require(re.fullmatch(r"[a-f0-9]{32}", meta["id"]) is not None, "イベントIDが不正です")
    require(type(meta["sequence"]) is int and meta["sequence"] == sequence, "イベントの連番が不正です")
    require(datetime.fromisoformat(meta["timestamp"]).utcoffset() is not None, "時刻のタイムゾーンが必要です")


def string(value, label, limit=None):
    require(isinstance(value, str) and value.strip(), f"{label} は空でない文字列が必要です")
    if limit is not None:
        require(len(value) <= limit, f"{label} が {limit} 文字超過です（{len(value)}文字）")


def array(value):
    require(isinstance(value, list), "配列が必要です")
    return value


def choice(value, options, label):
    require(value in options, f"{label} の値が不正です: {value!r}")


def number(value, lower, upper, label):
    require(type(value) is int and lower <= value <= upper, f"{label} は {lower}〜{upper} の整数です")


def url(value):
    string(value, "公開URL")
    parsed = urlsplit(value)
    require(parsed.scheme in ("https", "http") and parsed.hostname and not parsed.username
            and not parsed.password and not any(c.isspace() for c in value), f"不正な公開URL: {value!r}")


def refs(values, allowed, label, minimum=0):
    array(values)
    require(len(values) >= minimum, f"{label} が不足しています")
    seen = set()
    for value in values:
        string(value, label)
        require(value in allowed and value not in seen, f"{label} の参照が不正または重複: {value}")
        seen.add(value)


def settings(config):
    fields(config, ("judges", "max_issues", "max_exchanges", "verification_mode", "limits", "research"))
    judges = config["judges"]
    require(type(judges) is int and judges > 0 and judges % 2, "ジャッジ数は正の奇数です")
    number(config["max_issues"], 1, 3, "メリット・デメリット件数")
    number(config["max_exchanges"], 1, 5, "質疑往復数")
    choice(config["verification_mode"], ("evidence_critical", "strict"), "証拠検証モード")
    fields(config["limits"], ("opening", "question", "answer", "attack", "defense", "summary"))
    for name, value in config["limits"].items():
        require(type(value) is int and value > 0, f"{name} の文字数は正の整数です")
    fields(config["research"], ("preparation_queries", "attack_queries"), ("second_rebuttal_queries",))
    for name, value in config["research"].items():
        require(type(value) is int and value >= 0, f"{name} は非負整数です")


class Debate:
    def __init__(self, header):
        fields(header, ("kind", "version", "topic", "conditions", "common_urls", "config", "created_at"),
               ("meta", "judge_review", "research_tracking"))
        if "research_tracking" in header:
            choice(header["research_tracking"], ("paired",), "調査記録方式")
        if "judge_review" in header:
            choice(header["judge_review"], ("assigned",), "ジャッジの検討課題の方式")
        validate_meta(header, 1)
        require(header["kind"] == "start" and header["version"] in (1, 2), "正本の形式が異なります")
        string(header["topic"], "論題")
        for condition in array(header["conditions"]):
            string(condition, "条件")
        for uri in array(header["common_urls"]):
            url(uri)
        settings(header["config"])
        self.header = header
        self.modern = header["version"] == 2
        self.phases = KO_SHIEN_PHASES if self.modern else PHASES
        self.prep_times = KO_SHIEN_STRATEGY if self.modern else STRATEGY
        self.judging_phase = len(self.phases) + 1
        self.config = header["config"]
        self.phase = 1
        self.exchange = 1
        self.pending = None
        self.prepared = set()
        self.strategy = set()
        self.events = []
        self.event_ids = {header["meta"]["id"]} if "meta" in header else set()
        self.evidence = {}
        self.issues = {}
        self.nodes = {}
        self.votes = {}
        self.plan = None
        self.interrupted = False
        self.audio_digest = None

    def judge_tasks(self, actor):
        return list(JUDGE_ASSIGNMENTS[(int(actor[1:]) - 1) % len(JUDGE_ASSIGNMENTS)])

    def awaiting(self):
        if len(self.prepared) < 2:
            return dict(kind="prepare", phase=0, actors=[s for s in SIDES if s not in self.prepared])
        if self.phase == self.judging_phase:
            judges = [f"J{i}" for i in range(1, self.config["judges"] + 1)]
            remaining = [j for j in judges if j not in self.votes]
            turn = dict(kind="vote" if remaining else "complete", phase=self.judging_phase, actors=remaining)
            if remaining and self.header.get("judge_review") == "assigned":
                turn["judge_tasks"] = {judge: self.judge_tasks(judge) for judge in remaining}
            return turn
        if self.phase in self.prep_times and len(self.strategy) < 2:
            return dict(kind="strategy", phase=self.phase, actors=[s for s in SIDES if s not in self.strategy],
                        source_minutes=self.prep_times[self.phase])
        side, kind, label, minutes = self.phases[self.phase - 1]
        if kind != "qa":
            return dict(kind=kind, phase=self.phase, actors=[side], label=label, source_minutes=minutes,
                        limit=self.config["limits"]["attack" if kind == "rebuttal" else kind])
        move = "answer" if self.pending else "question"
        actor = next(s for s in SIDES if s != side) if self.pending else side
        return dict(kind=move, phase=self.phase, actors=[actor], exchange=self.exchange,
                    may_stop=not self.pending, label=label, limit=self.config["limits"][move],
                    source_minutes=minutes)

    def research_remaining(self, turn, actor):
        phase = turn["phase"]
        config = self.config["research"]
        if actor not in turn["actors"]:
            return 0
        if turn["kind"] == "prepare":
            budget, phases = config["preparation_queries"], (0,)
        elif self.modern and turn["kind"] in ("opening", "rebuttal") and phase in (3, 5, 6):
            budget = config["attack_queries"]
            phases = (3, 5) if actor == N else (6,)
        elif self.modern and turn["kind"] == "rebuttal" and phase in (7, 8):
            budget, phases = config.get("second_rebuttal_queries", 0), (phase,)
        elif not self.modern and turn["kind"] == "attack":
            budget, phases = config["attack_queries"], (phase,)
        else:
            return 0
        used = sum(e["payload"].get("queries_used", 0) for e in self.events
                   if e["kind"] == "research_completed" and e["actor"] == actor and e["phase"] in phases)
        return budget - used

    def next_with_research(self, turn):
        remaining = {actor: self.research_remaining(turn, actor) for actor in turn["actors"]}
        available = {actor: count for actor, count in remaining.items() if count > 0}
        result = dict(turn, research_queries=available) if available else dict(turn)
        pending = {actor: self.pending_research(turn["phase"], actor) for actor in available}
        if any(pending.values()):
            result["research_start_lines"] = {actor: line for actor, line in pending.items() if line}
        return result

    def advance(self):
        self.phase += 1
        self.exchange = 1
        self.pending = None
        self.strategy.clear()

    def pending_research(self, phase, actor):
        for line, event in reversed(list(enumerate(self.events, 2))):
            if event["phase"] == phase and event["actor"] == actor and event["kind"].startswith("research_"):
                return line if event["kind"] == "research_started" else None
        return None

    def add(self, event, *, replay=False):
        fields(event, ("kind", "phase", "actor", "payload"), ("meta",))
        validate_meta(event, len(self.events) + 2)
        event_id = event.get("meta", {}).get("id")
        require(event_id not in self.event_ids, "イベントIDが重複しています")
        expected = self.awaiting()
        kind, phase, actor, data = (event[k] for k in ("kind", "phase", "actor", "payload"))
        require(type(phase) is int and phase == expected["phase"], "フェーズが現在位置と一致しません")
        strict = not replay or self.header.get("research_tracking") == "paired"
        if kind == "ruling":
            fields(data, ("event_line", "rule", "passage", "effect"))
            require(self.modern and actor == "moderator" and not self.votes
                    and not any(e["kind"] == "judge_started" for e in self.events),
                    "裁定は投票前に司会が記録します")
            number(data["event_line"], 2, len(self.events) + 1, "対象の正本行番号")
            target = self.events[data["event_line"] - 2]
            require(target["kind"] in ("opening", "question", "answer", "rebuttal"),
                    "裁定対象は公開発言です")
            for key in ("rule", "passage", "effect"):
                string(data[key], key)
            require(data["passage"] in target["payload"]["text"], "対象箇所は公開発言から引用してください")
        elif kind in OBSERVATIONS:
            self.observe(kind, phase, actor, data, expected, strict)
        elif kind == "restart":
            require(expected["kind"] != "complete", "完了後は再生成できません")
            if expected["kind"] == "vote":
                choice(actor, expected["actors"], "再生成ジャッジ")
            else:
                choice(actor, SIDES, "再生成陣営")
            fields(data, ("reason",))
            choice(data["reason"], ("agent_unavailable", "resume", "invalid_output"), "再生成理由")
        else:
            require(not strict or not self.pending_research(phase, actor), "手番を確定する前に調査完了を記録してください")
            require(actor in expected["actors"], "この手番の担当ではありません")
            require(kind == expected["kind"] or (kind == "stop" and expected["kind"] == "question"),
                    "この手番では実行できない操作です")
            if kind in ("prepare", "strategy", "stop"):
                fields(data, ())
                if kind == "prepare":
                    self.prepared.add(actor)
                elif kind == "strategy":
                    self.strategy.add(actor)
                else:
                    self.advance()
            elif kind in ("question", "answer"):
                self.qa(kind, data, expected)
            elif kind == "vote":
                self.vote(actor, data)
            else:
                self.speech(kind, actor, data, expected["limit"])
                self.advance()
        if kind not in ("error", "audio_digest_generated"):
            self.interrupted = False
        self.events.append(event)
        if event_id:
            self.event_ids.add(event_id)

    def observe(self, kind, phase, actor, data, expected, strict):
        if kind == "audio_digest_generated":
            fields(data, ("filename",))
            require(actor == "moderator" and expected["kind"] == "complete", "音声は判定確定後に登録します")
            require(DIGEST_NAME.fullmatch(data["filename"]), "公開音声には所定のファイル名を使用してください")
            self.audio_digest = data["filename"]
        elif kind.startswith("research_"):
            remaining = self.research_remaining(expected, actor)
            pending = self.pending_research(phase, actor)
            if strict:
                require(remaining > 0, "調査段階・担当者・検索枠が不正です")
                if kind == "research_started":
                    require(pending is None, "この手番の調査は既に開始されています")
                else:
                    require(pending is not None, "対応する未完了の調査がありません")
            if kind == "research_completed" and (strict or data != {}):
                fields(data, ("queries_used", "limit_reached", "source_fetch_failures"), ("failure_reason", "start_line", "more_queries_needed"))
                if strict or "start_line" in data:
                    require(type(data.get("start_line")) is int and data["start_line"] == pending, "調査開始行が一致しません")
                if strict or "more_queries_needed" in data:
                    if data["limit_reached"]:
                        require(type(data.get("more_queries_needed")) is bool, "追加検索が必要だったかを記録してください")
                    else:
                        require("more_queries_needed" not in data, "追加検索の要否は上限到達時のみ記録します")
                require(remaining > 0, "調査段階・担当者・検索枠が不正です")
                number(data["queries_used"], 0, remaining, "実行検索数")
                require(type(data["limit_reached"]) is bool and data["limit_reached"] == (data["queries_used"] == remaining),
                        "検索上限への到達状況が実行検索数と一致しません")
                failures = data["source_fetch_failures"]
                require(type(failures) is int and failures >= 0, "原典取得失敗数は非負整数です")
                if "failure_reason" in data:
                    string(data["failure_reason"], "調査失敗の理由")
            else:
                fields(data, ())
                legacy_phase = phase == 0 or phase in ((5, 6) if self.modern else (3, 6))
                require(remaining > 0 or (legacy_phase and actor in expected["actors"]),
                        "調査段階または担当者が不正です")
        else:
            fields(data, ())
            require(expected["kind"] != "complete", "完了後はこのイベントを記録できません")
            if kind == "judge_started":
                require(expected["kind"] == "vote" and actor in expected["actors"], "現在の審判手番が必要です")
            else:
                require(actor == "moderator", "進行状況は司会が記録します")
                self.interrupted = kind == "error"

    def qa(self, kind, data, expected):
        required = ("text", "exchange", "targets") if kind == "question" else ("text", "exchange")
        fields(data, required)
        require(type(data["exchange"]) is int and data["exchange"] == self.exchange, "質疑の往復番号が不正です")
        string(data["text"], "発言", expected["limit"])
        if kind == "question":
            opener = A if self.phase == 2 else N
            opening = {key: node for key, node in self.nodes.items()
                       if node["side"] == opener and node["kind"] in ("point", "plan")}
            allowed = opening.keys() | {key for node in opening.values() for key in node["evidence_ids"]}
            refs(data["targets"], allowed, "質問対象ID", 1)
            self.pending = data
        else:
            self.pending = None
            if self.exchange == self.config["max_exchanges"]:
                self.advance()
            else:
                self.exchange += 1

    def identifier(self, value, prefix, existing):
        string(value, "ID")
        require(re.fullmatch(prefix + r"[0-9]{1,6}", value) and value not in existing,
                f"ID が重複または形式違反です: {value}")

    def register_evidence(self, items, actor):
        new = set()
        for item in array(items):
            fields(item, ("id", "source", "excerpt", "context"), ("location",))
            self.identifier(item["id"], "E-", self.evidence)
            source = item["source"]
            fields(source, ("type", "title", "uri", "retrieved_at"), ("author", "publisher", "published_at"))
            choice(source["type"], ("web", "paper", "internal"), "source.type")
            url(source["uri"])
            string(source["retrieved_at"], "取得日")
            date.fromisoformat(source["retrieved_at"])
            for name in set(source) - {"type", "uri", "retrieved_at"}:
                string(source[name], name)
            for name in set(item) - {"id", "source"}:
                string(item[name], name)
            new.add(item["id"])
            self.evidence[item["id"]] = dict(item, submitted_by=actor, submitted_at_phase=self.phase)
        return new

    def grounds(self, values):
        seen = set()
        require(bool(array(values)), "Data が必要です")
        for ground in values:
            fields(ground, ("type", "content", "evidence_ids"))
            choice(ground["type"], ("evidence", "general_knowledge", "assumption", "inference"), "Data の分類")
            string(ground["content"], "Data")
            is_evidence = ground["type"] == "evidence"
            refs(ground["evidence_ids"], self.evidence if is_evidence else (), "証拠ID", int(is_evidence))
            seen.update(ground["evidence_ids"])
        return seen

    def speech(self, kind, actor, data, limit):
        extra = {
            "opening": ("issues", "evidence", "plan") if actor == A else ("issues", "evidence"),
            "attack": ("rebuttals", "evidence"),
            "defense": ("rebuttals", "clarifications"),
            "summary": ("references",),
            "rebuttal": ("rebuttals", "evidence"),
        }[kind]
        fields(data, ("text", *extra),
               ("qa_refs", "weighing") if self.modern and kind == "rebuttal" else
               ("qa_refs",) if self.modern else ())
        if "qa_refs" in data:
            available = {f'Q-{e["phase"]}-{e["payload"]["exchange"]}'
                         for e in self.events if e["kind"] == "answer"}
            refs(data["qa_refs"], available, "回答参照ID")
        if "weighing" in data:
            string(data["weighing"], "比較衡量")
        string(data["text"], "発言", limit)
        introduced = self.register_evidence(data["evidence"], actor) if "evidence" in extra else set()
        used = set()
        if kind == "opening":
            if actor == A:
                fields(data["plan"], ("definition", "implementation"))
                for value in data["plan"].values():
                    string(value, "プラン")
                self.plan = data["plan"]
                self.nodes["PLAN"] = dict(side=A, kind="plan", phase=self.phase, issue="PLAN", evidence_ids=set())
            number(len(array(data["issues"])), 1, self.config["max_issues"], "論点数")
            for issue in data["issues"]:
                fields(issue, ("id", "label", "points"))
                prefix = "A-" if actor == A else "N-"
                self.identifier(issue["id"], prefix, self.issues)
                string(issue["label"], "論点名")
                fields(issue["points"], POINTS[actor])
                ordered = {key: issue["points"][key] for key in POINTS[actor]}
                self.issues[issue["id"]] = dict(issue, side=actor, points=ordered)
                for key, point in ordered.items():
                    fields(point, ("claim", "warrant", "grounds"))
                    our_refs = self.grounds(point["grounds"])
                    used.update(our_refs)
                    self.register_node(f'{issue["id"]}.{key}', point, actor, "point", issue["id"], our_refs)
        elif kind in ("attack", "defense", "rebuttal"):
            for rebuttal in array(data["rebuttals"]):
                used.update(self.rebuttal(rebuttal, actor, kind))
            if kind == "defense":
                for entry in array(data["clarifications"]):
                    fields(entry, ("evidence_id", "text"))
                    refs([entry["evidence_id"]], used, "補足する既出証拠ID", 1)
                    string(entry["text"], "原文・文脈の補足")
        else:
            refs(data["references"], self.nodes.keys() | self.issues.keys() | self.evidence.keys(), "総括参照ID", 1)
        require(introduced <= used, "提出する新規証拠は発言内の論証で参照してください")

    def rebuttal(self, rebuttal, actor, kind):
        fields(rebuttal, ("id", "target_id", "target_type", "attack_type", "claim", "warrant", "grounds"),
               ("target_evidence_id",))
        self.identifier(rebuttal["id"], "R-", self.nodes)
        target_id = rebuttal["target_id"]
        expect = ("plan", "point", "rebuttal") if kind == "rebuttal" else (
            ("plan", "point") if kind == "attack" else ("attack",))
        allowed = {key for key, node in self.nodes.items() if node["kind"] in expect and node["side"] != actor}
        refs([target_id], allowed, "反駁対象ID", 1)
        target = self.nodes[target_id]
        if kind == "rebuttal" and self.phase >= 7:
            first = 5 if actor == N else 6
            previously_addressed = any(
                node["side"] == actor and node.get("target_id") == target_id
                for node in self.nodes.values()
            )
            require(target["phase"] >= first or previously_addressed,
                    "第1反駁で扱えた対象への遅すぎる反論です")
        choice(rebuttal["target_type"], ("claim", "data", "warrant"), "対象区分")
        choice(rebuttal["attack_type"], ATTACKS, "反駁種別")
        if "target_evidence_id" in rebuttal:
            refs([rebuttal["target_evidence_id"]], target["evidence_ids"], "対象が引用した証拠ID", 1)
        elif kind in ("attack", "rebuttal") and rebuttal["attack_type"] in ("source_credibility", "misrepresentation"):
            raise ValueError("出典への攻撃は対象証拠IDを記入してください")
        used = self.grounds(rebuttal["grounds"])
        self.register_node(rebuttal["id"], rebuttal, actor, kind, target["issue"], used)
        return used

    def register_node(self, key, node, side, kind, issue, evidence_ids):
        for name in ("claim", "warrant"):
            string(node[name], name)
        self.nodes[key] = dict(node, side=side, kind=kind, phase=self.phase, issue=issue, evidence_ids=evidence_ids)

    def unattacked(self):
        attacked = {node["target_id"] for node in self.nodes.values() if node["kind"] in ("attack", "rebuttal")}
        return [key for key, node in self.nodes.items() if node["kind"] == "point" and key not in attacked]

    def plan_challenges(self):
        return {key for key, node in self.nodes.items()
                if node["kind"] in ("attack", "rebuttal") and node["target_id"] == "PLAN"}

    def vote(self, actor, data):
        fields(data, ("winner", "comparison", "decisive_ids", "uncertainties", "issues", "assessments"),
               ("plan_evaluation", "weighing_basis", "review"))
        if self.header.get("judge_review") == "assigned" or "review" in data:
            review = data.get("review")
            fields(review, ("tasks", "focus_ids", "focus", "opposing_argument", "flip_condition"))
            require(review["tasks"] == self.judge_tasks(actor), "割り当てられた検討課題を記録してください")
            refs(review["focus_ids"], self.nodes.keys() | self.issues.keys() | self.evidence.keys(), "重点論点ID", 1)
            for key in ("focus", "opposing_argument", "flip_condition"):
                string(review[key], key)
        if self.modern:
            fields(data.get("weighing_basis"), ("source", "criterion", "reason", "effect"))
            basis = data["weighing_basis"]
            choice(basis["source"], (*SIDES, "both", "judge"), "比較基準の提示者")
            for key in ("criterion", "reason", "effect"):
                string(basis[key], key)
        if "plan_evaluation" in data:
            challenges = self.plan_challenges()
            require(bool(challenges), "プランへの直接の反駁がないため評価欄は不要です")
            fields(data["plan_evaluation"], challenges)
            for finding in data["plan_evaluation"].values():
                fields(finding, ("status", "reason", "effect"))
                choice(finding["status"], ("established", "partial", "failed"), "プランへの反駁の立証状況")
                string(finding["reason"], "反駁への評価理由")
                string(finding["effect"], "判定への影響")
        choice(data["winner"], SIDES, "投票先")
        string(data["comparison"], "比較衡量")
        refs(data["decisive_ids"], self.nodes.keys() | self.issues.keys() | self.evidence.keys(), "決定的論点ID", 1)
        for text in array(data["uncertainties"]):
            string(text, "不確実性")
        fields(data["issues"], self.issues)
        for issue_id, issue in data["issues"].items():
            fields(issue, ("status", "reason", "evidence", "clash", "magnitude", "likelihood", "timeframe", "weighing", "points"))
            choice(issue["status"], ("established", "partial", "failed"), "立証状況")
            fields(issue["points"], self.issues[issue_id]["points"])
            for point in issue["points"].values():
                fields(point, ("status", "reason"))
                choice(point["status"], ("established", "partial", "failed"), "立証状況")
                string(point["reason"], "証明点の理由")
            for key in set(issue) - {"status", "points"}:
                string(issue[key], key)
        if data["winner"] == A:
            require(any(data["issues"][key]["status"] != "failed" for key in self.issues if self.issues[key]["side"] == A),
                    "肯定側のメリットがすべて不成立なら否定票です")
        fields(data["assessments"], self.evidence)
        for assessment in data["assessments"].values():
            fields(assessment, ("status", "axes", "checks", "effect"))
            choice(assessment["status"], ("verified", "unverified", "contradicted"), "照合状況")
            fields(assessment["axes"], AXES)
            for reason in assessment["axes"].values():
                string(reason, "信頼性の所見")
            string(assessment["effect"], "判定への影響")
            require(bool(array(assessment["checks"])), "検証先または検索記録が必要です")
            for check in assessment["checks"]:
                fields(check, ("uri", "finding"), ("query",))
                if check["uri"] is None:
                    string(check.get("query"), "検証時の検索語または照会不能の理由")
                else:
                    url(check["uri"])
                string(check["finding"], "検証所見")
            if assessment["status"] != "unverified":
                require(any(check["uri"] for check in assessment["checks"]), "原文照合を示すURLが必要です")
        self.votes[actor] = data

    def public(self):
        events = [dict(e, event_line=i) if self.modern else e for i, e in enumerate(self.events, 2) if e["kind"] not in {"vote", "prepare", "strategy", "restart", *OBSERVATIONS}]
        return dict(header=self.header, events=events, evidence=self.evidence, unattacked=self.unattacked())

    def winner(self):
        if self.awaiting()["kind"] != "complete":
            return None
        return A if sum(v["winner"] == A for v in self.votes.values()) > len(self.votes) // 2 else N


def load(path):
    raw = path.read_text(encoding="utf-8")
    require(raw.endswith("\n"), "JSONLの末尾が不完全です")
    header, *events = [json.loads(line) for line in raw[:-1].split("\n")]
    debate = Debate(header)
    for event in events:
        debate.add(event, replay=True)
    return debate, raw


def jsonline(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False) + "\n"


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    subs = parser.add_subparsers(dest="command", required=True)
    init = subs.add_parser("init")
    init.add_argument("topic")
    init.add_argument("--condition", action="append", default=[])
    init.add_argument("--common-url", action="append", default=[])
    init.add_argument("--config", type=Path, default=SKILL / "config.toml")
    init.add_argument("--judges", type=int)
    replay = subs.add_parser("rejudge")
    replay.add_argument("original", type=Path)
    replay.add_argument("--judges", type=int)
    for command in ("next", "public", "validate", "render"):
        subs.add_parser(command)
    add = subs.add_parser("add")
    add.add_argument("kind")
    add.add_argument("phase", type=int)
    add.add_argument("actor")
    add.add_argument("file", nargs="?", type=Path)
    args = parser.parse_args()
    if args.command in ("init", "rejudge"):
        args.session.mkdir(parents=True, exist_ok=True)
    log = args.session / "transcript.jsonl"
    with (args.session / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.command in ("init", "rejudge"):
            require(not log.exists(), "このセッションには既に正本があります")
            events = []
            if args.command == "rejudge":
                original, _ = load(args.original / "transcript.jsonl")
                require(original.phase == original.judging_phase, "全発言終了後の正本が必要です")
                header = original.header.copy()
                # Preserve the contiguous prefix so rulings retain their transcript line numbers.
                end = max((i for i, event in enumerate(original.events, 1)
                           if event["phase"] < original.judging_phase or event["kind"] == "ruling"),
                          default=0)
                events = original.events[:end]
            else:
                config = tomllib.loads(args.config.read_text(encoding="utf-8"))
                header = dict(kind="start", version=2, research_tracking="paired", topic=args.topic, conditions=args.condition,
                              common_urls=args.common_url, config=config)
            if args.judges is not None:
                header["config"] = dict(header["config"], judges=args.judges)
            header["judge_review"] = "assigned"
            header["meta"] = stamp(1)
            header["created_at"] = header["meta"]["timestamp"]
            debate = Debate(header)
            for event in events:
                debate.add(event, replay=True)
            atomic_write(log, jsonline(header) + "".join(map(jsonline, events)))
        else:
            debate, raw = load(log)

        result = debate.awaiting()
        if args.command == "add":
            data = args.file.read_text(encoding="utf-8") if args.file else sys.stdin.read()
            event = dict(kind=args.kind, phase=args.phase, actor=args.actor, payload=json.loads(data),
                         meta=stamp(len(debate.events) + 2))
            if args.kind == "audio_digest_generated":
                fields(event["payload"], ("filename",))
                filename = event["payload"]["filename"]
                require(isinstance(filename, str) and DIGEST_NAME.fullmatch(filename), "公開音声名が不正です")
                audio = args.session / filename
                require(audio.is_file() and not audio.is_symlink() and audio.stat().st_size,
                        "公開する音声ファイルがありません")
            if args.kind == "vote" and debate.plan_challenges():
                require(isinstance(event["payload"], dict) and "plan_evaluation" in event["payload"],
                        "プランへの直接の反駁を plan_evaluation に記録してください")
            debate.add(event)
            atomic_write(log, raw + jsonline(event))
            result = debate.awaiting()
        elif args.command == "public":
            result = debate.public()
        elif args.command == "render":
            for name, content in render(debate, debate.phases, A, N).items():
                atomic_write(args.session / name, content)
        if args.command in ("init", "next", "add"):
            result = debate.next_with_research(result)
        print(jsonline(result), end="")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as exc:
        sys.exit(f"debate: {exc}")
