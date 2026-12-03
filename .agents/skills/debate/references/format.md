# JSON形式

各公開手番で、サブエージェントは該当する単一のJSONオブジェクトを返す。 `add` に渡すのは payload だけ。発言本文 `text` は逐語で保存する。IDは再利用しない。IDの接尾辞は1〜6桁。衝突防止の例として肯定の証拠と反駁は奇数、否定は偶数を使う。全例は架空。

## 立論 `opening`

- `text` は本文。肯定だけ `plan: {"definition":"…","implementation":"…"}` を持つ。対象IDは `PLAN`。
- `issues` は `{"id":"A-1","label":"…","points":{…}}` の配列。否定は `N-1` など。 `points` のキーは肯定で `inherency`, `significance`, `solvency`、否定で `uniqueness`, `link`, `impact`。各点は `{"claim":"…","warrant":"…","grounds":[…]}`。論証の対象IDは `A-1.solvency` の形式。
- `grounds` の各要素は `{"type":"evidence","content":"この論証で原文が示す事実","evidence_ids":["E-1"]}`。 `type` は `evidence`・`general_knowledge`・`assumption`・`inference`。 `evidence` の場合のみ1件以上の出典IDを記入し、他は空配列。
- `evidence` は新規提出の配列。各要素は以下のとおり。 `location`、出典の `author`・`publisher`・`published_at` は原典で分かる範囲で記載。 `retrieved_at` は YYYY-MM-DD。既出証拠は既存IDで参照し、再登録しない。

```json
{"id":"E-1","source":{"type":"paper","title":"資料名","uri":"https://example.org/study","retrieved_at":"2026-01-01","author":"著者名","publisher":"発行主体","published_at":"2025-01-01"},"excerpt":"原文を短く正確に引用","location":"第3節","context":"前後の文脈と調査対象"}
```

`source.type` は `web`、`paper`、`internal`（社内情報）のいずれか。`internal` でも `uri` は必須で、社内Wiki・チケット・チャット等の永続リンク（https/http）を記入する。`author`・`publisher` には部署名や文書の管理者を記す。

立論と反駁は `qa_refs: ["Q-2-1"]` を任意で追加できる。回答IDは `Q-{質疑フェーズ}-{往復番号}`。援用した内容は本文に記す。

## 質疑 `question`、`answer`、`stop`

- 質問 `{"text":"…","exchange":1,"targets":["A-1.solvency","E-1"]}`。対象は回答側の立論の証明点・提出証拠、または質問先が肯定なら `PLAN`。
- 回答 `{"text":"…","exchange":1}`。
- 早期終了の返答は `STOP`。司会は `add stop <phase> <actor>` に `{}` を渡す。未回答の質問がある状態では終了できない。

## 攻撃 `attack` と防御 `defense`

- 攻撃 `{"text":"…","rebuttals":[…],"evidence":[]}`。
- 防御 `{"text":"…","rebuttals":[…],"clarifications":[]}`。 `clarifications` の要素は `{"evidence_id":"E-1","text":"既出資料の補足"}`。補足した資料は同じ防御の `grounds` で引用。
- `rebuttals` の各要素は以下のとおり。攻撃は相手の証明点またはプラン、防御は相手の既出攻撃 `R-*` に紐づける。証拠の信頼性・歪曲への攻撃は `target_evidence_id` を必須とし、その他は必要に応じて付ける。

```json
{"id":"R-2","target_id":"A-1.solvency","target_type":"warrant","attack_type":"source_credibility","target_evidence_id":"E-1","claim":"反論の主張","warrant":"反論の理由付け","grounds":[{"type":"inference","content":"根拠","evidence_ids":[]}]}
```

- `target_type` は `claim`、`data`、`warrant`。 `attack_type` は `logical_refutation`、`counter_evidence`、`source_credibility`、`methodological_flaw`、`misrepresentation`、`insufficient_evidence`、`turnaround`。

## 総括 `summary`

`{"text":"…","references":["A-1.solvency","R-2","N-1"]}`。参照は既出の論点・証明点・反駁・証拠・プランのみ。

## 第1・第2反駁 `rebuttal`（version 2）

`{"text":"…","rebuttals":[],"evidence":[],"qa_refs":[],"weighing":"比較基準とその理由"}`。末尾2項目は任意。反駁要素は上記の項目形式を使い、相手の証明点、プラン、または既出反駁（`R-*`）を対象にできる。比較のみの発言では反駁配列を空にできる。新しい反論・証拠を出せる範囲は進行ルールに従う。

