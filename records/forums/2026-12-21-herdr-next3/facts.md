# 事実（進行役が集めた。2026-12-21）

1. 稼働中の herdr は 0.9.22（kuwa2005/herdr master 9d3c3cda）。前回の協議（multi-agent-orchestrator records/forums/2026-12-21-herdr-next）で入れた #67（agent prompt --require-idle、送信の宛先ログ api.input.target / api.input.completed）と #68（herdr-turns turn-ask）は、実サーバーで動作を確認した（orchestrator PR #40、runtimes/herdr.md 9.5、0.14.0）。
2. 前回の協議で後回しにした候補：(a) 協議の途中経過を見る口（turn-forum status）、(b) RESULT.md の書式の版 / result.json、(c) 使用量の上限の検知（Codex のペインは上限が低く、返事がないとき画面を読んで上限表示を確かめている）、(d) agent.send_keys の宛先ログ、(e) 送信の失敗が「書き込む前」か「書き込んだ後」かの区別。
3. 進行役が今、手で繰り返していること：
   - 役の入れ替え：`herdr agent prompt <pane> "/clear"` → sleep → `herdr agent wait <pane> --until idle --until done`（orchestrator records/forums/*/run.sh）。
   - 複数のペインへ同時に問う：pane_ask.py / turn-ask を1ペインずつ、シェルの背景実行で並べ、全部の終了を待つ。
   - 協議の後の点検：tools/forum_precheck.py（開始前）、tools/forum_check.py（終了後、draft.md の点検表）、records/forum-gates.md への記録。
   - ペインの一覧から部下を探す：`herdr pane list` の JSON を python で読む（label・agent・agent_status）。
4. herdr のサーバー API には購読（src/api/schema/events.rs の Subscription：PaneAgentStatusChanged、PaneOutputMatched など）がある。herdr-turns（scripts/herdr_agent_turns.py、約12,800行）が購読を使っているかは未照合。
5. herdr-turns のサブコマンド：turn-dialog、turn-forum start/stop、turn-ask、ほか turn-team / ハブ（独自改良.md）。turn-forum に status は無い。
6. 未解決の課題：kuwa2005/herdr #36・#40・#41（セキュリティ、利用者の判断待ち）。orchestrator #19（独立意見の段階で fact を出せない）、#20、#22。
7. herdr fork の開発規則：AGENTS.md（新しい JSON の項目は省略可能に、古いサーバーが黙って成功を返しうる変更は capability か新しい method で）。コミットは英語。skills/herdr/SKILL.md はリリースのコミットでのみ変更。
