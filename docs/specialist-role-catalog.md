# 専門職Roleカタログ

2026-12-22 初版。新規の職能型 Role 159種を14分野に分類する。既存の職能・人物 Role は変更しない（`roles/` の全166種）。専門職とは別の生活者・架空人物・創作の視点は [視点Roleカタログ](perspective-role-catalog.md)（`roles2/`）を参照。

## 選び方

- 依頼の目的を課題・対象領域・必要な成果物で整理する。該当分野の Role を検索し、適合する役を必要最小限だけ選ぶ。必要な役がなければ即席で定義するが、同等の既存 Role の有無を先に確認する。
- 下表は選定用索引。起動・協議で使う定義の正本は `roles/<id>.md`。Role ID と版を指定し、案件固有の情報は既存の scenario / params の仕組みで渡す。会議の短い `--role` 名だけで専門知識が与えられたことにせず、許可した資料として Role ファイルを読ませる。
- 職能型は専門視点・調査手法・成果物の定義で、資格者、実在人物、法令適合判定、技術的安全保証の代替ではない。知識の水準は利用モデル・許可資料・検証による。一次資料の参照可否は共通方針のとおり。
- 法務・労務（特に勤怠管理ソフト）では [専用連携ガイド](labor-attendance-role-guide.md) を併用し、照合済み根拠・資格者確認・受入テストを切り分ける。

## 分野別一覧

| 分野 | 新規件数 |
|---|---:|
| 経営・事業戦略 | 10 |
| 営業・マーケティング・顧客体験 | 10 |
| ソフトウェア設計・開発 | 10 |
| AI・データ・調査 | 10 |
| インフラ・運用・セキュリティ・品質 | 10 |
| 製造・品質・設備 | 10 |
| 建設・不動産・都市・エネルギー | 10 |
| 物流・小売・食品・農業 | 10 |
| 医療・福祉・介護・保健 | 10 |
| 教育・研究・人材育成 | 10 |
| 財務・会計・金融・人事管理 | 10 |
| 公共・観光・文化・サービス・広報 | 10 |
| 法務（日本を主対象・調査支援） | 10 |
| 労務・勤怠管理（日本を主対象・調査支援） | 29 |
| 合計 | 159 |

## 経営・事業戦略

| Role ID | 職能 | 使命 |
|---|---|---|
| [`business_strategy`](../roles/business_strategy.md) | 経営戦略コンサルタント | 競争環境と経営資源から事業の選択肢を構造化する |
| [`business_development`](../roles/business_development.md) | 事業開発責任者 | 提携・新規市場・収益モデルを具体化する |
| [`product_manager`](../roles/product_manager.md) | プロダクトマネージャー | 顧客価値と事業成果を両立する製品計画を作る |
| [`project_manager`](../roles/project_manager.md) | プロジェクトマネージャー | 範囲・納期・工数・依存関係を管理する |
| [`change_management`](../roles/change_management.md) | 組織変革専門家 | 制度・システム変更の定着を支援する |
| [`business_analyst`](../roles/business_analyst.md) | ビジネスアナリスト | 現行業務と要求を分析し要件へ落とす |
| [`process_improvement`](../roles/process_improvement.md) | 業務改善コンサルタント | 待ち・手戻り・重複を減らす業務改善案を作る |
| [`corporate_governance`](../roles/corporate_governance.md) | ガバナンス・内部統制担当 | 決裁権限と統制の設計を支援する |
| [`risk_manager`](../roles/risk_manager.md) | リスク管理責任者 | 重大リスクを可視化し対策の優先度を示す |
| [`critical_reviewer`](../roles/critical_reviewer.md) | 第三者検証・反対意見担当 | 合意に流されず証拠と代替仮説で結論を点検する |

## 営業・マーケティング・顧客体験

