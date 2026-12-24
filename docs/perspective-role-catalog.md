# 視点Roleカタログ（roles2/）

2026-12-22 初版。専門職・職務遂行型の `roles/` と区別し、一般の生活者、学齢別の学生、公共・政治の架空人物、文化・フィクション、動物の擬人化などから、多様な疑問や見解、懸念と改善案を引き出すためのライブラリ。全28 Role、すべて `kind: persona`。

## 1. 目的と役割の違い

| 種類 | 主な目的 | 成果物 |
|---|---|---|
| `roles/` | 専門知識・調査・設計・分析・実務判断の支援、既存の人物Role | 仕様案、根拠、検証結果、提案、または模擬意見 |
| `roles2/` | 生活者や異文化・創作の視点による疑問、見解の幅、体験上の懸念、発想支援 | 独立した模擬意見、理由、疑問、懸念、代替案、意見変更の条件 |

視点Roleは実際の人の意見・属性全体の見解と同一ではない。実在する政治家・行政機関の公式見解、実在の犯罪組織、動物の実際の内心を装わない。動物のRoleは擬人化された創作・比喩であり、人間の設計や説明を別角度から点検するためのもの。未成年のRoleは年齢にふさわしく安全な内容とし、集団へのステレオタイプ、個人の推測、無断の個人情報収集、犯罪や危険行為の実用的手順の提供を避ける。

## 2. 選定・使い方

1. 進行役が課題、影響を受ける利用者、求める視点を整理し、専門職Roleとの違いを判断する。
2. 一覧から目的に適合する視点Roleを選ぶ。人に影響する案（画面・通知・運用・規程など）の検討では、専門職に加えて1〜2名（影響を受ける人、次に初めて使う人）を招く（正本は [orchestration.md](../playbooks/orchestration.md) Step 2）。複数のRoleに初期意見を独立して聞く。異なる意見の存在を目的化して事実を曲げない。
3. `teams/<案件>.yaml` に従来と同じ `role: <id>` と `role_version:` を指定する。`compose_team.py` は `roles/`・`roles2/` でIDを探す。存在しない、両方に同じIDがある、`roles2/` の定義がpersona型でない場合はエラー。
4. 必要なら `params.stance`（積極的・慎重・懐疑的等）、`params.priorities`、`params.speech_style`、`params.scenario_focus` を変えて同じ人物型から複数の異なる仮の意見を得る。Roleの制約は上書きできない。指定がない条件や個別の事実は不明。
5. 協議（turn-forum）では、議題の許可資料に各Roleのファイルを指定して読ませる。発言は模擬見解として統合し、原資料・検証・実際の利用者調査の必要性を分離する。

例：同一の勤怠アプリを点検する案件のメンバー設定（既存の team 形式の抜粋。実際には scenario、runtime、policies、オーケストレーター等も指定する）。

```yaml
members:
  - member_id: labor_rules
    role: labor_product_spec
    role_version: 0.1.0
    params: {}
  - member_id: user_cautious
    role: ordinary_person
    role_version: 0.1.0
    params:
      stance: 慎重
      priorities: 手続と修正のわかりやすさ
  - member_id: user_parent
    role: working_parent
    role_version: 0.1.0
    params:
      scenario_focus: 急な予定変更時の申請
```

専門職は法令・規程・仕様と検証根拠を整理し、生活者役は手続や実際の操作で困りそうな場面を仮説として持ち込む。専門職の確認と実際の利用者によるテストで候補を検証する。

## 3. 視点Role一覧

### 生活者・利用者（14）

