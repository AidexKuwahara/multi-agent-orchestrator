#!/bin/bash
D=/tmp/claude-1000/s/283028926011/scratchpad/hevo
R=/tmp/claude-1000/s/283028926011/scratchpad/wt-wake/scripts/herdr_agent_turns.py
ARGS=(turn-forum start
  --member "w3F:p3=designer:posts=10" --member "w3F:p4=factcheck:posts=10" --member "w3F:p2=user:posts=3"
  --role "designer=設計役。herdr fork の改良候補と優先順位、最初の1手、herdr に入れず orchestrator に残すものを出す。ソースの入れ場所と規模も書く"
  --role "factcheck=照合役。全員の主張を herdr fork のソース（origin/master）・orchestrator のリポジトリ・facts.md で照合し、照合済み・未照合・誤りを分ける。実装の難しさと互換の壊れを見積もる。自分でも案を出してよい"
  --role "user=使い手役。orchestrator を日々使う側から、どの不便が実際に多く起き、どれが効くかを短く述べる。枠が少ないので要点だけ"
  --topic-file "$D/topic.md" --run-dir "$D/run" --minutes 30 --foreground)
cd /home/ubuntu/workspace/multi-agent-orchestrator && python3 tools/forum_precheck.py "${ARGS[@]}" || exit 1
for p in w3F:p2 w3F:p3 w3F:p4; do herdr agent prompt "$p" "/clear" >/dev/null 2>&1; done
sleep 8
for p in w3F:p2 w3F:p3 w3F:p4; do herdr agent wait "$p" --until idle --until done --timeout 120000 >/dev/null 2>&1; done
start=$(date +%s)
HERDR_PANE_ID=w3F:p1 python3 $R "${ARGS[@]}" > "$D/run.out" 2>&1
echo "rc=$? sec=$(( $(date +%s) - start ))" >> "$D/run.out"