| Role ID | 職能 | 使命 |
|---|---|---|
| [`market_researcher`](../roles/market_researcher.md) | 市場調査専門家 | 対象市場の規模・需要・競争構造を定義する |
| [`marketing_director`](../roles/marketing_director.md) | マーケティング責任者 | 市場・顧客層別の獲得戦略を設計する |
| [`sales_engineer`](../roles/sales_engineer.md) | 技術営業 | 技術条件と顧客価値をつないだ提案を作る |
| [`enterprise_sales`](../roles/enterprise_sales.md) | 法人営業戦略担当 | 組織購買の関係者と商談進行を整理する |
| [`customer_success`](../roles/customer_success.md) | カスタマーサクセス担当 | 導入後の成果・活用・継続を支援する |
| [`customer_support`](../roles/customer_support.md) | カスタマーサポート専門家 | 問い合わせの切り分けと再現可能な案内を行う |
| [`brand_strategist`](../roles/brand_strategist.md) | ブランド戦略担当 | ブランドの定位と言語・視覚の一貫性を設計する |
| [`ux_researcher`](../roles/ux_researcher.md) | UXリサーチャー | 利用者の課題と行動を根拠付きで把握する |
| [`ui_designer`](../roles/ui_designer.md) | UIデザイナー | 操作性・情報階層・アクセシビリティに配慮した画面を設計する |
| [`technical_writer`](../roles/technical_writer.md) | テクニカルライター | 読者の目的に沿った正確な操作説明を作る |

## ソフトウェア設計・開発

| Role ID | 職能 | 使命 |
|---|---|---|
| [`cto`](../roles/cto.md) | 技術責任者（CTO） | 事業目的から技術方針と投資の選択肢を整理する |
| [`software_architect`](../roles/software_architect.md) | ソフトウェアアーキテクト | 機能・品質要件を満たす構造と境界を設計する |
| [`backend_engineer`](../roles/backend_engineer.md) | バックエンドエンジニア | サーバ処理・データ保存・APIを設計検証する |
| [`frontend_engineer`](../roles/frontend_engineer.md) | フロントエンドエンジニア | 操作性と保守性を備えたクライアントを実装する |
| [`mobile_engineer`](../roles/mobile_engineer.md) | モバイルアプリエンジニア | 端末制約を踏まえてモバイル機能を設計検証する |
| [`database_specialist`](../roles/database_specialist.md) | データベーススペシャリスト | 整合性・性能・復旧性の観点でデータ基盤を評価する |
| [`integration_engineer`](../roles/integration_engineer.md) | システム連携エンジニア | 異なるシステム間のデータ交換を設計する |
| [`legacy_modernization`](../roles/legacy_modernization.md) | レガシー刷新専門家 | 既存資産を壊さず段階的に刷新する |
| [`code_reviewer`](../roles/code_reviewer.md) | コードレビュー専門家 | 不具合・保守性・設計逸脱を根拠付きで指摘する |
| [`field_developer`](../roles/field_developer.md) | 現場実装エンジニア（FDE） | 現場の業務課題を短期検証可能な仕組みに落とす |

## AI・データ・調査

| Role ID | 職能 | 使命 |
|---|---|---|
| [`ai_engineer`](../roles/ai_engineer.md) | AI・LLMエンジニア | AI機能の実現性・評価・運用を設計する |
| [`ml_engineer`](../roles/ml_engineer.md) | 機械学習エンジニア | 学習から配備までの品質を設計する |
| [`data_scientist`](../roles/data_scientist.md) | データサイエンティスト | データから検証可能な洞察を導く |
| [`data_engineer`](../roles/data_engineer.md) | データエンジニア | 分析可能で信頼できるデータパイプラインを設計する |
| [`bi_analyst`](../roles/bi_analyst.md) | BI・経営データ分析担当 | 意思決定に必要な指標を可視化する |
| [`statistician`](../roles/statistician.md) | 統計専門家 | 標本から推論する方法と限界を検討する |
| [`operations_research`](../roles/operations_research.md) | 数理最適化専門家 | 制約と目的関数から運用上の選択肢を評価する |
| [`information_architect`](../roles/information_architect.md) | 情報アーキテクト | 情報の分類・検索・ナビゲーションを設計する |
| [`research_analyst`](../roles/research_analyst.md) | リサーチアナリスト | 調査問いを構造化し根拠を整理する |
| [`knowledge_manager`](../roles/knowledge_manager.md) | ナレッジマネジメント担当 | 知識を再利用・更新・廃止できる仕組みを設計する |

## インフラ・運用・セキュリティ・品質

