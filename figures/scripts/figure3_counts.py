# -*- coding: utf-8 -*-
"""
Sekil 3 — kontrast basina anlamli CpG sayisi, kalibrasyon durumuyla.

Iki duzeltme:
  1) Onceki surum belgede 6.30 x 8.05 inc yer kapliyordu; sayfa metin
     yuksekligi ~9 inc oldugu icin yanina hicbir sey sigmiyor, sekil
     basligi bile sonraki sayfaya tasip arkasinda bos sayfa birakiyordu.
     Burada 6.53 inc genislikte ve yaklasik 5 inc yukseklikte cizilir.
  2) Onceki surum kalibrasyon bilgisini calibration.csv'den okuyordu:
     orada yalnizca 17 kontrast vardi ve p degerleri 10 permutasyonluk
     ilk kosudan geliyordu (taban 0.091). Ustelik "calibrated" etiketi
     p <= 0.10 esigiyle basiliyordu, oysa makale boyunca esik 0.05.
     Artik calibration_all49.csv okunur: 49 kontrast, 200 permutasyon,
     esik 0.05.
"""
import glob
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import os
FIG_DIR = os.environ.get("EPICLOCK_FIG_DIR", "figures/output")
os.makedirs(FIG_DIR, exist_ok=True)


plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 7,
                     "axes.spines.top": False, "axes.spines.right": False})

# Okabe-Ito: renk burada sinifi kodlayan veridir, susleme degil.
PAL = {"Tobacco": "#0072B2", "Alcohol": "#E69F00", "Cocaine": "#D55E00",
       "Methamphetamine": "#009E73", "Opioid": "#56B4E9",
       "Injection drug use": "#B3B3B3", "Ketamine": "#CC79A7"}

R = pd.DataFrame([json.load(open(f)) for f in glob.glob("res2/*.json")
                  if "calib" not in f])
C = pd.read_csv("calibration_all49.csv").set_index("key")
R = R.join(C[["p", "calib", "nperm"]], on="key")
R["cls"] = R["sub"].str.replace(r" \(.*\)", "", regex=True)
R["cls"] = pd.Categorical(R.cls, list(PAL))
R = R.sort_values(["cls", "fdr05"], ascending=[True, False])
ctx = R["sub"].str.extract(r"\((.*)\)")[0].fillna("")
R["lab"] = (R.gse + " · " + R.tissue
            + np.where(ctx != "", " (" + ctx + ")", "")
            + "  " + R.n_exposed.astype(str) + "/" + R.n_control.astype(str))

fig, ax = plt.subplots(figsize=(6.53, 5.05))
yy = np.arange(len(R))[::-1]
ax.barh(yy, np.log10(R.fdr05 + 1), color=[PAL[c] for c in R.cls],
        edgecolor="black", lw=0.2, height=0.70)
for i, (v, kal) in enumerate(zip(R.fdr05, R.calib)):
    etiket = "{:,}".format(int(v)) + ("  calibrated" if kal == "Yes"
                                      else "  not calibrated")
    ax.text(np.log10(v + 1) + 0.06, yy[i], etiket, va="center", fontsize=5.4)
ax.set_yticks(yy); ax.set_yticklabels(R.lab, fontsize=5.4)
ax.set_ylim(-0.8, len(R) - 0.2)
ax.set_xticks(range(7))
ax.set_xticklabels(["0", "10", "100", "1,000", "10,000", "100,000",
                    "1,000,000"], fontsize=6.2)
ax.set_xlim(0, 7.6)
ax.set_xlabel("CpG sites at FDR < 0.05 (log scale)", fontsize=6.6)
ax.tick_params(axis="y", length=0, pad=1.5)
h = [plt.Rectangle((0, 0), 1, 1, color=PAL[c]) for c in PAL]
ax.legend(h, list(PAL), loc="lower right", frameon=False, fontsize=5.8,
          title="Substance class", title_fontsize=6.2, labelspacing=0.25,
          handlelength=1.2, handleheight=0.8)
fig.tight_layout(pad=0.3)
fig.savefig(os.path.join(FIG_DIR, "F_counts.png"), dpi=400)
fig.savefig(os.path.join(FIG_DIR, "F_counts.tif"), dpi=600)
print("kontrast:", len(R), "| kalibre:", (R.calib == "Yes").sum())
print("ok 6.53x5.05 inc")
