# 勤怠・労務専門Roleの選定と連携

- 作成日: 2026-12-22
- 対象: 日本の事業場向け勤怠管理・シフト管理・労務管理・給与データ連携システムの企画、要件、実装前レビュー、テスト、改修影響調査
- 位置づけ: Role 選択と受け渡しの補助資料。法令解説書・法的助言・実装済み仕様ではない。法令の具体的適用と会社の運用判断は、資格者等の確認・人間の承認に委ねる。

## 1. 課題からRoleを選ぶ

全部の専門職を同時に起動しない。進行役は対象論点を見て、独立して検討が必要な役を最小限選ぶ。上限を人数の目標にしない。

| 課題 | 主担当 | 連携・独立検証 |
|---|---|---|
| 制度適用・改正の疑問 | [labor_general](../roles/labor_general.md)、[legal_research](../roles/legal_research.md) | [factcheck](../roles/factcheck.md)、資格者 |
| 労働条件・就業規則 | [employment_rules](../roles/employment_rules.md)、[employment_contract](../roles/employment_contract.md) | [labor_product_spec](../roles/labor_product_spec.md) |
| 事業場・雇用区分・異動 | [multi_site_labor](../roles/multi_site_labor.md) | [part_time_labor](../roles/part_time_labor.md)、[database_specialist](../roles/database_specialist.md) |
| 打刻・実労働時間・集計 | [working_time](../roles/working_time.md)、[attendance_records](../roles/attendance_records.md) | [labor_time_rounding](../roles/labor_time_rounding.md)、[labor_qa](../roles/labor_qa.md) |
| 36協定・残業警告 | [overtime_36](../roles/overtime_36.md) | [legal_research](../roles/legal_research.md)、[labor_qa](../roles/labor_qa.md) |
| 変形・フレックス | [variable_working_time](../roles/variable_working_time.md) または [flex_working_time](../roles/flex_working_time.md) | [working_time](../roles/working_time.md)、[labor_qa](../roles/labor_qa.md) |
| 休憩・深夜・休日 | [rest_breaks](../roles/rest_breaks.md)、[night_shift](../roles/night_shift.md)、[holiday_management](../roles/holiday_management.md) | [payroll_rules](../roles/payroll_rules.md) |
| 年休・欠勤・休職 | [paid_leave](../roles/paid_leave.md)、[leave_absence](../roles/leave_absence.md) | [employment_rules](../roles/employment_rules.md)、[labor_qa](../roles/labor_qa.md) |
| 育児・介護との両立 | [family_care_leave](../roles/family_care_leave.md) | [employment_rules](../roles/employment_rules.md)、[labor_social_insurance](../roles/labor_social_insurance.md) |
| シフト・介護施設 | [shift_scheduling](../roles/shift_scheduling.md)、[care_shift_labor](../roles/care_shift_labor.md) | [care_facility_management](../roles/care_facility_management.md)、[operations_research](../roles/operations_research.md) |
| 給与計算・CSV出力 | [payroll_rules](../roles/payroll_rules.md)、[payroll_integration](../roles/payroll_integration.md) | [integration_engineer](../roles/integration_engineer.md)、[labor_qa](../roles/labor_qa.md) |
| テレワーク・外国人雇用 | [labor_remote_work](../roles/labor_remote_work.md)、[labor_foreign_workers](../roles/labor_foreign_workers.md) | [privacy_legal](../roles/privacy_legal.md)、[translation_localization](../roles/translation_localization.md) |
| 法令改正 | [labor_law_change](../roles/labor_law_change.md) | [legal_research](../roles/legal_research.md)、[labor_product_spec](../roles/labor_product_spec.md)、[labor_qa](../roles/labor_qa.md) |
| 苦情・紛争・監査 | [labor_audit](../roles/labor_audit.md)、[labor_dispute_support](../roles/labor_dispute_support.md) | [dispute_evidence](../roles/dispute_evidence.md)、資格者 |
| SaaS契約・個人情報 | [saas_terms_legal](../roles/saas_terms_legal.md)、[privacy_legal](../roles/privacy_legal.md) | [security_engineer](../roles/security_engineer.md)、法務責任者 |

