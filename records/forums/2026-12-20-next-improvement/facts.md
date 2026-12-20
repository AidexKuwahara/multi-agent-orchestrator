# 進行役が集めた事実（2026-12-20）

## これまでの協議の規模（board.jsonl の投稿数、担当ごと）
- 架空30課題 f01〜f10：各 18〜21 投稿、3人。枠8の人はほぼ枠を使い切り、枠3〜5の人（Codex 担当が多い）は3〜5。
- m10：20投稿。#2131 フレックス：23投稿（roumu 12・factcheck 7・system 4）。#2132 直行直帰：16投稿、所要 約6分。
- 1回の協議の所要：195〜360秒の例が多い（run.out）。

## 道具の上限（herdr fork の scripts/herdr_agent_turns.py、master 06dd9e4a と同じ内容）
- FORUM_MIN_MEMBERS = 2、FORUM_MAX_MEMBERS = 4、既定の総投稿 40、1人の既定枠 8、1回の起こしで受理 3件、未回答の質問は同時に 2 まで。
- ファイルは 1 本で 12,406 行。
- 部下の役替えは /clear で行う。/clear では MCP の設定は読み直されない（Issue #24）。

## 未解決の課題（AidexKuwahara/multi-agent-orchestrator の Issue）
- #19 独立意見の段階で照合した事実を fact で出せない
- #20 学びの台帳の多くが独立未確認、根拠が一時領域（/tmp 配下）にある
- #21 決めたが手順書・道具に未反映の規則
- #22 エージェントごとの癖を規則にできるほど確かめていない（役割・枠と AI の種類が交絡）
- #23 Web 調査の道具の運用の残り
- #24 部下のペインを起動し直す手順が無い
- herdr fork の open：#36 #40 #41（いずれも security、未署名の更新・plugin の build 実行など）

## 部下の現状
- pane-38 Codex（使用量の上限が低い）、pane-39 Cursor/Grok、pane-40 Claude Code。進行役は pane-32 Claude Code。
- 同じ PC で他にも30以上のペインが動いている（他案件）。
