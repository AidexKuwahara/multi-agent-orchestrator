# 結論の草案

議題: herdr fork の次の進化（第3回）

## 結論（進行役の判断。利用者の指示「herdr の改良を続けて。さらなる進化も検討」に基づき実装まで進めた）
- 今回の1つ目：turn-ask を `--require-idle` で送り、入力前の拒否（agent_not_idle・agent_blocked・capability_unavailable）を not_sent（2）にする。旗なしへ自動で落とさない。`--no-require-idle` は入れない（#3・#4・#5・#7・#8・#9・#20）。範囲は turn-ask だけ（#10・#18）。
- 今回の2つ目：turn-forum status。正本は forum.json と登録（registry）。本文・役割は出さない。「稼働中」と断定せず3段で出す。forum.json に省略可能な saved_at（保存時刻）を足す（#5・#9・#15・#16・#20）。
- 次の版の順：prompt_and_wait と run_wake に同じ旗（agent_not_idle は stall でなく TargetBusyTimeout 側へ）→ 複数ペインへの同時の問い → RESULT.md の版 → 購読による待ち → agent.send_keys の宛先ログ。使用量上限の検知は補助表示だけ（#1・#8・#15・#20）。
- orchestrator に残す：/clear と役の入れ替え（turn-reset は成功条件が未確定。#4・#5・#7）、precheck・forum_check・関門の記録（#1・#20）。

## 終了後の点検

| 対象 | 処置 | 根拠 |
| --- | --- | --- |
