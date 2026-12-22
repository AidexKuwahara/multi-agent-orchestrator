#!/bin/bash
D=/tmp/claude-1000/s/283028926011/scratchpad/rules1
R=/home/ubuntu/.local/bin/herdr_agent_turns.py
ARGS=(turn-forum start
  --member "w3F:p6=designer:posts=10" --member "w3F:p9=factcheck:posts=10" --member "w3F:p7=skeptic:posts=10" --member "w3F:pA=simplifier:posts=10" 
  --role "designer=設計役。部下を最大7人に増やせる前提で、新しく要るルール（人数・役と AI の割り当て・ペインの作り方と片付け・起動と権限・役替え・多数への問いの回収）と、今のルールの直し方を具体的に出す"
  --role "factcheck=照合役。全員の主張を、このリポジトリの手順書・道具・台帳（records/consults.jsonl）・facts.md で照合し、照合済み・未照合・誤りを分ける。規則どうしの食い違いと、書いてあるのに守られていない規則を探す。自分でも案を出してよい"
  --role "skeptic=懐疑役。部下を増やすこと自体の害（費用、中継の誤り、点検しきれない、同じ誤りの多数決）と、今のルールの形骸化を反対の立場から突く。増やさない案・減らす案も出す"
  --role "simplifier=簡素化役。ルールが重すぎる・重なっている・使われていない所を探し、削る・まとめる案を出す。新しいルールの案には、その分どこを軽くするかを必ず問う"
  --topic-file "$D/topic.md" --run-dir "$D/run" --minutes 40 --foreground --ledger-out "$D/ledger.json")
cd /home/ubuntu/workspace/multi-agent-orchestrator && python3 tools/forum_precheck.py "${ARGS[@]}" || exit 1
[ "${1:-}" = "--check-only" ] && exit 0
for p in w3F:p6 w3F:p7 w3F:p8 w3F:p9 w3F:pA; do herdr agent wait "$p" --until idle --until done --timeout 120000 >/dev/null 2>&1; done
start=$(date +%s)
HERDR_PANE_ID=w3F:p1 python3 $R "${ARGS[@]}" > "$D/run.out" 2>&1
echo "rc=$? sec=$(( $(date +%s) - start ))" >> "$D/run.out"