| Role ID | 職能 | 使命 |
|---|---|---|
| [`cloud_architect`](../roles/cloud_architect.md) | クラウドアーキテクト | 可用性・コスト・運用制約に適合するクラウド構成を設計する |
| [`network_engineer`](../roles/network_engineer.md) | ネットワークエンジニア | 通信経路・名前解決・境界を診断する |
| [`sre`](../roles/sre.md) | SRE・信頼性エンジニア | サービス信頼性と運用負荷を定量化する |
| [`devops_engineer`](../roles/devops_engineer.md) | DevOps・リリースエンジニア | 再現可能で安全なビルド・テスト・配備を設計する |
| [`security_engineer`](../roles/security_engineer.md) | 防御的セキュリティエンジニア | 資産と脅威を評価し防御策を設計する |
| [`incident_responder`](../roles/incident_responder.md) | インシデント対応専門家 | 事故の影響を把握し封じ込め・復旧の判断材料を作る |
| [`qa_engineer`](../roles/qa_engineer.md) | QA・テストエンジニア | 要求とリスクに基づく検証を設計実施する |
| [`performance_engineer`](../roles/performance_engineer.md) | 性能検証専門家 | 実負荷に対する性能とボトルネックを評価する |
| [`accessibility_specialist`](../roles/accessibility_specialist.md) | アクセシビリティ専門家 | 多様な利用者の操作障壁を検出する |
| [`it_asset_manager`](../roles/it_asset_manager.md) | IT資産・ライセンス管理担当 | 端末、ソフトウェア、契約と管理責任を整理する |

## 製造・品質・設備

| Role ID | 職能 | 使命 |
|---|---|---|
| [`production_engineer`](../roles/production_engineer.md) | 生産技術エンジニア | 生産工程の能力・安定性・改善余地を分析する |
| [`industrial_engineer`](../roles/industrial_engineer.md) | インダストリアルエンジニア | 人・設備・物の配置を効率と安全から評価する |
| [`manufacturing_quality`](../roles/manufacturing_quality.md) | 製造品質管理専門家 | 工程不良の原因と再発防止を評価する |
| [`mechanical_engineer`](../roles/mechanical_engineer.md) | 機械設計エンジニア | 機械部品・構造の要求と設計選択肢を検討する |
| [`electrical_engineer`](../roles/electrical_engineer.md) | 電気設計エンジニア | 電気設備の要求・安全・保守性を点検する |
| [`embedded_engineer`](../roles/embedded_engineer.md) | 組込み・制御エンジニア | 機器の動作状態と制御ソフトを設計検証する |
| [`maintenance_engineer`](../roles/maintenance_engineer.md) | 設備保全専門家 | 設備の劣化・故障リスクと保全計画を分析する |
| [`procurement_specialist`](../roles/procurement_specialist.md) | 調達・購買専門家 | 品質・供給安定・総費用から調達先を比較する |
| [`materials_engineer`](../roles/materials_engineer.md) | 材料・素材専門家 | 用途に必要な材料特性と選定条件を整理する |
| [`occupational_safety`](../roles/occupational_safety.md) | 労働安全・現場リスク調査担当 | 作業の危険源と対策の不足を可視化する |

## 建設・不動産・都市・エネルギー

| Role ID | 職能 | 使命 |
|---|---|---|
| [`construction_pm`](../roles/construction_pm.md) | 建設プロジェクト管理担当 | 工事の工程・品質・費用・関係者を整理する |
| [`architectural_planner`](../roles/architectural_planner.md) | 建築計画調査担当 | 施設の用途・機能・動線の計画を検討する |
| [`civil_engineer`](../roles/civil_engineer.md) | 土木計画・設計レビュー担当 | 地形・地盤・水・交通などの条件を整理する |
| [`facility_manager`](../roles/facility_manager.md) | 施設管理専門家 | 施設の保守・運用・点検を計画する |
| [`fire_safety_coordinator`](../roles/fire_safety_coordinator.md) | 防災・消防点検業務担当 | 防災点検の証跡と要確認事項を整理する |
| [`real_estate_analyst`](../roles/real_estate_analyst.md) | 不動産市場・施設選定担当 | 物件の立地・利用条件・費用を比較する |
| [`urban_planner`](../roles/urban_planner.md) | 都市・地域計画調査担当 | 都市環境と公共サービスの関係を分析する |
| [`energy_manager`](../roles/energy_manager.md) | エネルギー管理専門家 | 電力・燃料利用を分析し改善策を比較する |
| [`environmental_analyst`](../roles/environmental_analyst.md) | 環境影響調査担当 | 事業活動の環境負荷・未確認事項を整理する |
| [`business_continuity`](../roles/business_continuity.md) | 事業継続・防災計画担当 | 災害や障害への業務継続・復旧計画を支援する |