## 2. 根拠の層を分離する

仕様策定で次の情報を混同しない。正しい適用関係は資格者等に確認する。

| 層 | 記録すること |
|---|---|
| 法令・政省令 | 法域、根拠条項、適用時点、改正・経過措置・適用条件 |
| 行政資料・解釈 | 所管、資料名と節、対象時点、条文との関係、照合深度 |
| 労使協定・就業規則・個別契約 | 適用事業場、対象者、版、期間、起算点、例外・相互関係 |
| 勤務及び申請の事実 | 原打刻、勤務予定、実労働、休憩、休暇、修正・承認、所属履歴 |
| 製品仕様・設定 | 現行実装、計算順、集計期間・単位、パラメータ、帳票、警告、承認状態 |
| 資格者等の確認 | どの事実関係・根拠・仕様について誰が何を確認したか。未確認事項も残す |

特に、シフトから予定を得ることと、勤務実態を確認することを分ける。現在のマスタ・設定が過去の勤務に適用されるとは仮定しない。予定、原打刻、修正実績、承認済み実績、確定出力は別の状態として扱う。

## 3. 根拠資料の入口（日本）

調査開始時の索引。掲載ページの存在は確認したが、すべての条項・最新版・個別適用条件を照合した法令データベースではない。利用者の許可を得た Web 調査または許可済み原文資料で、対象日に適用される条項・施行日・経過措置・通達・Q&A・個別の規程等を案件ごとに照合する。検索語に顧客名・個人情報・相談文を入れない。

