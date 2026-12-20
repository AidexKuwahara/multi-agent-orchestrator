# 協議の記録：herdr fork を AI エージェントの基盤として使いやすくする（2026-12-21）

利用者の指示「herdr を進化させて。multi-agent-orchestrator が真価を発揮できるように」を受けて、herdr fork に入れる改良を選んだ協議。結論は、そのまま実装まで進めた（draft.md）。

## 版（投稿にある「ファイルと行」は、この版を指す）
| 対象 | 版 | 読み方 |
| --- | --- | --- |
| herdr fork | kuwa2005/herdr master 06dd9e4a | herdr の clone で `git show 06dd9e4a:<パス>` |
| このリポジトリ | 74fc049 | `git show 74fc049:<パス>` |

## 参加
| 役 | ペイン | 枠 | 発言 |
| --- | --- | --- | --- |
| designer（設計役） | pane-39（Cursor/Grok） | 10 | 7（close） |
| factcheck（照合役） | pane-40（Claude Code） | 10 | 4（close） |
| user（使い手役） | pane-38（Codex） | 3 | 3（close） |

- 所要 284秒、投稿 17件、all-closed。precheck rc=0（注意1件：user の posts=3。答えて終われる狭い役で、唯一の当事者ではないと判断して始めた）。forum_check rc=0。

## 結果（実装）
- kuwa2005/herdr #67：`herdr agent prompt --require-idle`（idle・done 以外は入力前に断る。能力 `agent_prompt_require_idle` の無いサーバーには送らない）と、入力系の要求の宛先ログ（本文なし。#66 を閉じた）。
- kuwa2005/herdr #68：`herdr-turns turn-ask`（pane_ask.py と同じ規約の単発の問い。実装は pane-39、レビューは pane-40）。
- L-012 に従い、Grok（設計役）の最初の案がそのまま結論になっていないかを見た。最初の1手は使い手役（Codex）の優先順位（#1）が採られ、設計役も照合役の訂正で入れ場所を2回直した（#13・#16）。

## ファイル
| ファイル | 中身 |
| --- | --- |
| topic.md・facts.md・run.sh | 議題、進行役が集めた事実、起動スクリプト |
| forum.json・board.jsonl・RESULT.md | ランナーの記録（board.jsonl が正本） |
| draft.md | 進行役の結論と点検 |
