# 賢者

「賢者」は、AIエージェント同士の討論、意思決定支援、業務遂行を統合するマルチエージェント・オーケストレーション基盤です。このリポジトリには、その構想と設計、道具を置いています。

製品名は「賢者」です（2026-12-23 に利用者が決定）。リポジトリとフォルダの名前は `multi-agent-orchestrator` のままです。

**仕組みの図解と、何がどう進化したかは [docs/EVOLUTION.md](docs/EVOLUTION.md) を参照。** 進化の1件ごとはラベル「進化」の Issue、残っている課題はラベル「課題」の Issue にある。

## 別の PC で使うとき

賢者は案件に依存しない。案件の話は PC ごとの場所に残り、リポジトリには入らない。

1. **`git clone` で持っていく**（フォルダごとコピーしない）。コピーすると、案件の台帳や資料が入った `.local/` と、会話の記録 `herdrlog.md` が付いてくる。コピーで持ってきたときは、起動する前にこの2つを外す。
2. Claude の記憶（`~/.claude/projects/…/memory/`）も PC ごとの物で、案件の話が入っている。持っていかない。
3. `.local/deny-words.txt` を新しく作る（1行1語。その PC の案件の名前・顧客名など、リポジトリに書いてはいけない語）。
4. 台帳の写しを残すなら、`.local/backup-dir.txt` に置き場のフォルダを1行で書く。PC の名前ごとに分かれるので、ほかの PC の写しとは混ざらない。
5. `python3 tools/evolve.py brief` を実行し、「この PC の台帳はまだ空」と出ることを確かめる。

リポジトリに案件の名前が混ざっていないかは、`python3 tools/evolve.py scan --all` で確かめられる。

## 構想

単に複数のAIを接続するのではなく、AgentとRoleを分離し、役割・専門性・責任・権限・判断基準を明確にする。目的に応じて仮想組織を編成し、市場調査から製品企画、設計、開発、検証、改善までを支援する。

中核Roleの例：

- オーケストレーター
- マーケティング責任者
- プロダクトマネージャー（PdM）
- 技術責任者（CTO）
- 品質・リスク管理責任者
- 反対意見・第三者検証担当

## 構成：Role定義の5つの層

Role定義を、案件・実行環境・エージェントをまたいで使い回せるように、5つの層に分けている（2026-12-19 に再設計。旧 `roles/00〜15` からの対応は [移行の対応表](docs/migration/2026-12-19-reusable-roles.md)）。

| 層 | 置き場所 | 中身 |
|---|---|---|
| 共通方針 | [policies/common.md](policies/common.md) | 組み立て順と優先順位、全Agent共通の行動原則と返信ルール |
| 実行環境 | [runtimes/herdr.md](runtimes/herdr.md) | herdr上のペイン間通信、Role割当、並列指示、返信の回収、CLIの実運用手順 |
| Role | [roles/](roles/)、[roles2/](roles2/) | 職務・人物の定義と、回答・見解を多様化する視点Role。両方とも Markdown＋先頭YAML（front matter） |
| 案件 | [scenarios/](scenarios/) | 案件の世界の事実（`context.md`）と、メンバーごとの知見（`notes/<member_id>.md`） |
| 編成 | [teams/](teams/) | 案件で使う各層の版の固定、メンバーとRole・paramsの割り当て |

あわせて、オーケストレーターが使う手順書を [playbooks/](playbooks/) に置く。

| 手順書 | 用途 |
|---|---|
| [orchestration.md](playbooks/orchestration.md) | 起動時のプロトコル、討論プロトコル、タスク管理、意思決定、品質、停止条件、報告 |
| [forum.md](playbooks/forum.md) | 部下どうしの対話と協議の手順。使うときだけ読む |
| [verification.md](playbooks/verification.md) | 大きな確かめ（直し→確かめの往復）の手順。使うときだけ読む |
| [subagent-debate.md](playbooks/subagent-debate.md) | サブエージェントどうしの議論の手順。使うときだけ読む |
| [roleplay-review.md](playbooks/roleplay-review.md) | ロールプレイ型の討論・レビューの進め方（実運用の知見） |
| [forum-agenda-template.md](playbooks/forum-agenda-template.md) | 協議（turn-forum）の議題の末尾に貼る共通の約束と、議題ごとの許可の欄 |
| [lessons.md](playbooks/lessons.md) | 学びの台帳。失敗・原因・規則・根拠と、防ぐ失敗の「出来事のタグ」 |

議論や案件1回ごとの記録は、PC ごとの `.local/records/consults.jsonl`（git に載らない）に残し、[tools/evolve.py](tools/evolve.py) で始める前の確認（brief）、記録（add）、見直しの合図（review）を行う（[orchestration.md](playbooks/orchestration.md) 13.5）。

