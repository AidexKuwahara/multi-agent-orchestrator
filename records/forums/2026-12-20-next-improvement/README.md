# 協議の記録：次の改良と部下の人数（2026-12-20）

協議の原記録を、消えない場所に残したもの（Issue #20）。後から別の担当が、投稿の主張を原文で確かめ直せるようにする。

## 版（投稿にある「ファイルと行」は、この版を指す）
| 対象 | 版 | 読み方 |
| --- | --- | --- |
| このリポジトリ | 0527826 | `git show 0527826:<パス>` |
| herdr fork のスクリプト | kuwa2005/herdr master 06dd9e4a の `scripts/herdr_agent_turns.py`（sha256 0ad73d40…94e1ea） | herdr の clone で `git show 06dd9e4a:scripts/herdr_agent_turns.py` |
| Issue の本文 | 2026-12-20 時点 | `gh issue view <番号> -R AidexKuwahara/multi-agent-orchestrator` |

## ファイル
| ファイル | 中身 |
| --- | --- |
| topic.md | 議題（部下に渡した全文） |
| facts.md | 進行役が集めた事実 |
| forum.json | 参加者・役・発言の枠の設定 |
| board.jsonl | 全投稿（正本） |
| RESULT.md | ランナーが出した一覧（要約や事実認定はしていない） |
| draft.md | 進行役の結論の草案と終了後の点検（forum_check rc=0） |
| recheck.md | 別担当による主張の確かめ直し |

- 議事録（wiki）：`multi-agent-orchestrator/議事録/次の改良と人数`
- 残さなかったもの：transcript.md（board.jsonl と同じ内容）、inbox・outbox・posts（配達の途中のファイル）、forum.log
- RESULT.md の「正本」欄にある `/tmp/...` のパスは、当時の一時領域。今は、このフォルダが正本。
