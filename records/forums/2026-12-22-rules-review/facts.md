# 事実（2026-12-22、進行役 pane-32 がまとめた）

## 1. 利用者の新しい指示（2026-12-22）
- 部下はこれまで最大3ペイン（Codex・Cursor/Grok・Claude 各1）だった。これからは herdr のペインを最大7つまで増やして部下にできる。
- 新しいペインを作るときは、左右・上下に割り振り、不格好にならないように分割する。
- 各ペインには claude・codex・agent（Cursor）を「リーダー（進行役）と同じ権限」で起動できる。Claude は `--permission-mode auto`、Codex と agent は `--yolo`（利用者が確認済み）。
- 利用者の言葉：「multi-agent-orchestrator を改良します」「いまのルールについて議論してください」。

## 2. 今の部下（この協議の参加者。2行×3列の等分）
| ペイン | 位置 | AI |
|---|---|---|
| pane-32（w3F:p1） | 左上 | 進行役（Claude） |
| pane-16（w3F:p6） | 中上 | Claude |
| pane-17（w3F:p7） | 右上 | Cursor（Grok 4.7） |
| pane-18（w3F:p8） | 左下 | Codex（使用量の上限が低い） |
| pane-19（w3F:p9） | 中下 | Claude |
| pane-20（w3F:pA） | 右下 | Cursor（Grok 4.7） |
作り方：`herdr pane split <pane> --direction right|down --ratio <r> --cwd <dir> --no-focus` で分け、`herdr agent start <name> --kind claude|codex|cursor --pane <id> -- <args>` で起動した（5つとも数十秒で準備完了）。

## 3. 今のルールの置き場所（読むだけ）
- policies/common.md（共通方針）、runtimes/herdr.md（herdr 上の運用。第10章に Codex の枠、第11章に起動し直し、11.1 に起動コマンドの表）
- playbooks/orchestration.md（Step 1〜5、討論、品質、第13章の自己改良と台帳）、playbooks/lessons.md（学び L-001〜L-016）、playbooks/forum-agenda-template.md
- roles/、teams/（標準の編成。版の固定）、tools/（evolve.py、forum_precheck.py、forum_check.py、compose_team.py、pane_ask.py）
- records/consults.jsonl（議論の台帳 c0001〜c0013、見直し r0001・r0002）

## 4. 直近の出来事（12/21〜22、台帳 c0012・c0013 と進行役の記録）
- 他案件の依頼で、Issue の古いコメントを今の事実として判断し、依頼元に訂正された（L-016 を追加）。部下2人も同じ記述を根拠にしていた。
- 受信キュー（herdr #79）で「書いた」の知らせを送ったが、受け手が作業を続けて手が空かず、3通が期限切れ、4通が待ちのまま。受け手は返事のファイルを読んで進めていた。
- Codex は自分のペインから turn-notify を送れず、完了は成果物のフォルダを見て確かめた。
- Claude Code の更新の前後に渡した指示が動かず、送り直した。役を替えるときに /clear をせずに渡した（L-004 に反した）。
- 他案件の手伝いで、顧客の情報を含むので「Grok には渡さない」と依頼元が条件を付けた。Claude と Codex だけで進めた。
- 1件の依頼が 46 件の判断に膨らみ、部下2人に分けて点検した（協議にはせず、ファイルで回答させた）。

## 5. 台帳の見直しの要点（tools/evolve.py brief。全文は brief.txt）
- 議論 13 回。合図が出たのは unverified-claim（重、c0013。処置済み L-016）など。
- 役と AI の組み合わせの観察表がある（推奨には使わない、交絡あり）。

## 6. 協議の道具の上限（進行役が確かめた）
- herdr-turns の turn-forum は参加者 2〜4 人まで（kuwa2005/herdr origin/master の scripts/herdr_agent_turns.py の FORUM_MAX_MEMBERS = 4）。tools/forum_precheck.py も同じ上限（MAX_MEMBERS = 4）。部下が5人以上いても、1回の協議に入れられるのは4人まで。
- そのため今回は協議を4人で行い、Codex（pane-18）の使い手役の意見は、協議の前にファイルで聞いて下の 7 に貼る。

## 7. 使い手役（Codex、pane-18）の意見（協議の前にファイルで聞いたもの。原文のまま）
使い手役の意見（頻度の実測はないため、事実から見た発生しやすさ順）
1. 指示が届いたか・着手したか不明なまま待つ。更新前後の不達や役替え時の文脈残りで、部下も何を実行すべきか迷う。
   改善：依頼ID・役・入力・出力先・期限を固定書式で渡し、役替えは /clear 後に再投入、受領・着手を記録して未受領だけ再送する。
2. 回答を書いても完了通知が届かず、通知待ちが残る。Codex では送信自体ができず、成果と通知の状態が食い違う。
   改善：回答ファイルと依頼ID付きの完了状態を正本にし、進行役が定期確認する。通知は補助にして、確認済み依頼への再送を止める。
3. 渡された古い情報を複数の部下が共通の事実と思い込み、点検を増やしても同じ誤判断になる。
   改善：回答を「確認済み事実（出典・確認時点）／推測／未確認」に分け、結論を左右する現状は一次情報で再確認する。
最大7人で最も壊れやすい点：進行役の割り振り・回収・統合。全員を一度の協議に入れられず、回答待ちと判断の抜けが増える。
   改善：単一の依頼一覧で担当・状態・成果物・依存先を管理し、協議は上限4人の論点別に分け、各結論を進行役が一覧へ統合する。
