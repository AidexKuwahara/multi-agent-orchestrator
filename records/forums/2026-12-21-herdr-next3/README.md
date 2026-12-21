# 協議の記録：herdr fork の次の進化（第3回、2026-12-21）

利用者の指示「herdr の改良を続けて。さらなる進化も検討」を受けて、次に入れる改良と、その先の道筋を決めた協議。結論は、そのまま実装まで進めた（draft.md）。

## 版（投稿にある「ファイルと行」は、この版を指す）
| 対象 | 版 | 読み方 |
| --- | --- | --- |
| herdr fork | kuwa2005/herdr master 9d3c3cda（0.9.22） | herdr の clone で `git show 9d3c3cda:<パス>` |
| このリポジトリ | a1ada2b | `git show a1ada2b:<パス>` |

## 参加
| 役 | ペイン | 枠 | 発言 |
| --- | --- | --- | --- |
| designer（設計役） | pane-40（Claude Code） | 10 | 5（close） |
| factcheck（照合役） | pane-39（Cursor/Grok） | 10 | 10（上限） |
| user（使い手役） | pane-38（Codex） | 3 | 3（close） |

- 前回（herdr-next）と設計役・照合役を入れ替えた（L-012：Grok は立場を保ちやすい。今回は照合役に置いた）。
- 所要 268秒、投稿 21件、all-closed。precheck rc=0（注意1件：user の posts=3。狭い役で唯一の当事者ではないと判断）。forum_check rc=0。

## 結果（実装）
- kuwa2005/herdr #69：turn-ask を `--require-idle` で送り、入力前の拒否を「送っていない」（2）に分ける。`turn-forum status`（forum.json と登録だけを読み、本文と役割は出さない。「稼働中」と断定しない3段の表示）。レビューは pane-40（重い指摘なし）。
- kuwa2005/herdr #70：ランナー（prompt_and_wait）も idle / done の相手には旗を付けて送る。協議は厳しく（unknown に送らない、旗の無い herdr では送らない）、チーム・ハブ・対話は旗の無い herdr で旗なしに戻る（状態を確かめ直し、警告を一度出す）。レビューは pane-39（重い指摘2件のうち、旗なしに戻す前の確かめ直しを直した。協議の待ち上限・PromptNotSent を停滞に数える点は、前からの扱いで理由を PR に書いて残した）。
- 実ペインでの確認：#70 の版で2人の短い協議を配達し（all-closed、配達はすべて queued）、途中で `turn-forum status` が「未終了・ランナーらしきプロセスあり」、終了後に「最終記録で終了」と出た。この確認で、終わる前に outcome=running を終了理由として出す誤りが見つかり、#70 で直した。
- 進行役の誤り：この動作確認の協議（議題は「1行で答えて close」だけ）を、precheck が rc=1（議題に「共通の約束」「許可の欄」が無い）を返したのに起動した。起動の行を `;` でつないでいたためで、9.8 の「precheck を通す形だけで起動する」に反した。議題を作る協議でなくても、起動は `|| exit 1` の形にする。
- 設計役（Claude）は最初の案（役の入れ替えの一手化と send_keys のログ）を、照合役と使い手役の根拠で2回取り下げた（#5・#10）。使い手役（Codex）も最初の案（status と同時の問い）を #4 で直した。照合役（Grok）は #18 で範囲を狭める側に立場を変えた。

## 次の版の道筋（#20）
1. 複数のペインへ同時に問う（turn-ask の複数宛先）
2. RESULT.md の書式の版
3. 購読（events）による待ち（今はポーリング）
4. agent.send_keys の宛先ログ
5. 使用量の上限の検知（画面の文言での補助表示だけ）

orchestrator に残すもの：/clear と役の入れ替え（成功条件が未確定）、precheck・forum_check・関門の記録。

## ファイル
| ファイル | 中身 |
| --- | --- |
| topic.md・facts.md・run.sh | 議題、進行役が集めた事実、起動スクリプト |
| forum.json・board.jsonl・RESULT.md | ランナーの記録（board.jsonl が正本） |
| draft.md | 進行役の結論と点検 |
