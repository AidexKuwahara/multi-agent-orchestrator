#!/bin/bash
# 使い方: run.sh A|B   A: proposer=p3(Grok) critic=p4(Claude) / B: 入れ替え
D=/tmp/claude-1000/s/283028926011/scratchpad/cmp22
R=/tmp/claude-1000/s/283028926011/scratchpad/wt-wake/scripts/herdr_agent_turns.py
case "$1" in
  A) P=w3F:p3; C=w3F:p4;;
  B) P=w3F:p4; C=w3F:p3;;
  *) echo "A|B"; exit 2;;
esac
ARGS=(turn-forum start
  --member "$P=proposer:posts=8" --member "$C=critic:posts=8"
  --role "proposer=提案役。進行役の案を具体化する。何を自動にし何を手に残すか、最初の最小の範囲、成功の測り方を出す。批判を受けて案を直してよい"
  --role "critic=批判役。提案の穴（作る費用、壊れやすさ、手に残すべき判断の自動化、効果の根拠の無さ）を根拠つきで突く。作らない案の側にも立ってよい。照合もこの役が行う"
  --topic-file "$D/topic.md" --run-dir "$D/run$1" --minutes 30 --foreground)
cd /home/ubuntu/workspace/multi-agent-orchestrator && python3 tools/forum_precheck.py "${ARGS[@]}" || exit 1
for p in w3F:p3 w3F:p4; do herdr agent prompt "$p" "/clear" >/dev/null 2>&1; done
sleep 8
for p in w3F:p3 w3F:p4; do herdr agent wait "$p" --until idle --until done --timeout 120000 >/dev/null 2>&1; done
start=$(date +%s)
HERDR_PANE_ID=w3F:p1 python3 $R "${ARGS[@]}" > "$D/run$1.out" 2>&1
echo "rc=$? sec=$(( $(date +%s) - start ))" >> "$D/run$1.out"
