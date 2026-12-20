# 確かめ直し（Issue #20 の最初の1手）

- 日付：2026-12-20
- 確かめた人：pane-38（Codex）。/clear の後、このフォルダと README.md の版の票だけを使った。協議では懐疑役で、この主張には触れていない
- 対象：board.jsonl の seq 8（照合役 pane-40）の箇条「#3：README.md L78 …」
- 問い：/tmp/claude-1000/s/283028926011/scratchpad/evo13/recheck_q.md（一時領域。要点は上の対象と下の判定）

## 判定
| 点 | 判定 |
| --- | --- |
| 1. README.md 78行の「brief_file 対応が入るまで人が連結」は古い | 再現できた（team の経路について。turn-forum には広げられない） |
| 2. スクリプト 8756〜8875行に team の brief_file がある | 再現できた（9299〜9304行で、役割の説明ファイルを読ませる指示も作る） |
| 3. turn-forum の引数は --role だけで、brief_file は無い | 誤り（--member・--topic-file なども引数にある）。ただし「役割の説明ファイルを渡す引数は無い」という意味なら再現できた |

- 資料が足りたか：このフォルダと版の票だけで判定できた。足りない資料は無い。
- 協議の中では誰もこの言い過ぎに気づかなかった。照合役の主張も、確かめ直しの対象になる。

## 回答の原文
対象原文
記録フォルダ records/forums/2026-12-20-next-improvement/board.jsonl の8行目（seq 8、from factcheck）の body から、該当箇条を原文どおり引用する。

> - #3：README.md L78「herdr 側の brief_file 対応が入るまで人が連結」は古い。team の経路には brief_file がある（スクリプト L8756-8875）。turn-forum の引数は --role だけ（L11989）で、brief_file は無い。

版は記録フォルダの README.md「版」に従い、このリポジトリは0527826、herdr の scripts/herdr_agent_turns.py は06dd9e4aを使用した。

1. 判定：再現できた（「古い」は team 経路について）。
このリポジトリ0527826、README.md L78：
> - 起動時の渡し方は、herdr 側の `brief_file` 対応が入るまで、従来どおり人が連結する。

行番号は一致する。投稿のかぎ括弧内は逐語引用ではなく省略した表現だが、趣旨は一致する。同README L75は変換器が「herdr 用の `team.toml` とメンバーごとの brief を生成する」と記す。下記2のとおり、指定されたherdr版にはteamのbrief_file読込とメンバーへの読取り指示が実装されている。このため、teamの説明として「対応が入るまで」とする記述は古いと判定できる。turn-forumにも対応済みという意味には広げられない。

2. 判定：再現できた。
herdr 06dd9e4a、scripts/herdr_agent_turns.py L8756：
> # Optional per-member brief file (team.toml ``brief_file``). The brief is never

同L8782：
>     brief_file: str = ""

同L8832、L8835（load_team_file内）：
>         brief = member.get("brief_file")
>             member["brief_file"] = str((path.parent / brief.strip()).expanduser().resolve())

同L8863（read_team_brief_token内）：
>         text = brief.read_text(encoding="utf-8")

引用されたL8756〜8875内に、teamメンバーの属性・設定の読込・brief本文の読込が存在する。さらに同L9299〜9304にはmember.brief_fileがある場合の指示生成があり、L9302は次のとおり。
>             f"最初に、あなたの役割の説明ファイル {member.brief_file} を読み、その内容に従ってください"

名前があるだけでなく、team経路で利用する処理も確認できる。

3. 判定：誤り（「引数は --role だけ」という断定）。ただし、brief_file用の引数が無い点は再現できた。
herdr 06dd9e4a、scripts/herdr_agent_turns.py のextract_turn_forum_argv（L11977〜12010）を確認した。L11989は確かに次の行であり、行番号のずれはない。
>     parser.add_argument("--role", action="append", default=[])

しかし、その前後には次の引数もある。
L11988：
>     parser.add_argument("--member", action="append", default=[])
L11990〜11991：
>     parser.add_argument("--topic", default="")
>     parser.add_argument("--topic-file", type=Path)

引数定義全体のL11987〜12003には、投稿数・時間などの引数もあり、「--roleだけ」は字義どおりには誤り。一方、この定義全体に--brief-fileやbrief_fileを受け取る引数は無い。L12023〜12028では--roleをNAME=TEXTとして扱い、L12027にも次の記述がある。
>             raise RuntimeError(f"--role must be NAME=TEXT, got {spec!r}")

役割説明の専用入力について「--roleはあるが、brief_file用引数は無い」という限定した意味なら再現できる。--topic-fileは議題のファイルであり、メンバー別brief_fileの引数ではない。

資料の充足
指定された記録フォルダの版指定と投稿原文、このリポジトリ0527826、herdr 06dd9e4aだけで、上記3点を判定できた。足りない資料は無い。実際の実行環境がどの版だったか、いつREADMEが古くなったかまでは今回の判定に含めていない。
