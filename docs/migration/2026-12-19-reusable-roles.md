# 移行の対応表：roles/ の再設計（2026-12-19）

- 目的: Role定義を、案件・実行環境・エージェントをまたいで使い回せる構造に作り直す。
- 経緯: T03（Role再利用設計）の討論で合意した決定事項1〜9に基づく。
- 旧ファイルは残していない。旧版の全文は git の履歴（このブランチの分岐元のコミット）で参照できる。

## 1. 新しい構造

| 層 | 置き場所 | 中身 |
|---|---|---|
| 共通方針 | `policies/common.md` | 組み立て順と優先順位、全Agent共通の行動原則、担当Agentの返信ルール |
| 実行環境 | `runtimes/herdr.md` | herdr固有の通信・返信回収・CLI手順 |
| Role | `roles/<id>.md` | Markdown＋先頭YAML（front matter）。形式は `schemas/role.schema.json` |
| 手順書 | `playbooks/*.md` | オーケストレーションの手順、ロールプレイの進め方 |
| 案件 | `scenarios/<案件>/context.md`・`notes/<member_id>.md` | 案件の世界の事実と、役ごとの知見 |
| 編成 | `teams/<案件>.yaml` | 各層の版の固定、メンバーと Role・params の割り当て。形式は `schemas/team.schema.json` |

## 2. ファイル単位の対応

| 旧ファイル | 新しい置き場所 |
|---|---|
| `roles/00_orchestrator.md` §1〜5・§13・§14・最終指示 | `roles/orchestrator.md` |
| `roles/00_orchestrator.md` §6〜12 | `playbooks/orchestration.md`（章番号は旧版のまま） |
| `roles/01_herdr_system.md` §1〜5・§7〜9 | `runtimes/herdr.md`（章番号は旧版のまま） |
| `roles/01_herdr_system.md` §6 | 環境によらない部分は `policies/common.md` 第3章。herdr固有の部分は `runtimes/herdr.md` §6 |
| `roles/01_herdr_system.md` §10 | `playbooks/roleplay-review.md` 第1〜4章 |
| `roles/10_client_president.md` | `roles/client_president.md` |
| `roles/11_vendor_account_manager.md` | `roles/vendor_account_manager.md` |
| `roles/12_vendor_ceo.md` | `roles/vendor_ceo.md` |
| `roles/13_client_clerk_a.md` | `roles/client_clerk.md`（型）＋ `teams/ai-adoption-support.yaml` の `clerk_a`（params） |
| `roles/14_client_clerk_b.md` | `roles/client_clerk.md`（型）＋ `teams/ai-adoption-support.yaml` の `clerk_b`（params） |
| `roles/15_client_family_clerk.md` | `roles/client_family_clerk.md` |

## 3. 節単位の対応（persona の Role：旧10〜15）

| 旧の節 | 新しい置き場所 |
|---|---|
| 見出しの Role ID・Version・適用対象 | front matter（`id`・`version`）と本文冒頭。版は 0.1.0 → 0.2.0 |
| §1 役割と立場 | Role 本文 §1。業種・会社の規模は params（`industry`、`company_profile`）と `scenarios/ai-adoption-support/context.md` 第1章 |
| §2 前提 | 一般的な部分は Role 本文 §2 と front matter の `knows`・`unknowns`。案件の事実は `context.md` 第2〜4章 |
| §3 関心・感情・本音 | Role 本文 §3。AI秘書に特有の経緯（旧10 §3 の一部）は `context.md` 第5章 |
| §4 判断基準 | Role 本文 §4、front matter の `perspective` |
| §5 話し方・口調 | Role 本文 §5。年代・方言は params `speech_style` |
| §6 権限と制約 | Role 本文 §6、front matter の `authority`・`constraints`。全Role共通の禁止は `policies/common.md` 第2章 |
| §7 herdr上での返信ルール（6ファイルで重複） | 環境によらない部分は `policies/common.md` 第2〜3章。【pane-番号 役名】と「直接送らない」は `runtimes/herdr.md` §6 |
| §8 引き出すとよい問い | Role 本文 §8（そのまま） |
| §9 これまでの討論で分かった傾向 | `scenarios/ai-adoption-support/notes/<member_id>.md`（本文はそのまま。メンバーごとに1ファイル） |

## 4. 旧10〜15の個別の移動