### Role一覧

| Role ID | 種別 | 定義ファイル | 用途 |
|---|---|---|---|
| orchestrator | function（職能） | [orchestrator.md](roles/orchestrator.md) | 統括。目的の整理、編成、進行、統合、報告 |
| factcheck | function | [factcheck.md](roles/factcheck.md) | 照合の担当。事実の主張を許可された一次資料で確かめて返す。選べる役割で、標準の編成には入れない |
| client_president | persona（人物） | [client_president.md](roles/client_president.md) | 顧客企業の社長。発注者・最終決定者の立場で提案や資料を点検 |
| vendor_account_manager | persona | [vendor_account_manager.md](roles/vendor_account_manager.md) | ITベンダーの実務担当。顧客窓口・講師として実施案に落とし込む |
| vendor_ceo | persona | [vendor_ceo.md](roles/vendor_ceo.md) | ITベンダー社長。自社の範囲・価格・品質・リスクを判断 |
| client_clerk | persona | [client_clerk.md](roles/client_clerk.md) | 顧客企業の事務員（パート）。導入で仕事が変わる側の受け止め方。params を変えて複数人を置ける |
| client_family_clerk | persona | [client_family_clerk.md](roles/client_family_clerk.md) | 顧客企業の社長の配偶者（事務職）。経営者の家族と事務担当の二重の立場からの声 |

上記は既存の7 Role。選べる**専門職159種（14分野）**を追加しており、`roles/` の166 Roleから目的に合うものを選べる。各専門職の定義には固有の専門知識、調査手順、典型的な失敗、成果物、評価基準、権限・制約がある。

- [専門職Roleカタログ](docs/specialist-role-catalog.md)：分野別159職種の索引と選定・拡充手順。
- [勤怠・労務専門Roleの選定と連携](docs/labor-attendance-role-guide.md)：法務10職種、労務・勤怠29職種の連携、根拠照合、決定表とテスト。

Role は担当の視点を定義するもので、AIの資格・専門知識の正しさを保証しない。必要な専門職だけを編成し、許可された一次資料と人間のレビューで検証する。

**視点Role28種（`roles2/`）** は専門職とは別のライブラリ。生活者・学生・行政・政治の架空人物、文化・創作キャラクター、動物の擬人化を使い、専門家が見落としやすい素朴な疑問、懸念、発想を引き出す。全194 Role（`roles/` 166＋`roles2/` 28）。

- [視点Roleカタログ](docs/perspective-role-catalog.md)：28種類の視点、選定手順、混合チームの例。
- すべて `kind: persona`。Role ID は両ディレクトリで一意とし、team の `role` には従来同様IDを指定する。変換器は両方を検索し、重複・存在しないID・`roles2/` の非persona型はエラーとする。
- 模擬意見は実在者の確認・属性全体の代表意見・専門的な根拠ではない。必要なら実際の利用者調査、専門職の確認と独立した事実照合を行う。

### 起動時の指示の組み立て

メンバーごとに、次の順に連結して渡す。

1. 共通方針（`policies/common.md`）
2. 実行環境（例：`runtimes/herdr.md`）
3. Role（`roles/<id>.md` または `roles2/<id>.md`）。オーケストレーターには `playbooks/` を続ける
4. 案件のファイル（`teams/<案件>.yaml` の `scenario_files` で指定。省略時は `context.md` だけ）と、同じ team ファイルでそのメンバーに埋めた params

優先順位は次のとおり。

- 上位の層の制約を、下位の層で緩めてはならない。
- 案件が Role に対して埋められるのは、Role の front matter の `params` で宣言された項目だけ。Role の params に既定値は置かず、未指定の項目は不明として扱う。
- いずれの層も、実行環境のシステム指示・ツール権限・組織の規程より下位にある。Role の指示文はセキュリティ境界ではない。

例：[teams/ai-adoption-support.yaml](teams/ai-adoption-support.yaml)（中小企業へのAI秘書の導入支援と事務員向け研修のロールプレイ）。

### 形式と版

