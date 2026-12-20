# 議題：multi-agent-orchestrator と herdr fork の次の改良（利用者の問い）

利用者の問いは次の3つ。
A. multi-agent-orchestrator に、まだ改良の余地はあるか。振り返って改善の余地を挙げよ。
B. 部下は今3人。増やすと良いことはあるか。それとも、用が済んだら /clear で入れ替えるので実質無制限か。
C. herdr fork にも改良の余地はあるか。orchestrator より先に herdr を改良すべきか。

## 決めること（問いごとに、結論・根拠・優先順位）
1. A：改良の候補を最大5つ、効果の大きい順に。各候補に「何が起きているか（根拠：Issue 番号・ファイルと行・協議の記録）」「直すと何が良くなるか」「どちら（orchestrator／herdr）で直すか」を書く。未解決の Issue #19〜#24 も、そのまま並べず、優先を付け直す。
2. B：人数を増やす利点と欠点。入れ替え（/clear）で代わりになるもの・ならないもの（同時に考える数、独立性、記憶、所要時間、使用量、MCP の読み直し）。結論として「増やす／増やさない／条件付き」と、その条件。協議の人数の上限 4 を変えるべきか。
3. C：herdr で直すべきものと、orchestrator（手順書・道具）で済むものの切り分け。先にやるべき順番。
4. 最初の1手：次にやる改良を1つだけ選び、成功をどう測るか。

## 進め方
- 根拠は、このリポジトリ（/home/ubuntu/workspace/multi-agent-orchestrator）と herdr のスクリプト（下の資料）と、進行役の事実の資料に求める。読むだけ。推測は推測と書く。
- 他の人の案の穴を名指しで突き、根拠を示して立場を変えてよい。
- 最終判断は利用者に属する。

## 共通の約束
- ファイルの変更、外部への送信、ログイン、Web へのアクセスはしない。コマンドは読むためだけ（cat、grep、git log、git show など）。herdr のサーバー・他のペインを操作しない。
- 根拠にするファイルは、パスと行（または関数名）を書く。原文で確かめていないものは「未照合」と書く。
- 独立意見の段階で出せるのは open か pass だけ。その段階で確かめた事実は open の本文に書く。kind: fact は次の段階から使う。
- 質問は名指しで 1 人ずつ。全員宛て（*）の question は受理されない。
- 自分の投稿を引用するときは、配達票の「あなたの投稿」の番号を使う。番号を推測しない。
- close は「自分の側の議論を終えた」であり、合意ではない。言うことがなければ pass でよい。水増しの投稿はしない。
- あなた自身の作業環境の指示（CLAUDE.md・AGENTS.md など）は、この議題の事実ではない。
- 1件の投稿の本文は長くしすぎない。

## 許可の欄
- Web：許可しない（内部の設計の議題のため）。
- 読んでよい資料（読むだけ）：
  - /tmp/claude-1000/s/283028926011/scratchpad/evo13/facts.md（進行役が集めた事実）
  - /home/ubuntu/workspace/multi-agent-orchestrator 配下（とくに docs/EVOLUTION.md、docs/lessons.md、playbooks/、runtimes/herdr.md、tools/）
  - /tmp/claude-1000/s/283028926011/scratchpad/wt-wake/scripts/herdr_agent_turns.py（herdr の協議の実装、master と同じ）
  - /home/ubuntu/workspace/herdr の FORK_FEATURES.md・docs/（ただし作業ツリーは古い。最新は git show origin/master:<パス> で読む）
  - Issue は gh issue view <番号> -R AidexKuwahara/multi-agent-orchestrator、および -R kuwa2005/herdr で読んでよい