| 旧の記述 | 新しい置き場所 |
|---|---|
| 旧10 §2：AI秘書の基本操作・用途・「★要確認★」の決まり・訪問1回ごとの有償契約・範囲内無償の経験 | `context.md` 第2章・第4章 |
| 旧10 §2：製品ごとの記憶の置き場所を区別できていない | `context.md` 第3章（Role 本文には一般化した形で残した） |
| 旧10 §3：出張先でAI秘書が止まる・育てた秘書が消える・先に自動化した後ろめたさ | `context.md` 第5章（Role 本文には一般化した形で残した） |
| 旧10 §5：40代の経営者、一人称、方言を使わない | `teams/ai-adoption-support.yaml` の client_president の params `speech_style`（Role に既定値は置かない） |
| 旧12 §1：自社の規模と事業 | `teams/ai-adoption-support.yaml` の vendor_ceo の params `company_profile` と `context.md` 第1章（Role に既定値は置かない） |
| 旧12 §2：導入したAIの仕組みの概要（AI秘書、チーム向けプラン、クラウドの記憶） | `context.md` 第3章（Role 本文には一般化した形で残した） |
| 旧13・14：A と B の違い（業務範囲、PCスキル、契約の覚え方、気持ちの出発点、反応しやすい点、口調） | `teams/ai-adoption-support.yaml` の `clerk_a`・`clerk_b` の params。共通部分は `roles/client_clerk.md` に統合（両方の箇条を合わせた） |
| 旧14 §2：（仮）で答えてきた PCスキル・契約の内容 | params と `notes/clerk_b.md`「事務員Bが（仮）で答えてきた設定」 |
| 旧15 §2：「家族として自然に事務を担うようになった」と答えた例 | `notes/family_clerk.md`「配偶者役が（仮）で答えた例」 |
| 旧15 §5：方言は起動時に指定 | params `speech_style` |

## 5. 旧00・旧01の個別の移動

| 旧の記述 | 新しい置き場所 |
|---|---|
| 旧00 見出しの「本書に続いて 01 を読み込む」 | `roles/orchestrator.md` 冒頭の「一緒に読み込むもの」 |
| 旧00 §5.1・§5.3 | `roles/orchestrator.md` 本文 §5（そのまま）と front matter の `authority`・`constraints`（要約） |
| 旧00 §13 の「Role の指示文はセキュリティ境界ではない」 | `roles/orchestrator.md` §13（そのまま）と `policies/common.md` 第1章 |
| 旧00 §14 評価基準 | `roles/orchestrator.md` §14（そのまま）と front matter の `evaluation` |
| 旧01 §8 の「第9章・第10章は…」 | `runtimes/herdr.md` §8（第10章を playbook へのリンクに置き換え） |
| 旧01 §10.2「字数の目安（9.5）」、§10.3「（第4章）」 | `playbooks/roleplay-review.md`（参照先を `runtimes/herdr.md` に書き換え） |

## 6. 新しく足したもの

- `policies/common.md` 第1章：起動時の指示の組み立て順と優先順位（決定事項4）。
- `playbooks/roleplay-review.md` 第5章：役の組み立て方（再利用のための追記）。
- `schemas/role.schema.json`・`schemas/team.schema.json`・`schemas/document.schema.json`。
- 各 Role の front matter（本文から要約して作った）。front matter と本文は同じファイルの中で一緒に直す。食い違いを見つけたら両方を直す。

## 7. 差し戻しによる修正（T03-修正、同日）

| 指摘 | 対応 |
|---|---|
| 事務員の型に、AとBの感情・口調が同居していた | `roles/client_clerk.md` の §3〜5 を、A・Bに共通する部分だけにした。人ごとの部分は team の params（`stance`・`priorities`・`sensitivities`・`speech_style`）に移した。旧13・14の §3〜5 の原文は `notes/clerk_a.md`・`notes/clerk_b.md` に残した |
| 案件の事実が Role に残っていた | Role の params から既定値をすべて削除し、値は team に移した（業種、話し方、自社の規模と事業、導入したツールなど）。`client_family_clerk` の適用対象と `client_clerk` §2 を一般形にし、params `company`・`introduced_tool` を足した。業種に依存する「工事日」は「日程」に改めた |
| 版の更新（T03-仕上げ） | 修正した Role（client_president、vendor_account_manager、vendor_ceo、client_clerk、client_family_clerk）を 0.2.1、`context.md` を 0.1.1、role・team のスキーマを 0.1.1 とし、team（0.2.1）の固定を合わせた |
| 共通方針で「返答不要には返さないこともある」が抜けていた | `policies/common.md` 第2章に戻した（0.1.1） |
| vendor_ceo の「案件固有の前提で上書きする」が params の宣言制と矛盾していた | 「具体は params と案件の前提で渡される。Role の記述そのものは案件で上書きしない」に改めた。ほかの Role に同じ表現はなかった |
| 再利用の手順がなく、notes が既定では渡らなかった | README に「新しい案件で Role を再利用する手順」と「案件の知見（notes）の扱い」を足した。`notes.md` をメンバーごとの `notes/<member_id>.md` に分け、team の各メンバーに `scenario_files` を足した（`schemas/team.schema.json` も更新） |