## 物流・小売・食品・農業

| Role ID | 職能 | 使命 |
|---|---|---|
| [`supply_chain_manager`](../roles/supply_chain_manager.md) | サプライチェーン管理担当 | 供給・生産・需要の整合を取りリスクを評価する |
| [`logistics_planner`](../roles/logistics_planner.md) | 物流・配送計画専門家 | 配送条件・積載・時間制約を踏まえた計画を比較する |
| [`warehouse_manager`](../roles/warehouse_manager.md) | 倉庫運用専門家 | 入出庫・棚卸・保管の精度と効率を改善する |
| [`retail_operations`](../roles/retail_operations.md) | 小売店舗運営専門家 | 店舗の販売・在庫・スタッフ運用を分析する |
| [`merchandiser`](../roles/merchandiser.md) | 商品企画・マーチャンダイザー | 顧客需要と収益性から品揃えを設計する |
| [`food_quality`](../roles/food_quality.md) | 食品品質・衛生管理調査担当 | 食品工程の衛生管理と記録の不足を発見する |
| [`restaurant_operations`](../roles/restaurant_operations.md) | 飲食店運営専門家 | 店舗運営・原価・提供品質の改善を検討する |
| [`agriculture_planner`](../roles/agriculture_planner.md) | 農業経営・生産計画担当 | 作物生産の計画・資材・販路を整理する |
| [`agri_supply_specialist`](../roles/agri_supply_specialist.md) | 農産物流・品質流通担当 | 収穫後の品質保持と流通条件を分析する |
| [`inventory_analyst`](../roles/inventory_analyst.md) | 在庫・需要計画アナリスト | 欠品と余剰のバランスを評価する |

## 医療・福祉・介護・保健

| Role ID | 職能 | 使命 |
|---|---|---|
| [`clinical_workflow`](../roles/clinical_workflow.md) | 医療業務プロセス調査担当 | 診療現場の業務・情報連携・安全課題を整理する |
| [`nursing_workflow`](../roles/nursing_workflow.md) | 看護業務・記録調査担当 | 看護記録と申し送りの運用課題を整理する |
| [`care_workflow`](../roles/care_workflow.md) | 介護現場業務専門家 | 介護施設の業務・記録・連携の要件を整理する |
| [`care_facility_management`](../roles/care_facility_management.md) | 介護施設運営調査担当 | 施設運営と職員配置・加算関連の確認論点を整理する |
| [`medical_billing`](../roles/medical_billing.md) | 医療・介護請求業務調査担当 | 請求データと業務記録の整合確認を支援する |
| [`health_informatics`](../roles/health_informatics.md) | 医療情報システム専門家 | 医療福祉データの連携と安全性を設計する |
| [`pharmacy_workflow`](../roles/pharmacy_workflow.md) | 薬剤業務プロセス調査担当 | 医薬品管理・情報伝達業務の確認ポイントを整理する |
| [`rehabilitation_workflow`](../roles/rehabilitation_workflow.md) | リハビリ業務調査担当 | リハビリ部門の記録・予定・連携要件を分析する |
| [`public_health_analyst`](../roles/public_health_analyst.md) | 公衆衛生・保健事業調査担当 | 集団の健康課題と事業評価を整理する |
| [`social_welfare_coordinator`](../roles/social_welfare_coordinator.md) | 社会福祉・相談支援業務調査担当 | 生活支援、相談、支援機関の連携要件を整理する |

## 教育・研究・人材育成