- 各ファイルの先頭のYAML（front matter）は、[schemas/](schemas/) のJSON Schemaで形式を定める（Role は `role.schema.json`、共通方針・実行環境・手順書・案件は `document.schema.json`、編成は `team.schema.json`）。
- 版は semver（`MAJOR.MINOR.PATCH`）で、各ファイルの front matter の `version` に書く。teamファイルで、使う版を固定する。
- teamの params が Role の宣言にあるか、`scenario_files` が実在するかは、JSON Schema だけでは検査できない。変換器 [tools/compose_team.py](tools/compose_team.py) がこれらを検査し、herdr 用の `team.toml` とメンバーごとの brief を生成する（生成物は git に入れない）。PyYAML は変換器だけの依存。
- 変換器はリーダー（進行役）にも `brief_file` を出す。herdr 側では、リーダーの brief を `plan.json` の `brief_ack` で確かめる。メンバーは返信の `BRIEF_ACK` で確かめる。
- 変換器に人数の上限は既定で無い（利用者の判断 2026-12-22。herdr の turn-team も kuwa2005/herdr #84 で上限を外した）。`--max-panes` を付けたときだけ上限で止める。
- `mode` は team ファイルの member、または `--mode MEMBER_ID=read|write` で指定する。どちらも無ければ `read`。`--goal` が無ければ team の `title` を `goal` にする。
- 起動時の渡し方：team の経路では herdr が `brief_file` を読み、メンバーに読ませる（kuwa2005/herdr 06dd9e4a の `scripts/herdr_agent_turns.py` 8756〜8875・9299〜9304行）。協議（turn-forum）には役割の説明ファイルを渡す引数が無いので、役割は `--role` の短い文で渡し、長い資料は議題の「読んでよい資料」に書く。

### 案件の知見（notes）の扱い

- 案件の中で分かった役の傾向は、`scenarios/<案件>/notes/<member_id>.md` にメンバーごとに書く。Role 本文には書かない。
- 誰に渡すかは、teamファイルの `scenario_files` で決める。何も書かなければ `context.md` だけを渡し、notes は渡らない。
- 推奨：オーケストレーター（進行役）には、全員分の notes を渡す。各メンバーには、自分の notes だけを渡す。他のメンバーの notes は渡さない（意見が寄るのを防ぐため）。役が型どおりに振る舞うかを試したい回は、notes を外す。
- 複数の案件で同じ傾向が確かめられたら、Role 本文へ一般化して移し、Role の版を上げる。

### 新しい案件で Role を再利用する手順

例：介護向けアプリの企画を、オーケストレーター、業界マーケティング担当、PdM、利用者代表で討論する場合。

1. **案件の前提を書く。** `scenarios/care-app-planning/context.md` を作り、front matter（`id`・`version`・`layer: scenario`・`title`）と、案件の世界の事実（対象の利用者、目的、制約、決まっていること）を書く。Role の権限や制約を変える内容は書かない。
2. **Role を選ぶ。** `roles/` と `roles2/` から使える Role を選ぶ（例：`orchestrator`、`ordinary_person`）。[専門職Roleカタログ](docs/specialist-role-catalog.md) と [視点Roleカタログ](docs/perspective-role-catalog.md) を先に検索する。該当しない Role は、`schemas/role.schema.json` に沿って `roles/<id>.md`、専門職とは別の創作視点・生活者視点なら `roles2/<id>.md` を新しく作る。案件に固有の事実は Role に書かず、差し替えたい項目は `params` として宣言する（既定値は置かない）。
3. **編成を書く。** `teams/care-app-planning.yaml` を作り、使う共通方針・実行環境・手順書・案件・各 Role の版を固定する。メンバーごとに `params`（`required: true` の項目は必須）と `scenario_files` を指定する。
4. **確かめる。** front matter がスキーマに合うか、team の params が Role の宣言にあるか、`scenario_files` が実在するかを確かめる。
5. **起動する。** メンバーごとに「共通方針 → 実行環境 → Role（＋手順書）→ 案件のファイル → params」の順に連結して渡す（herdr 上の送り方は [runtimes/herdr.md](runtimes/herdr.md) 第9章）。
6. **終わったら残す。** 決定・未確定事項は `docs/discussions/` に、役の傾向は `scenarios/care-app-planning/notes/<member_id>.md` に書く。

現時点のRole定義は初期案であり、実際の運用結果に応じて改訂する。

## 検討記録

| 日付 | 記録 |
|---|---|
| 2026-12-18 | [Role設計と組織編成](docs/discussions/2026-12-18-role-and-organization.md) |
| 2026-12-19 | [移行の対応表：roles/ の再設計](docs/migration/2026-12-19-reusable-roles.md) |

## 記録の方針

- 検討経緯、設計案、判断の根拠、反対意見、未確定事項を区別する。
- 会話に基づく提案は確定仕様と混同しない。
- 検討記録は `docs/discussions/` に日付付きで残す。
- 仕様や実装方針が確定したら、設計文書やIssueに整理する。

現時点は構想・検討段階であり、実装仕様は未確定。