## 公開後の裁定 `ruling`（version 2）

司会が投票前の現在フェーズで追加する。`{"event_line":12,"rule":"出典の不適切な引用","passage":"公開本文から該当箇所を抜粋","effect":"該当箇所を証拠として評価しない"}`。対象行番号は `public` の `event_line`。議事録の発言を保存したまま、その評価上の扱いを追記する。

## 投票 `vote`

- `winner` は `affirmative` または `negative`。 `comparison` に全体の比較衡量。 `decisive_ids` は既出IDの配列。 `uncertainties` は残る不確実性の文字列配列。
- `issues` は立論の全論点IDをキーとするオブジェクト。値は次の形式。 `points` は対応する証明点のキー3つ全てを記入。 `status` は `established`、`partial`、`failed`。
- `assessments` は提出済み証拠の全IDをキーとするオブジェクト。証拠未提出なら `{}`。 `status` は原文との照合ができた `verified`、原文を確認できなかった `unverified`、原文に反した `contradicted`。9軸全てに所見を記入し、確認に至っていない軸は理由を添える。 `checks` は照合URLと結果、または `"uri":null` と検索語・照会不能の理由を含む。原文照合を主張する場合はURL必須。

```json
{
  "winner":"negative",
  "comparison":"討論全体を比較した判定理由",
  "decisive_ids":["A-1.solvency"],
  "uncertainties":["確認できなかった条件"],
  "issues":{
    "A-1":{
      "status":"failed","reason":"立証理由","evidence":"証拠の扱い","clash":"攻防の優劣",
      "magnitude":"影響の大きさ","likelihood":"発生可能性","timeframe":"時間軸","weighing":"比較衡量",
      "points":{
        "inherency":{"status":"partial","reason":"…"},
        "significance":{"status":"partial","reason":"…"},
        "solvency":{"status":"failed","reason":"…"}
      }
    }
  },
  "assessments":{
    "E-1":{
      "status":"unverified",
      "axes":{"authenticity":"…","authority":"…","methodology":"…","recency":"…","independence":"…","relevance":"…","fidelity":"…","sufficiency":"…","corroboration":"…"},
      "checks":[{"uri":null,"query":"資料名と著者名","finding":"原著を特定できなかった"}],
      "effect":"中心的な事実の重みを下げた"
    }
  }
}
```

否定側の攻撃に `target_id: "PLAN"` がある場合、投票に `plan_evaluation` を含め、該当する攻撃IDをすべてキーにする。各値は `{"status":"partial","reason":"反駁と防御を比較した理由","effect":"関連論点や最終判定への影響"}`。立証状況はプランに対する反駁自体について `established`、`partial`、`failed` を使う。直接の反駁がない試合ではこのフィールドを省略する。

version 2 の票には `weighing_basis: {"source":"judge","criterion":"…","reason":"…","effect":"…"}` を必須とする。提示者は `affirmative`、`negative`、`both`、`judge`。提示された基準の立証、採用理由、勝敗への影響を記述する。


正本ヘッダーに `judge_review: "assigned"` がある場合、票に以下の `review` を必須とする。

```json
{
  "tasks": ["因果と証拠の適用範囲"],
  "focus_ids": ["A-1.solvency"],
  "focus": "担当課題と関連する論点の評価",
  "opposing_argument": "投票先と反対の陣営の最も強い論拠とその評価",
  "flip_condition": "既出の争点に即した、判定が変わり得る条件"
}
```

`tasks` は `next` の `judge_tasks` で当該ジャッジに割り当てられた配列を順序どおり記録する。`focus_ids` は公開済みの論点・反駁・証拠ID（プランを含む）を1件以上指定する。


## 調査の集計

`research_completed` の payload は `{"start_line":2,"queries_used":2,"limit_reached":false,"source_fetch_failures":1,"failure_reason":"原典PDFの取得に失敗"}`。件数は今回の調査分を記録し、`limit_reached` は今回の実行数が調査開始時点の残数と一致した場合に真とする。取得できなかった原典は資料単位で数え、別のURLで同じ原典を確認できた資料は含めない。`failure_reason` は任意で、検索ツールが利用できなかった場合などに使う。集計は正本に保存し、陣営・審判向けの公開スナップショットには含めない。上限到達時だけ、さらに検索したかったかを真偽値 `more_queries_needed` で記録する。`start_line` は対応する開始イベントの正本行番号。旧ログの空payloadも読み込める。
