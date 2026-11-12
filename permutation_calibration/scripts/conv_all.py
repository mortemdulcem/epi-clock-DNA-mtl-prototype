# -*- coding: utf-8 -*-
"""
Yakinsama analizi: tamamlanmis 200 permutasyonluk kosulari yeniden
orneklaeyerek, daha az permutasyonla ne kaybedildigini olcer.

Yeni permutasyon kosulmaz; her kontrastin saklanmis 200 null sayimindan
n buyuklugunde altkumeler cekilir, her altkume icin ampirik p hesaplanir.
Bildirilen iki buyukluk: p'nin standart sapmasi ve kalibrasyon kararinin
tam 200 permutasyonluk kararla uyusma orani.

Cikti: calib_convergence.csv
"""
import csv
import glob
import json
import os

import numpy as np

CEKIM = 1000
BOYUTLAR = [10, 20, 50, 100, 150, 200]
rng = np.random.default_rng(0)

satir = []
for f in sorted(glob.glob("res2/*_calibN.json")):
    k = os.path.basename(f).replace("_calibN.json", "")
    d = json.load(open(f))
    null = np.asarray(d["null_counts"], float)
    if len(null) < 200:
        continue
    obs = d["observed"]
    asan = null >= obs
    tam_p = (asan.sum() + 1) / (len(null) + 1)
    tam_karar = tam_p <= 0.05
    for n in BOYUTLAR:
        if n > len(null):
            continue
        # Altkumeler yerine koymadan cekilir: sorulan sey "yalnizca n
        # permutasyon kossaydim ne olurdu", yani ayni havuzdan n farkli
        # permutasyon. Yerine koyarak cekmek ayni permutasyonu tekrar
        # sayar ve varyansi oldugundan buyuk gosterir.
        idx = np.argsort(rng.random((CEKIM, len(null))), axis=1)[:, :n]
        ps = (asan[idx].sum(1) + 1) / (n + 1)
        satir.append({"key": k, "N": n, "p_sd": float(ps.std()),
                      "agree": float(np.mean((ps <= 0.05) == tam_karar))})

with open("calib_convergence.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["key", "N", "p_sd", "agree"])
    w.writeheader()
    w.writerows(satir)

import collections
g = collections.defaultdict(list)
for s in satir:
    g[s["N"]].append(s)
print("kontrast:", len({s["key"] for s in satir}))
for n in BOYUTLAR:
    v = g[n]
    if v:
        print("  N=%-4d p_sd=%.4f  uyum=%.0f%%"
              % (n, np.mean([x["p_sd"] for x in v]),
                 100 * np.mean([x["agree"] for x in v])))