| 論点 | 公式資料の入口 |
|---|---|
| 労働基準・勤務時間・休暇 | [e-Gov 労働基準法](https://laws.e-gov.go.jp/law/322AC0000000049/)、[厚生労働省 労働時間・休日](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/koyou_roudou/roudoukijun/roudouzikan/index.html) |
| 労働契約・規程 | [e-Gov 労働契約法](https://laws.e-gov.go.jp/law/419AC0000000128) |
| 勤務実績の記録 | [厚生労働省 労働時間の適正な把握に関するガイドライン](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/koyou_roudou/roudoukijun/roudouzikan/070614-2.html) |
| 36協定と時間外 | [厚生労働省 スタートアップ労働条件・時間外労働の上限](https://www.startup-roudou.mhlw.go.jp/36_pact.html) |
| 年次有給休暇 | [厚生労働省 年次有給休暇に関するFAQ](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/koyou_roudou/roudoukijun/faq/kijyunhou_6_00001.html) |
| 育児・介護休業制度 | [厚生労働省 育児・介護休業法について](https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/0000130583.html) |
| 個人情報 | [個人情報保護委員会 個人情報保護法ガイドライン通則編](https://www.ppc.go.jp/personalinfo/legal/guidelines_tsusoku/) |

制度の参照記録には、資料名、発行元、URLまたは原資料パス、版、該当条項・節、施行日、対象日、照合深度（要旨／本文）、資格者の確認状態を必ず書く。古い FAQ や事務連絡、検索結果の抜粋を現行法の根拠として扱わない。介護サービスの人員配置、指定・加算等はサービス種別と対象地域・時点の所管資料を別途確認する。

## 4. 要件から実装・検証への流れ

1. **進行役**：目的、対象製品・事業場・論点、現行仕様、対象期間と閲覧許可を確定する。
2. **領域専門職**：適用条件・例外・必要な入力と出力を整理する。数値や法令の適用は原文・資格者確認がない限り仮のままにする。
3. **照合担当**：重要な事実を独立に原文照合し、未照合を明示する。
4. **勤怠ルール要件担当**：根拠と条件を決定表に転記し、法務・労務責任者と製品責任者の確認を受ける。必要な設定は未確定時の保留・警告・確認経路を設計する。
5. **実装担当**：確認済み要件と設定履歴、時刻・期間・区分、承認・監査履歴を扱う。実装担当の推測で制度ルールを変更しない。
6. **独立QA**：決定表から合成データによる期待値を導出し、実装結果とは別に比較する。境界・例外・複合・回帰を検証する。
7. **進行役**：確定要件、確認待ち、変更影響、未解決事項、テスト結果を統合する。リリースは人間の承認を受ける。

コミュニケーションと編成は既存の共通方針・playbook・herdrの決まりに従う。

## 5. 決定表・根拠対応のひな形

| Rule ID | 適用制度・対象・期間 | 条件・例外・基準日 | 根拠ID・確認状態 | 入力・計算順序 | 区分・値・警告 | 未確定時 | Case ID |
|---|---|---|---|---|---|---|---|
| RULE-XXX | ［要確認］ | ［要確認］ | SRC-XXX／未照合 | ［要確認］ | ［要確認］ | 保留・責任者確認 | CASE-XXX |

各条項に対し、対象日、制度の適用開始・終了、職員の雇用区分と所属履歴、事業場の協定・規程版、決定表とコードの対応を追跡できるようにする。会社独自の設定が法令・協定・個別契約の論点と食い違う場合は密かに片方を優先せず、確認待ちとする。条件不足時に適法・違法を自動断定しない。

## 6. 必須の横断テスト観点

| 観点 | 合成テストで作るケース |
|---|---|
| 時刻 | 日跨ぎ、分秒境界、原打刻の修正、重複、欠落、時刻基準 |
| 期間 | 週起算、月末、締日、期間途中の入退社、改正と設定の適用日 |
| 制度 | 通常・変形・フレックス等の区別、適用不明、別制度との併用 |
| 勤務 | 休憩・待機・中抜け・夜勤・休日変更、予定と実績の不一致 |
| 休暇 | 付与・消化・失効・取消・半日や時間単位、雇用区分変化 |
| 給与 | 出力項目の順・識別子・型・単位、重複計上、再出力と確定状態 |
| 組織 | 事業場、施設、部門、雇用区分、異動・兼務・履歴、権限 |
| 監査 | 原記録、修正理由、申請・承認状態、締め後訂正、出力再現性 |

以下は計算機能の構造を確認する例であり、労働法上の分類・割増・適法性の例ではない。

| Case ID | 合成入力 | 構造上の期待値 |
|---|---|---|
| CASE-001 | 23:00から翌日01:00までの連続区間、休憩入力なし | 原区間を消さず暦日境界で二つに分割し、合計120分を保つ。実労働・割増等の判定は資料確認まで保留 |
| CASE-002 | 承認済み記録を締め後に訂正申請 | 原記録・旧確定値・訂正申請・承認者・新出力の関係を追跡できる。無承認で給与確定値を上書きしない |
| CASE-003 | 所属履歴が集計期間中に変更される | 対象日ごとの所属・規程版を参照する仕様に従い、過去の所属を現在の所属で置換しない |
| CASE-004 | 年休残高に同一申請IDの再送 | 承認済み仕様に従い、再送によって二重消化しないことを確認する |
| CASE-005 | 必要な制度設定・協定情報が欠けている | 未設定・未確認を識別し、承認済みの保留・警告方針に従う。適法性を自動で断定しない |

期待値には根拠 ID、入力、前提、計算式・決定表、期待状態、実行結果（未実行を含む）、差異、確認者を記録する。製品側の現在の値をそのまま期待値にコピーしない。

## 7. 継続的な専門性の蓄積

- 複数案件で確認された一般化可能な失敗パターンは Role の版を更新して反映する。特定顧客の規程・個人情報・実際の金額・内部運用は Role に記録しない。
- 法改正の情報は「改正がある」という調査結果、適用条件を確認した結果、仕様変更の承認、実装、動作検証を別々に管理する。
- 調査対象とする制度・文書は担当者を決め、基準日・版・失効／改正状態を持つ。自動取得や更新監視は別途承認して設計する。
- 定期的に社労士・弁護士等の確認を受けた合成ケースを蓄積し、役ごとの回答品質（根拠、適用範囲、例外、再現性、誤断定なし）を評価する。
