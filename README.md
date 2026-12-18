# multi-agent-orchestrator

AIエージェント同士の討論、意思決定支援、業務遂行を統合するマルチエージェント・オーケストレーション基盤の構想・設計リポジトリ。

## 構想

単に複数のAIを接続するのではなく、AgentとRoleを分離し、役割・専門性・責任・権限・判断基準を明確にする。目的に応じて仮想組織を編成し、市場調査から製品企画、設計、開発、検証、改善までを支援する。

中核Roleの候補：

- オーケストレーター
- マーケティング責任者
- プロダクトマネージャー（PdM）
- 技術責任者（CTO）
- 品質・リスク管理責任者
- 反対意見・第三者検証担当

## エージェント起動時のRole定義・システム運用ルール

| Role | 定義ファイル | 用途 |
|---|---|---|
| オーケストレーター | [00_orchestrator.md](roles/00_orchestrator.md) | 統括Agentへ最初に読み込ませる指示書 |
| herdrシステム運用 | [01_herdr_system.md](roles/01_herdr_system.md) | ペイン間通信、Role割当、並列指示、返信管理、herdr CLIの実運用手順、ロールプレイ型討論の進め方 |
| 顧客企業の社長 | [10_client_president.md](roles/10_client_president.md) | ロールプレイ：発注者・最終決定者の立場で提案や資料を点検 |
| ITベンダーの実務担当 | [11_vendor_account_manager.md](roles/11_vendor_account_manager.md) | ロールプレイ：顧客窓口・講師として実施案に落とし込む |
| ITベンダー社長 | [12_vendor_ceo.md](roles/12_vendor_ceo.md) | ロールプレイ：自社の範囲・価格・品質・リスクを判断 |
| 顧客企業の事務員（パート）A | [13_client_clerk_a.md](roles/13_client_clerk_a.md) | ロールプレイ：導入で仕事が変わる側の受け止め方 |
| 顧客企業の事務員（パート）B | [14_client_clerk_b.md](roles/14_client_clerk_b.md) | ロールプレイ：同じ立場の別人として受講者の反応を返す |
| 顧客企業の社長の配偶者（事務職） | [15_client_family_clerk.md](roles/15_client_family_clerk.md) | ロールプレイ：経営者の家族と事務担当の二重の立場からの声 |

起動時は `00_orchestrator.md` → `01_herdr_system.md` の順に読み込む。`10_` 以降はロールプレイ用の役のRole定義で、担当ペインに読み込ませて使う（案件固有の前提は起動時に別途渡す）。各担当Agentも自身のRole定義とherdrシステム運用ルールに従う。

Role定義は実行環境のシステム指示・ツール権限制御と組み合わせて使用する。現時点のRole定義は初期案であり、実際の運用結果に応じて改訂する。

## 検討記録

| 日付 | 記録 |
|---|---|
| 2026-12-18 | [Role設計と組織編成](docs/discussions/2026-12-18-role-and-organization.md) |

## 記録の方針

- 検討経緯、設計案、判断の根拠、反対意見、未確定事項を区別する。
- 会話に基づく提案は確定仕様と混同しない。
- 検討記録は `docs/discussions/` に日付付きで残す。
- 仕様や実装方針が確定したら、設計文書やIssueに整理する。

現時点は構想・検討段階であり、実装仕様は未確定。
