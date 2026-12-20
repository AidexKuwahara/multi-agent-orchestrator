# 進行役が集めた事実（2026-12-21、確かめた範囲。推測は推測と書く）

## 版
- herdr fork：kuwa2005/herdr master 06dd9e4a（作業ツリー /home/ubuntu/workspace/herdr は別ブランチなので、`git -C /home/ubuntu/workspace/herdr show origin/master:<パス>` で読む）
- orchestrator：AidexKuwahara/multi-agent-orchestrator main 74fc049

## orchestrator が herdr の外に作った・手でやっている補い（＝herdr の足りないところの候補）
1. tools/pane_ask.py：問いを送り、回答をファイルで受け取る。1行目に nonce、最終行に ANSWER_END。送る前に idle/done まで待つ。終了コード 0 受理／1 不揃い／2 未送信／3 配送不明。理由は「画面から長い回答が読めない（Claude Code は代替画面）」（L-002、runtimes/herdr.md 9.5）。
2. 配送不明（終了コード 3）の確かめ方：画面で nonce を探す＋サーバーログ。サーバーログ（~/.config/herdr/herdr-server.log）の agent.prompt には宛先のペインが残らない（kuwa2005/herdr #66）。
3. `herdr pane send-text` は Enter を押さない。続けて send-keys Enter が要る（runtimes/herdr.md 第3章）。
4. 役の入れ替えは `herdr agent prompt <pane> "/clear"` を送り、idle になるまで wait する手順を毎回スクリプトに書いている（L-004、協議の run.sh）。
5. Codex は使用量の上限に達すると返事をしなくなる。herdr の agent_status ではそれが分からず、進行役が画面で上限を確かめる（L-005）。
6. 部下の起動し直しは、process-info で起動コマンドを読み、手で打ち直す手順（runtimes/herdr.md 第11章、課題 #24）。/clear では MCP の設定は読み直されない。
7. Cursor の CLI で Grok を動かしているペインは、herdr pane list で agent=cursor と出る。Grok の CLI（agent=grok）とは別物として扱われる。
8. 協議（turn-forum）を始める前の規則の照合は tools/forum_precheck.py で行うが、ランナーは precheck を通さずに起動できる（records/forums/2026-12-21-pipeline-ab の A #7・B #6）。
9. 独立意見の段階では open/pass しか受理されず、照合役の fact を出せない（課題 #19。herdr fork #53 は配達票で案内するだけ）。
10. 協議の終了後の点検（tools/forum_check.py）は RESULT.md の見出しを読む。RESULT.md の形はランナーの版で何度も変わった（runtimes/herdr.md 9.8 の5）。
11. 協議の所要は 3.5〜7分。進行役はランナーを背景で走らせ、終了を待つ。途中経過を見る口は board.jsonl を直接読むこと。

## herdr fork の現状（主なもの、FORK_FEATURES.md より）
- herdr-turns（scripts/herdr_agent_turns.py、Python）：リーダーハブ（部下最大7）、turn-team、turn-forum（2〜4人）、turn-dialog。
- herdr 本体（Rust）：pane / agent（list・get・read・send-keys・wait・prompt・start・explain など）／workspace／worktree／notification／session／api。
- 開いた Issue：#66（ログに宛先）、#36・#40・#41（セキュリティ。利用者の判断待ちの別の線）。

## 制約
- 本家 herdrdev/herdr には PR・Issue を出さない。fork の master へ PR。コミットは英語・小文字の conventional commits。
- 稼働中の herdr サーバーと ~/.local/bin/herdr には触らない（試すときは開発用のビルドと別セッション）。
