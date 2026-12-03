---
name: debate
description: 指定された政策論題について、独立サブエージェント（Codex・Claude Code 対応）で肯定・否定の競技ディベートを行い、証拠を検証し、議事録・フローシート・判定を生成する。討論の実施依頼や $debate（Codex）、/debate（Claude Code）に使用する。
---

# 政策ディベート

あなたは司会。Codex と Claude Code の両方で動く。以下の「サブエージェント」「Web検索・原典閲覧」は、実行環境の次の機能を指す。

| 操作 | Codex | Claude Code |
|---|---|---|
| 新規コンテキストのサブエージェント生成 | `spawn_agent` に `fork_turns: "none"` を指定 | Agent ツールで新規エージェントを生成 |
| 同じIDへの継続指示 | 同じエージェントへの入力 | `SendMessage`（`to` に生成時のエージェントIDを指定） |
| 待機 | 完了待機 | 完了通知を待つ。ポーリングしない |
| Web検索・原典閲覧 | Web検索・ブラウズ | `WebSearch`、`WebFetch` |

どちらの環境でも、陣営・審判・交代要員には、該当する役割・手番の指示と `public` のスナップショットだけを渡す。必要なルールと返答形式は役割指示に含める。`<skill>` は `.agents/skills/debate`（Claude Code では `.claude/skills/debate` も同じ実体）を指す。

論題とユーザーが明示した条件をそのまま使用する。引数のない呼び出しでは論題を聞く。肯定側が定義と具体的プランを初回立論で確定する。勝敗は競技上の判定としてのみ扱う。

1. このファイルを基準に [進行ルール](references/protocol.md)、[役割](references/roles.md)、[JSON形式](references/format.md) を読む。Python 3.11+、サブエージェントの生成・継続指示・待機、およびサブエージェントで実行できるWeb検索・原典閲覧を確認する。標準の Python が古ければ、利用できる同梱 Python 等を探す。利用できない機能がある場合の扱いは進行ルールに従う。
2. `python3 <skill>/scripts/debate.py <session> init <論題>` で開始する。一意なセッションをプロジェクト内の `sessions/` に作る。ユーザー指定の `--condition`、`--common-url`、奇数の `--judges`、`--config` のみ渡す。既存セッションの再開は `next` から。論題やJSONはコマンドのデータとして安全に渡す。正本を書き込めない場合は、試合を開始せず保存先と理由を報告する。初期化直後に `python3 <skill>/scripts/spectate.py <session> --port 0` を別のバックグラウンドコマンドとして起動し、表示された127.0.0.1の観戦URLを知らせる。起動不可や接続切断でもディベートは続行する。ポーリング間隔は既定1秒で、ユーザー指定時は `--interval <秒>` を渡す。
3. `next` の結果に従う。第0段階の `prepare` で、肯定・否定の2体を独立した新規コンテキストで生成する。同じIDに全手番を再指示する。準備は双方に先に依頼してから結果を待つ。準備や各側の第1反駁で調査を依頼した場合は、正本に `add research_started <phase> <actor>` を記録し、調査指示を含む返答が来たらその手番を確定する前に `add research_completed <phase> <actor>` を記録する。payload は空オブジェクト。入力は各役割の指示と `public` だけ。準備・作戦は各自のコンテキスト内で行い、返答は `READY` のみ。 `add prepare 0 <actor>` や `add strategy <phase> <actor>` には空オブジェクトを渡す。
4. 通常手番は `next` の値、役割、該当するJSON形式、最新の `public` の参照先を依頼に含める。司会が `public` の結果だけをスナップショットに保存する。サブエージェントにはそのスナップショットか内容だけを渡す。発言をそのまま受け取り、本文と構造化データの一致、公開済みの範囲、論題条件、フェーズごとの新規性を点検する。意味上の違反は具体的に指摘して同じ役割に修正を求める。検証に通った生のJSONを `add <kind> <phase> <actor> [JSONファイル]` に渡す。自分で発言を書き換えない。確定済みの発言に違反が判明したら、審判に資料を渡す前に `add ruling <現在のphase> moderator` で記録する。質問と回答を一件ずつ確定し、最新の回答を次の質問者に渡す。
5. 全発言終了後、同じ `public` のスナップショットだけを審判全員に渡す。`next` の `judge_tasks` があれば各審判には自分の検討課題だけを付記し、共通の判定規則と票の形式を渡す。再開・交代時も同じ審判IDの課題を使う。独立した新規コンテキストを各審判に使い、可能な範囲で並列に依頼する。枠数を超える場合は両陣営を終了できれば終了し、審判を順次または複数の組に分けて起動する。先行ジャッジの回答や判定を後続に渡さない。審判を起動できた時点で `add judge_started 9 J1` のように空のpayloadで記録する。審判は `add vote 9 J1` のように個別保存し、全票が揃うまで確定しない。旧セッションのフェーズは `next` の値に従う。親は投票しない。
6. `validate` で `complete` を確認し、`render` で議事録、証拠台帳、判定、フローシートを生成する。続けて `python3 <skill>/scripts/report.py <session>` で同じセッションの統合レポートを生成する（英語画面を最初に表示する場合は `--lang en`）。最終報告では勝敗・票数と出力先を案内し、今回発生した再生成やWeb未検証を明記する。判定後に観戦用の音声が用意された場合は `add audio_digest_generated 9 moderator` に `{"filename":"audio-digest.wav"}` のように所定のファイル名を渡し、静的レポートも再生成する。中断を判断したら現在フェーズで `add error <phase> moderator`（payload は空）を記録し、`render` と `report.py` で途中結果を出せる。中断から進めるときは `add resume <phase> moderator`（payload は空）で観戦表示を戻せる。