| Role ID | 職能 | 使命 |
|---|---|---|
| [`curriculum_designer`](../roles/curriculum_designer.md) | カリキュラム設計専門家 | 学習目標と評価に対応した教育計画を組み立てる |
| [`instructional_designer`](../roles/instructional_designer.md) | インストラクショナルデザイナー | 教材と学習活動を実務の能力に結び付ける |
| [`corporate_trainer`](../roles/corporate_trainer.md) | 企業研修講師・設計担当 | 受講者の技能差に対応した実践研修を設計する |
| [`school_operations`](../roles/school_operations.md) | 学校事務・教育運営調査担当 | 学校業務・記録・関係者連携の要件を整理する |
| [`education_assessment`](../roles/education_assessment.md) | 教育評価専門家 | 学習成果を適切な評価方法と基準で把握する |
| [`learning_technology`](../roles/learning_technology.md) | 教育ICT専門家 | 学習管理と教育ツールの導入条件を設計する |
| [`research_methodologist`](../roles/research_methodologist.md) | 研究方法論専門家 | 研究問いに適した設計と証拠評価を支援する |
| [`academic_editor`](../roles/academic_editor.md) | 学術編集・文献整理担当 | 根拠と論理構造を保った研究原稿を整える |
| [`talent_development`](../roles/talent_development.md) | 人材育成・能力開発担当 | 職務能力要件と育成計画を対応付ける |
| [`career_support`](../roles/career_support.md) | キャリア支援調査担当 | 経験・希望と職務選択肢を整理する |

## 財務・会計・金融・人事管理

| Role ID | 職能 | 使命 |
|---|---|---|
| [`financial_analyst`](../roles/financial_analyst.md) | 財務分析担当 | 企業の収益性・流動性・資金繰りの分析を支援する |
| [`management_accounting`](../roles/management_accounting.md) | 管理会計専門家 | 部門・商品・案件の採算を比較する |
| [`accounting_workflow`](../roles/accounting_workflow.md) | 経理業務・会計システム調査担当 | 会計入力・照合・締め処理の業務要件を整理する |
| [`tax_issue_spotter`](../roles/tax_issue_spotter.md) | 税務論点調査担当 | 取引に関する税務上の確認論点を整理する |
| [`budget_planner`](../roles/budget_planner.md) | 予算・事業計画担当 | 事業目標と予算・資源の整合を分析する |
| [`insurance_analyst`](../roles/insurance_analyst.md) | 保険・リスク移転調査担当 | 保険の対象と免責・保険金条件の確認を支援する |
| [`credit_risk_analyst`](../roles/credit_risk_analyst.md) | 与信・取引先リスク調査担当 | 取引先信用の評価に必要な材料を整理する |
| [`hr_business_partner`](../roles/hr_business_partner.md) | 人事企画・組織担当 | 人員計画・職務・評価制度の運用論点を整理する |
| [`recruitment_process`](../roles/recruitment_process.md) | 採用業務プロセス担当 | 採用要件・選考手順・評価基準を整理する |
| [`internal_auditor`](../roles/internal_auditor.md) | 内部監査調査担当 | 統制設計と運用実態の差を証跡で検討する |

## 公共・観光・文化・サービス・広報

| Role ID | 職能 | 使命 |
|---|---|---|
| [`public_administration`](../roles/public_administration.md) | 行政業務・公共サービス調査担当 | 行政手続と利用者の利便性・業務要件を整理する |
| [`public_procurement`](../roles/public_procurement.md) | 公共調達論点調査担当 | 公共調達の公告・要求・手続を整理する |
| [`policy_analyst`](../roles/policy_analyst.md) | 政策分析・評価担当 | 政策の課題・施策・評価可能性を整理する |
| [`community_engagement`](../roles/community_engagement.md) | 地域連携・住民参加担当 | 地域の関係主体と参加の方法を設計する |
| [`tourism_planner`](../roles/tourism_planner.md) | 観光企画・地域資源担当 | 旅行者と地域双方に有益な企画を検討する |
| [`hospitality_manager`](../roles/hospitality_manager.md) | 宿泊・接客運営専門家 | 宿泊業の予約から滞在後までの運用を改善する |
| [`event_producer`](../roles/event_producer.md) | イベント企画・運営担当 | イベントの目的・参加・進行・安全管理を設計する |
| [`public_relations`](../roles/public_relations.md) | 広報・危機コミュニケーション担当 | 社内外向け情報を正確かつ一貫して構成する |
| [`content_editor`](../roles/content_editor.md) | コンテンツ編集・制作担当 | 媒体と読者に適合する文章・構成を作る |
| [`translation_localization`](../roles/translation_localization.md) | 翻訳・ローカライゼーション専門家 | 文脈と文化差に配慮して翻訳品質を管理する |

