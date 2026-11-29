# The 12B gate (ADR 0002): the golden set on each model named, through llama-swap, 6 at a time like the 31B reference run
# (runs/measure3.json), then dalila.eval.gate. Usage: bash distill/gate.sh dalila-12b gemma4-12b-base
cd /c/Users/moham/Documents/afi-dalila
set -a; . ./.env; set +a
export AFI_SETTINGS_DB="$(pwd)/data/cache/distill/settings-scratch.db" AFI_LEARNING_DB="$(pwd)/data/cache/distill/learning-scratch.db"
export AFI_GPU_ALLOW_COLD=1 AFI_LLM_TIMEOUT=120 PYTHONIOENCODING=utf-8
for m in "$@"; do
  curl -s -m 30 -H "Authorization: Bearer $AFI_LLM_API_KEY" http://100.80.43.34:8080/unload > /dev/null
  for i in $(seq 1 30); do  # the eval refuses a busy GPU: wait until nothing is loaded
    curl -s -m 5 -H "Authorization: Bearer $AFI_LLM_API_KEY" http://100.80.43.34:8080/running | grep -q '"running":\[\]' && break
    sleep 2
  done
  echo "== $m $(date)"
  t="$m${GATE_SAMPLE:+_s$GATE_SAMPLE}"  # GATE_SAMPLE=150: about 150 lines spread over the set, for a quick comparison
  AFI_LLM_MAIN="$m" uv run --no-sync python -m dalila.eval.run --workers 6 ${GATE_SAMPLE:+--sample $GATE_SAMPLE} --out "runs/gate_$t.md" --json "runs/gate_$t.json" > "runs/gate_$t.log" 2>&1
  head -3 "runs/gate_$t.md"
  uv run --no-sync python -m dalila.eval.gate runs/measure3.json "runs/gate_$t.json" > "runs/gate_$t.decision.txt" 2>&1
  cat "runs/gate_$t.decision.txt"
done
echo "gate done $(date)"
