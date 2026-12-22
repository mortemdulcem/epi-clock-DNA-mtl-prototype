# -*- coding: utf-8 -*-
"""
Sekil 1 (genel mimari) — yatay, gri tonlu, sayfa genisligine oturan surum.

Onceki surum dikeydi (belgede 6.30 x 7.17 inc): sayfanin neredeyse
tamamini kapliyor, govde yazisi kuculuyor ve arkasinda bos alan
birakiyordu. Burada sekil nihai olcusunde cizilir; asagidaki punto
degerleri basilan punto degerleridir. Kutu yuksekligi icerikten
hesaplanir, boylece kutu ici bosluk kalmaz.
"""
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

import os
FIG_DIR = os.environ.get("EPICLOCK_FIG_DIR", "figures/output")
os.makedirs(FIG_DIR, exist_ok=True)


GENISLIK, YUKSEKLIK = 6.53, 4.30
GOVDE, BASLIK = 6.2, 6.6
KENAR = "0.25"

SATIR = (GOVDE + 2.1) / 72 / YUKSEKLIK
UST, ALT, SOL = 0.024, 0.018, 0.009

fig = plt.figure(figsize=(GENISLIK, YUKSEKLIK))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")


def sar(satirlar, w, kalin=False):
    # Kalin yazi daha genis oldugu icin baslik sarma butcesi daraltilir;
    # aksi halde "4d. Anomaly detection" kutudan tasiyordu.
    punto = BASLIK * 0.545 if kalin else GOVDE * 0.503
    n = max(10, int((w * GENISLIK - 2 * SOL * GENISLIK) * 72 / punto))
    out = []
    for s in satirlar:
        out.extend(textwrap.wrap(s, n) or [""])
    return out


def kutu(x, ust_y, w, baslik, satirlar, kesikli=False, vurgu=False):
    gov = sar(satirlar, w)
    bas = sar([baslik], w, kalin=True) if baslik else []
    h = UST + ALT + (len(bas) + len(gov)) * SATIR
    y = ust_y - h
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                 boxstyle="round,pad=0.003,rounding_size=0.007",
                 linewidth=1.0 if vurgu else 0.7,
                 linestyle=(0, (3, 2)) if kesikli else "solid",
                 edgecolor="0.05" if vurgu else KENAR,
                 facecolor="white", zorder=3))
    ic = ust_y - UST
    for s in bas:
        ax.text(x + SOL, ic, s, fontsize=BASLIK, fontweight="bold",
                va="top", ha="left", zorder=4); ic -= SATIR
    for s in gov:
        ax.text(x + SOL, ic, s, fontsize=GOVDE, va="top", ha="left",
                zorder=4); ic -= SATIR
    return y, x + w / 2


def ok(x1, y1, x2, y2, kesikli=False):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                 mutation_scale=7, linewidth=0.8, color="0.15", zorder=2,
                 linestyle=(0, (3, 2)) if kesikli else "solid"))


def yol(noktalar, kesikli=False):
    for i in range(len(noktalar) - 1):
        a, b = noktalar[i], noktalar[i + 1]
        son = i == len(noktalar) - 2
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>" if son else "-",
                     mutation_scale=7 if son else 1, linewidth=0.8,
                     color="0.15", zorder=2,
                     linestyle=(0, (3, 2)) if kesikli else "solid"))


ANA_X, ANA_W = 0.004, 0.690          # ana hat alani
KEM_X, KEM_W = 0.714, 0.282          # kemoinformatik kolonu

# ---- satir 1: 1-2-3 ----
S1 = (ANA_W - 2 * 0.018) / 3
x1, x2, x3 = ANA_X, ANA_X + S1 + 0.018, ANA_X + 2 * (S1 + 0.018)
a1, c1 = kutu(x1, 0.930, S1, "1. Data sources",
    ["Public methylation datasets (GEO, ArrayExpress) · literature "
     "(PubMed, EWAS Catalog) · genomic (Ensembl, NCBI) · "
     "pharmacological (ClinPGx) · chemical (PubChem, ChEMBL)"])
a2, c2 = kutu(x2, 0.930, S1, "2. Data acquisition and integration",
    ["Retrieval, harmonisation and linkage of heterogeneous sources; "
     "origin of each input retained"])
a3, c3 = kutu(x3, 0.930, S1, "3. Preprocessing and feature representation",
    ["Quality control · β-to-M transformation · metadata and covariates · "
     "cell-type composition · batch (BeadChip) annotation · feature "
     "selection within training folds"])

