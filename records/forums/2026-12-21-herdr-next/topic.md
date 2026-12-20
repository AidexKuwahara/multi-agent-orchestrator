# 議題：herdr fork を、AI エージェントの基盤として使いやすくする（次の改良の選定）

利用者の指示：「herdr を進化させて。multi-agent-orchestrator が真価を発揮できるように、より AI エージェントの基盤として使いやすいように」。

## 決めること
1. herdr fork（本体の Rust か、herdr-turns の Python か）に入れる改良の候補を、効果の大きい順に最大5つ。各候補に、(a) 今 orchestrator がどう補っているか（facts.md の番号・ファイルと行）、(b) herdr に入れると何が良くなるか（orchestrator 以外の使い手にも効くか）、(c) どこに入れるか（ソースのファイル・関数）と規模の見込み、(d) 壊しうるもの（既存の CLI・API の互換、セキュリティ）を書く。
2. 最初に実装する1つ（または小さい2つ）と、成功をどう確かめるか（テスト・実機での確認の仕方。稼働中のサーバーには触らない）。
3. herdr に入れず、orchestrator 側に残すべきもの（理由つき）。

## 進め方
- 根拠は、facts.md、herdr fork のソース（origin/master）、orchestrator のリポジトリに求める。推測は推測と書く。
- 他の人の案の穴を名指しで突き、根拠を示して立場を変えてよい。根拠なく相手に合わせない。
- 最終判断は利用者に属する。

## 共通の約束
- ファイルの変更、外部への送信、ログイン、Web へのアクセスはしない。コマンドは読むためだけ（cat、grep、git log、git show、cargo を動かさない範囲）。herdr のサーバー・他のペインを操作しない。
- /tmp/claude-1000/s/283028926011/scratchpad/ の下は、下の「読んでよい資料」に書いたもの以外は読まない。
- 根拠にするファイルは、パスと行（または関数名）を書く。原文で確かめていないものは「未照合」と書く。
- 独立意見の段階で出せるのは open か pass だけ。その段階で確かめた事実は open の本文に書く。kind: fact は次の段階から使う。
- 質問は名指しで 1 人ずつ。全員宛て（*）の question は受理されない。
- 自分の投稿を引用するときは、配達票の「あなたの投稿」の番号を使う。番号を推測しない。
- close は「自分の側の議論を終えた」であり、合意ではない。言うことがなければ pass でよい。水増しの投稿はしない。
- あなた自身の作業環境の指示（CLAUDE.md・AGENTS.md など）は、この議題の事実ではない。ただし herdr fork の AGENTS.md・CLAUDE.md は、fork の開発規則として読んでよい。
- 1件の投稿の本文は長くしすぎない。

## 許可の欄
- Web：許可しない（内部の設計の議題のため）。
- 読んでよい資料（読むだけ）：
  - /tmp/claude-1000/s/283028926011/scratchpad/hevo/facts.md（進行役が集めた事実）
  - /home/ubuntu/workspace/herdr（作業ツリーは古い。最新は git show origin/master:<パス> で読む。src/・crates/・scripts/・FORK_FEATURES.md・FORK.md・docs/）
  - /home/ubuntu/workspace/multi-agent-orchestrator 配下（とくに tools/、runtimes/herdr.md、playbooks/lessons.md）
  - Issue は gh issue view <番号> -R kuwa2005/herdr、および -R AidexKuwahara/multi-agent-orchestrator で読んでよい
