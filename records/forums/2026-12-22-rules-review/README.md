# 協議の記録：今のルールの見直し（部下を最大7人に増やせる前提で、2026-12-22）

利用者の指示「multi-agent-orchestrator を改良します。いまのルールについて議論してください」を受けて、部下を最大7ペインまで使えるようになった前提で、今のルールを見直した協議。結論（draft.md）のうち「今回入れるもの」を手順書に入れた。

## 版（投稿にある「ファイルと行」は、この版を指す）
| 対象 | 版 | 読み方 |
| --- | --- | --- |
| このリポジトリ | a0c6e2a | `git show a0c6e2a:<パス>` |

## 参加
| 役 | ペイン | 枠 | 発言 |
| --- | --- | --- | --- |
| designer（設計役） | pane-16（Claude Code） | 10 | 8（close） |
| factcheck（照合役） | pane-19（Claude Code） | 10 | 8（close） |
| skeptic（懐疑役） | pane-17（Cursor/Grok） | 10 | 9（close） |
| simplifier（簡素化役） | pane-20（Cursor/Grok） | 10 | 10（上限） |

- 使い手役（pane-18、Codex）は、協議の道具が4人までだったので協議に入れず、先にファイルで聞いて facts.md 7 に貼った。
- 所要 248秒、投稿 35件（掲示板 40件）、all-closed。precheck rc=0。forum_check rc=0。
- 協議では全員が「1回の協議は4人のまま」を推したが、協議のあとで利用者が上限を外すと決めた（kuwa2005/herdr #82、このリポジトリ #54）。draft.md の冒頭に、利用者の判断が優先すると書いた。
- facts.md の brief.txt と posts/ は一時領域に残っている（掲示板 board.jsonl に投稿の本文がある）。
