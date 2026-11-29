# The 12B gate (ADR 0002): the golden set on each model named, through llama-swap, 6 at a time like the 31B reference run
# (runs/measure3.json), then dalila.eval.gate. Usage: bash distill/gate.sh dalila-12b gemma4-12b-base
cd /c/Users/moham/Documents/afi-dalila
set -a; . ./.env; set +a
export AFI_SETTINGS_DB="$(pwd)/data/cache/distill/settings-scratch.db" AFI_LEARNING_DB="$(pwd)/data/cache/distill/learning-scratch.db"
export AFI_GPU_ALLOW_COLD=1 AFI_LLM_TIMEOUT=120 PYTHONIOENCODING=utf-8
for m in "$@"; do
  curl -s -m 30 -H "Authorization: Bearer $AFI_LLM_API_KEY" http://100.80.43.34:8080/unload > /dev/null
  sleep 5
  echo "== $m $(date)"
  AFI_LLM_MAIN="$m" uv run python -m dalila.eval.run --workers 6 --out "runs/gate_$m.md" --json "runs/gate_$m.json" > "runs/gate_$m.log" 2>&1
  head -3 "runs/gate_$m.md"
  uv run python -m dalila.eval.gate runs/measure3.json "runs/gate_$m.json" > "runs/gate_$m.decision.txt" 2>&1
  cat "runs/gate_$m.decision.txt"
done
echo "gate done $(date)"