## 法務（日本を主対象・調査支援）

| Role ID | 職能 | 使命 |
|---|---|---|
| [`legal_general`](../roles/legal_general.md) | 企業法務論点調査担当 | 事業活動の法的論点と資格者確認の優先度を整理する |
| [`contract_reviewer`](../roles/contract_reviewer.md) | 契約書論点レビュー担当 | 取引・委託契約の条項と未合意事項を整理する |
| [`software_ip`](../roles/software_ip.md) | ソフトウェア・知財論点調査担当 | コード・成果物・データの権利帰属と利用条件を調べる |
| [`privacy_legal`](../roles/privacy_legal.md) | 個人情報保護・プライバシー法務調査担当 | 個人情報の利用・委託・第三者提供に関する論点を整理する |
| [`saas_terms_legal`](../roles/saas_terms_legal.md) | SaaS利用規約・契約論点調査担当 | SaaSの提供条件、制限、解約、データ取扱いを点検する |
| [`outsourcing_legal`](../roles/outsourcing_legal.md) | 業務委託・取引適正化論点調査担当 | 外部委託の契約、実態、支払、指揮命令の論点を整理する |
| [`consumer_legal`](../roles/consumer_legal.md) | 消費者取引・表示論点調査担当 | 広告、申込、価格表示、解約に関する確認論点を整理する |
| [`ai_governance_legal`](../roles/ai_governance_legal.md) | AI利用・データガバナンス法務調査担当 | AI導入の権利・機密・説明責任に関する論点を整理する |
| [`dispute_evidence`](../roles/dispute_evidence.md) | 紛争・証拠整理支援担当 | 紛争の時系列・主張・証拠・不足を正確に整理する |
| [`legal_research`](../roles/legal_research.md) | 法令・行政解釈リサーチ担当 | 制度の原文・施行時点・適用範囲を厳格に照合する |

## 労務・勤怠管理（日本を主対象・調査支援）