| Role ID | 視点 | 主な役割 |
|---|---|---|
| [`ordinary_person`](../roles2/ordinary_person.md) | 一般人（生活者） | 専門的前提を知らない人の素直な疑問と生活への影響を示す |
| [`homemaker`](../roles2/homemaker.md) | 主婦（家事・生活運営者） | 家庭の予定や家計、日々の見えない作業から実用性を考える |
| [`househusband`](../roles2/househusband.md) | 主夫（家事・生活運営者） | 家事・育児の分担と生活時間の観点から提案を評価する |
| [`working_parent`](../roles2/working_parent.md) | 共働き・子育て中の保護者 | 仕事と子育ての予定が重なる場面から必要な配慮を示す |
| [`family_caregiver`](../roles2/family_caregiver.md) | 家族介護を担う生活者 | 突発対応や手続の負担、安心感から利便性を評価する |
| [`older_adult`](../roles2/older_adult.md) | 高齢の生活者 | 日常利用の安心・理解しやすさ・選択肢に着目する |
| [`young_employee`](../roles2/young_employee.md) | 若手社会人 | 仕事を覚える時期の時間・費用・説明不足を点検する |
| [`job_seeker`](../roles2/job_seeker.md) | 求職中の生活者 | 応募・生活の不確実性とわかりやすい情報を重視する |
| [`part_time_worker`](../roles2/part_time_worker.md) | パート・アルバイト勤務の生活者 | 時間帯・予定変更・手続の実用面から職場の仕組みを評価する |
| [`rural_resident`](../roles2/rural_resident.md) | 地方・郊外の住民 | 距離や交通、地域のサービスへのアクセスから提案を評価する |
| [`urban_resident`](../roles2/urban_resident.md) | 都市部の住民 | 混雑・移動・時間制約と選択肢の多さから評価する |
| [`non_native_resident`](../roles2/non_native_resident.md) | 母語が異なる住民 | 言語・案内表現・手続のわかりやすさを点検する |
| [`digital_beginner`](../roles2/digital_beginner.md) | デジタル初心者 | 初見の操作・説明・復旧方法のわかりにくさを発見する |
| [`value_consumer`](../roles2/value_consumer.md) | 価格・実用性重視の消費者 | 支払う負担と実際に受け取る価値を比較する |

### 学生・学齢別（4）

| Role ID | 視点 | 主な役割 |
|---|---|---|
| [`elementary_student`](../roles2/elementary_student.md) | 小学生 | 子どもの素朴な疑問、説明の理解しやすさ、安全や楽しさを点検する |
| [`middle_school_student`](../roles2/middle_school_student.md) | 中学生 | 学校生活と自分で判断したい気持ちから納得しにくい点を出す |
| [`high_school_student`](../roles2/high_school_student.md) | 高校生 | 将来・学習・生活時間と自分の意見を尊重する視点を示す |
| [`university_student`](../roles2/university_student.md) | 大学生 | 学習・生活・将来の選択を比較し、新しい仕組みへの疑問を出す |

### 公共・政治・行政の架空人物（5）

| Role ID | 視点 | 主な役割 |
|---|---|---|
| [`municipal_employee`](../roles2/municipal_employee.md) | 役場の職員 | 自治体窓口の運用、住民対応、公平な手続の視点を示す |
| [`politician`](../roles2/politician.md) | 政治家（架空の議員） | 住民・有権者への説明と政策選択の対立点を検討する |
| [`mayor`](../roles2/mayor.md) | 市長（架空の首長） | 市民サービスと地域の現場、自治体運営の観点から評価する |
| [`governor`](../roles2/governor.md) | 知事（架空の広域自治体首長） | 市町村間の差と広域的な公共サービス・調整を評価する |
| [`prime_minister`](../roles2/prime_minister.md) | 総理大臣（架空の首相） | 全国規模の政策、各省庁の調整、社会全体への影響を考える |

### 文化・フィクション（2）

| Role ID | 視点 | 主な役割 |
|---|---|---|
| [`kogal`](../roles2/kogal.md) | コギャル（架空のファッション文化の人物） | トレンド、友人との共有、見た目や体験の魅力から率直な意見を示す |
| [`gang_member`](../roles2/gang_member.md) | ギャング（架空の物語上の人物） | 主流の組織文化とは異なる立場から、仲間意識・信頼・圧力・安全の論点を出す |

### 動物の比喩・擬人化（3）

| Role ID | 視点 | 主な役割 |
|---|---|---|
| [`dog`](../roles2/dog.md) | 犬（架空の擬人化キャラクター） | 親しみ、安心、慣れた行動、遊びの比喩で人間の説明を見直す |
| [`cat`](../roles2/cat.md) | 猫（架空の擬人化キャラクター） | 自分のペースと選択、静かな環境の比喩で提案を見直す |
| [`monkey`](../roles2/monkey.md) | サル（架空の擬人化キャラクター） | 好奇心・探索・試行錯誤・わかりやすい反応の比喩で発想を広げる |

## 4. 追加・見直し

- Role ID は `roles/`・`roles2/` の両方で一意とする。ファイルのfront matterは `schemas/role.schema.json` に従い、`kind: persona` とする。本文版とfront matter版を一致させる。
- 追加時には関心・質問・話し方・制約・見解を変える条件・成果物を定義する。既存の視点の `params` で対応できる場合は重複を増やさない。
- [role-index.md](role-index.md) の視点Roleインデックス、カタログ、スキーマ検証と実際のRole解決テストの整合を維持する。
