#!/bin/bash
# Bir parti kontrasti 200 permutasyona tamamlar ve bitenin onbellegini siler.
# Onbellekler yeniden uretilebilir ara dosyalardir; sonuclar res2/*_calibN.json
# icinde durur. Disk 252 GB'lik bolumde daraldigi icin biter bitmez silinir.
for k in "$@"; do
  printf '%-12s ' "$k"
  timeout 190 python3 accum.py "$k" 200 170 2>&1 | tail -1
  python3 - "$k" <<'PY'
import json,os,sys,glob
k=sys.argv[1]; f='res2/%s_calibN.json'%k
if os.path.exists(f) and len(json.load(open(f))['null_counts'])>=200:
    for g in glob.glob('cache_%s*.npy'%k):
        try: os.remove(g)
        except OSError: pass
PY
done