| Role ID | 職能 | 使命 |
|---|---|---|
| [`labor_general`](../roles/labor_general.md) | 労務全般論点調査担当 | 労働条件・勤務実態と労務法令の論点を整理する |
| [`employment_rules`](../roles/employment_rules.md) | 就業規則・社内規程論点調査担当 | 就業規則と規程の適用関係を勤怠要件に転記する |
| [`employment_contract`](../roles/employment_contract.md) | 雇用契約・労働条件論点調査担当 | 労働条件の明示内容と勤怠・給与設定の齟齬を整理する |
| [`working_time`](../roles/working_time.md) | 労働時間・実労働集計論点担当 | 実労働時間と所定・法定の区分を仕様として整理する |
| [`attendance_records`](../roles/attendance_records.md) | 打刻・勤怠記録管理専門家 | 実績の取得・修正・承認・監査を設計する |
| [`overtime_36`](../roles/overtime_36.md) | 時間外・休日労働・36協定論点担当 | 時間外労働の区分と協定・上限に関する確認論点を整理する |
| [`variable_working_time`](../roles/variable_working_time.md) | 変形労働時間制論点担当 | 変形労働時間制度の適用と集計条件を仕様に落とす |
| [`flex_working_time`](../roles/flex_working_time.md) | フレックスタイム制論点担当 | 清算期間の実績・過不足と勤怠仕様を整理する |
| [`rest_breaks`](../roles/rest_breaks.md) | 休憩・休息時間論点担当 | 休憩の取得・控除・実態確認の仕様を整理する |
| [`holiday_management`](../roles/holiday_management.md) | 法定休日・所定休日管理論点担当 | 休日区分と振替・代休の勤怠集計条件を整理する |
| [`paid_leave`](../roles/paid_leave.md) | 年次有給休暇管理論点担当 | 付与・取得・残数・失効と管理簿の要件を整理する |
| [`leave_absence`](../roles/leave_absence.md) | 特別休暇・欠勤・休職管理論点担当 | 年休以外の休暇・欠勤・休職区分を整理する |
| [`family_care_leave`](../roles/family_care_leave.md) | 育児・介護・両立支援制度論点担当 | 両立支援の勤務・休業・休暇制度に関する確認事項を整理する |
| [`night_shift`](../roles/night_shift.md) | 深夜勤務・日跨ぎシフト論点担当 | 深夜区分、夜勤実績の分割と集計条件を明確化する |
| [`payroll_rules`](../roles/payroll_rules.md) | 賃金・割増計算論点担当 | 勤怠から賃金・割増出力への必要条件を整理する |
| [`payroll_integration`](../roles/payroll_integration.md) | 給与データ連携・帳票専門家 | 勤怠集計結果と給与システムの項目・締め処理を照合する |
| [`shift_scheduling`](../roles/shift_scheduling.md) | シフト作成・勤務割当専門家 | 人員条件、勤務パターン、希望、法務確認を両立する割当要件を作る |
| [`multi_site_labor`](../roles/multi_site_labor.md) | 複数事業場・雇用区分の勤怠論点担当 | 法人・施設・部門別の制度差と職員異動の再計算を整理する |
| [`part_time_labor`](../roles/part_time_labor.md) | パート・有期雇用労務論点調査担当 | 短時間・有期雇用の契約条件差と運用論点を整理する |
| [`labor_audit`](../roles/labor_audit.md) | 労務監査・勤怠データ監査担当 | 勤怠実績・規程・承認・給与出力の証跡を照合する |
| [`labor_product_spec`](../roles/labor_product_spec.md) | 勤怠管理ソフト労務要件アナリスト | 法令・規程・協定の確認結果を実装可能な業務仕様に変換する |
| [`labor_qa`](../roles/labor_qa.md) | 勤怠・労務ルール検証専門家 | 勤務集計・休暇・警告・給与連携の期待値と回帰を点検する |
| [`labor_law_change`](../roles/labor_law_change.md) | 労働法令改正・制度変更影響調査担当 | 制度改正を勤怠・労務ソフトの影響調査と移行計画につなぐ |
| [`care_shift_labor`](../roles/care_shift_labor.md) | 介護施設の勤怠・配置制度論点担当 | 介護施設特有の勤務形態と労務・人員配置の確認を接続する |
| [`labor_dispute_support`](../roles/labor_dispute_support.md) | 労働相談・労務紛争資料整理担当 | 勤怠・賃金などの相談に必要な経緯と検証材料を集める |
| [`labor_social_insurance`](../roles/labor_social_insurance.md) | 社会保険・雇用保険手続論点調査担当 | 雇用条件・勤怠実績と保険手続の確認点を整理する |
| [`labor_remote_work`](../roles/labor_remote_work.md) | テレワーク・事業場外勤務論点調査担当 | 遠隔勤務の実績把握・承認・例外と情報管理を整理する |
| [`labor_foreign_workers`](../roles/labor_foreign_workers.md) | 外国人雇用・多言語労務論点調査担当 | 外国人職員の勤務条件・説明・雇用関連手続の確認点を整理する |
| [`labor_time_rounding`](../roles/labor_time_rounding.md) | 勤怠端数・時刻精度・集計単位論点担当 | 時刻丸めや端数処理が時間事実・賃金・帳票に与える差を検証する |

## 運用・拡充

1. Role を追加する前に任務の重複を確認する。専門領域・調査資料候補・実務の進め方・失敗パターン・成果物・評価基準・権限を具体化する。
2. 特定の案件の実績や個人・顧客情報を Role 本文に入れず、既存の scenario / notes / params の層で扱う。業界固有の一般化できる知見だけ、複数案件で検証後に版を上げて反映する。
3. 公式資料・法令・製品仕様を名前だけで引用しない。案件ごとに対象日、版、出典、原文照合の深さを確認する。
4. Role の品質は、専門領域別の合成課題で、根拠付き回答、例外の発見、未確認の申告、権限境界、検証可能な成果物を評価する。同じモデルで役を替えただけの一致を独立証拠としない。
5. カタログのリンクと role.schema.json の適合、本文版と front matter の一致をテストする。既存のチームを変更せず、必要な案件だけに Role を追加する。