# ---- satir 2: 4a-4d ----
UST2 = min(a1, a2, a3) - 0.075
S2 = (ANA_W - 3 * 0.014) / 4
dorder = []
for i, (bas, gov) in enumerate([
        ("4a. Differential methylation",
         ["limma models", "Covariate adjustment", "Benjamini–Hochberg FDR"]),
        ("4b. Epigenetic age",
         ["Horvath · Hannum", "PhenoAge · GrimAge", "DunedinPACE"]),
        ("4c. Machine learning",
         ["XGBoost · Random Forest", "ElasticNet", "SHAP explanations"]),
        ("4d. Anomaly detection",
         ["Isolation Forest · LOF", "Autoencoder · CpG z",
          "Mahalanobis distance"])]):
    dorder.append(kutu(ANA_X + i * (S2 + 0.014), UST2, S2, bas, gov))

# ---- satir 3: 5 ----
UST3 = min(a for a, _ in dorder) - 0.070
TAM_X, TAM_W = 0.004, 0.992
a5, c5 = kutu(TAM_X, UST3, TAM_W, "5. Evidence-aware interpretation",
    ["Prediction confidence reported separately from evidence strength",
     "Design checks: tissue, sample size, confounders, array batch, "
     "validation status"], vurgu=True)

# ---- satir 4: 6 ve 7 ----
UST4 = a5 - 0.070
S4 = (TAM_W - 0.018) / 2
a6, c6 = kutu(TAM_X, UST4, S4, "6. Traceability and audit",
    ["Append-only SHA-256 audit log · model registry · scientific and "
     "computational provenance"])
a7, c7 = kutu(TAM_X + S4 + 0.018, UST4, S4, "7. Interpretable output",
    ["Integrated results with evidence context; traceable and reproducible"])

# ---- kemoinformatik modulu (kesikli) ----
ak, ck = kutu(KEM_X, 0.930, KEM_W, "Cheminformatics module",
    ["Markush rules (10 classes; 29,277 variants)",
     "Likelihood-of-appearance ranking",
     "m/z, isotope envelope, retention-time window, product ions",
     "Library and analogue matching",
     "Confidence capped without reference material",
     "Outputs: search targets, not exposure evidence"], kesikli=True)

# ---- oklar ----
ok(x1 + S1, a1 + (0.930 - a1) / 2, x2, a2 + (0.930 - a2) / 2)
ok(x2 + S1, a2 + (0.930 - a2) / 2, x3, a3 + (0.930 - a3) / 2)
# Dagitim: tek bir yatay cubuk, ardindan her kutuya dikey ok. Parca parca
# cizilince cubugun altinda bosluk goruluyordu.
YCUBUK = a3 - 0.038
ax.add_patch(FancyArrowPatch((c3, a3), (c3, YCUBUK), arrowstyle="-",
             linewidth=0.8, color="0.15", zorder=2))
ax.add_patch(FancyArrowPatch((min(c for _, c in dorder), YCUBUK),
             (max(c for _, c in dorder), YCUBUK), arrowstyle="-",
             linewidth=0.8, color="0.15", zorder=2))
for a, c in dorder:
    ok(c, YCUBUK, c, UST2)
for a, c in dorder:                                   # 4a..4d -> 5
    yol([(c, a), (c, UST3 + 0.030), (c5 if False else c, UST3)])
ok(c6, a5, c6, UST4)   # 5 -> 6 (kutu 5 tam genislikte, dogrudan iner)
ok(TAM_X + S4, UST4 - 0.045, TAM_X + S4 + 0.018, UST4 - 0.045)   # 6 -> 7
# Modulden 1. adima: satirin ustundeki bos koridordan sola gidilir.
# Onceki surumde bu ok modulun kenarinda havada bitiyordu.
UST_KORIDOR = 0.962
yol([(ck, 0.930), (ck, UST_KORIDOR), (c1, UST_KORIDOR), (c1, 0.930)],
    kesikli=True)
# Modulden 5. adima: sag taraftaki bos koridordan inilir.
yol([(ck, ak), (ck, UST3)], kesikli=True)

print("en alt: %.3f" % min(a6, a7))
fig.savefig(os.path.join(FIG_DIR, "Figure_1.png"), dpi=400)
fig.savefig(os.path.join(FIG_DIR, "Figure_1.tif"), dpi=600)
print("ok %.2fx%.2f inc" % (GENISLIK, YUKSEKLIK))
