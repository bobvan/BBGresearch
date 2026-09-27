#!/bin/bash
# Shard a per-block analysis across K nice'd workers, then merge into ONE jsonl (dedup by file).
# usage: ch22_parallel.sh <target.jsonl> <K> <blk_*.npy ...>
# Blocks already present in <target.jsonl> are skipped (ch22_anchor --jsonl does that per shard, so
# each shard is seeded with the target's contents first). Safe to re-run; never runs alongside a capture
# by policy -- 4 workers on a Pi 5 would starve the capture's deadline.
set -u
T=$1; K=$2; shift 2
cd /home/bob/tools
D=$(dirname "$T"); B=$(basename "$T" .jsonl)
for i in $(seq 0 $((K-1))); do cp "$T" "$D/$B.shard$i.jsonl" 2>/dev/null || : ; done
i=0; declare -a L
for f in "$@"; do L[$((i % K))]+=" $f"; i=$((i+1)); done
for s in $(seq 0 $((K-1))); do
  nohup nice python3 ch22_anchor.py --jsonl "$D/$B.shard$s.jsonl" ${L[$s]} > "$D/$B.shard$s.log" 2>&1 &
  P[$s]=$!
done
for s in $(seq 0 $((K-1))); do wait ${P[$s]}; done
python3 - "$T" $(for s in $(seq 0 $((K-1))); do echo "$D/$B.shard$s.jsonl"; done) <<'PY'
import sys, json
tgt=sys.argv[1]; seen={}; order=[]
for p in sys.argv[2:]:
    for l in open(p):
        try: r=json.loads(l)
        except Exception: continue
        f=r.get("file")
        if f and f not in seen: seen[f]=l; order.append(f)
with open(tgt,"w") as fh:
    for f in sorted(order): fh.write(seen[f] if seen[f].endswith("\n") else seen[f]+"\n")
print(f"merged {len(order)} blocks -> {tgt}")
PY
rm -f "$D/$B".shard*.jsonl
