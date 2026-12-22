# -*- coding: utf-8 -*-
"""
Sekil 2 (PRISMA akisi) — yatay, gri tonlu, sayfa genisligine oturan surum.

Onceki surum dikeydi (3200x4000 piksel): sayfada 6 inc genislige
kuculdugunde govde yazisi yaklasik 3.5 punto kaliyordu ve sayfanin
buyuk bolumu bos kaliyordu. Burada sekil nihai olcusunde cizilir, yani
asagidaki punto degerleri basilan punto degerleridir; kutu yuksekligi
icerikten hesaplanir, boylece kutu ici bosluk kalmaz.
"""
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

import os
FIG_DIR = os.environ.get("EPICLOCK_FIG_DIR", "figures/output")
os.makedirs(FIG_DIR, exist_ok=True)


GENISLIK, YUKSEKLIK = 6.53, 4.45
GOVDE, BASLIK, ASAMA = 6.2, 6.6, 7.3
KENAR, BANT = "0.25", "0.90"

# satir yuksekligi ve ic kenar bosluklari, sekil yuksekliginin orani olarak
SATIR = (GOVDE + 2.1) / 72 / YUKSEKLIK
UST, ALT, SOL = 0.022, 0.016, 0.009

fig = plt.figure(figsize=(GENISLIK, YUKSEKLIK))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")


def sar(satirlar, w):
    """Metni kutu genisligine gore sarar. 6.2 puntoda ortalama karakter
    genisligi yaklasik 0.50 punto-em; kolon genisligi inc cinsinden."""
    n = max(12, int((w * GENISLIK - 2 * SOL * GENISLIK) * 72 / (GOVDE * 0.503)))
    out = []
    for s in satirlar:
        out.extend(textwrap.wrap(s, n) or [""])
    return out


def kutu(x, ust_y, w, baslik, satirlar, vurgu=False):
    """ust_y: kutunun ust kenari. Yukseklik icerikten hesaplanir.
    Donus: (alt_y, orta_x)."""
    gov = sar(satirlar, w)
    bas = sar([baslik], w) if baslik else []
    h = UST + ALT + (len(bas) + len(gov)) * SATIR
    y = ust_y - h
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                 boxstyle="round,pad=0.003,rounding_size=0.007",
                 linewidth=1.0 if vurgu else 0.7,
                 edgecolor="0.05" if vurgu else KENAR,
                 facecolor="white", zorder=3))
    ic = ust_y - UST
    for s in bas:
        ax.text(x + SOL, ic, s, fontsize=BASLIK, fontweight="bold",
                va="top", ha="left", zorder=4)
        ic -= SATIR
    for s in gov:
        ax.text(x + SOL, ic, s, fontsize=GOVDE, va="top", ha="left", zorder=4)
        ic -= SATIR
    return y, x + w / 2


def ok(x1, y1, x2, y2, yay=0.0):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                 mutation_scale=7, linewidth=0.8, color="0.15", zorder=2,
                 connectionstyle="arc3,rad=%.2f" % yay))


def dirsek(x1, y1, x2, y2, once="yatay"):
    """Kutularin ustunden gecmeyen, bos koridordan ilerleyen dirsekli ok."""
    ara = (x2, y1) if once == "yatay" else (x1, y2)
    ax.add_patch(FancyArrowPatch((x1, y1), ara, arrowstyle="-",
                 linewidth=0.8, color="0.15", zorder=2))
    ax.add_patch(FancyArrowPatch(ara, (x2, y2), arrowstyle="-|>",
                 mutation_scale=7, linewidth=0.8, color="0.15", zorder=2))


def yol(noktalar):
    """Birden cok kirilma noktasi olan ok. Son parca ok basi tasir."""
    for i in range(len(noktalar) - 1):
        a, b = noktalar[i], noktalar[i + 1]
        stil = "-|>" if i == len(noktalar) - 2 else "-"
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle=stil,
                     mutation_scale=7 if stil == "-|>" else 1,
                     linewidth=0.8, color="0.15", zorder=2))


def bant(x, w, etiket):
    ax.add_patch(plt.Rectangle((x, 0.952), w, 0.046, facecolor=BANT,
                               edgecolor="none", zorder=0))
    ax.text(x + w / 2, 0.975, etiket, fontsize=ASAMA, fontweight="bold",
            color="0.15", ha="center", va="center", zorder=1)


K1X, K1W = 0.004, 0.300        # sol kolon
K2X, K2W = 0.350, 0.300        # orta kolon
K3X, K3W = 0.696, 0.300        # sag kolon

bant(K1X, K1W, "Identification")
bant(K2X, K2W, "Screening")
bant(K3X, K3W, "Identification via other methods")

# ---- sol kolon: tanimlama ve tarama disi birakilanlar ----
a_alt, a_ox = kutu(K1X, 0.928, K1W,
    "Records identified (7–8 Nov 2026; n = 17,542)",
    ["PubMed 13,986 · NCBI GEO 2,321 series · ArrayExpress 654 · "
     "Europe PMC preprints 516 · dbGaP 24 · EGA 12 · TR Dizin 17 · "
     "MethBank 12"])

b_alt, b_ox = kutu(K1X, a_alt - 0.060, K1W,
    "Removed before screening", ["Duplicate records (n = 650)"])

c_alt, c_ox = kutu(K1X, b_alt - 0.060, K1W,
    "Records excluded (n = 12,243)",
    ["Animal-only or non-human (n = 5,579)",
     "Not a primary study (n = 1,832)",
     "No DNA methylation measurement (n = 3,809)",
     "No substance exposure (n = 1,023)"])

# ---- orta kolon: tarama ve uygunluk ----
d_alt, d_ox = kutu(K2X, 0.928, K2W,
    "Records screened (title and abstract)", ["(n = 16,892)"])

e_alt, e_ox = kutu(K2X, d_alt - 0.070, K2W,
    "Reports sought and assessed for eligibility", ["(n = 4,649)"])

f_alt, f_ox = kutu(K2X, e_alt - 0.070, K2W,
    "Reports excluded (n = 4,591)",
    ["No accessible sample-level dataset (n = 4,049)",
     "Dataset assessed under its repository record (n = 397)",
     "Controlled access only (n = 34) · Non-human (n = 1)",
     "No substance-exposure contrast (n = 40)",
     "No DNA methylation data (n = 38)",
     "Array < 100,000 CpG sites (n = 27)",
     "SuperSeries duplicate (n = 5)"])

# ---- sag kolon: diger yontemler ----
g_alt, g_ox = kutu(K3X, 0.928, K3W,
    "GEO series identified outside the database search",
    ["ArrayExpress mirrors (n = 315) and links from screened "
     "reports (n = 99); total n = 414",
     "Series assessed (n = 414), all excluded: non-human 158 · "
     "no substance 95 · < 100,000 CpG 85 · no methylation 76"])

# ---- alt bant: dahil edilenler, tam genislik ----
ALT_UST = min(c_alt, f_alt) - 0.090
ax.add_patch(plt.Rectangle((K1X, ALT_UST + 0.012), K3X + K3W - K1X, 0.046,
                           facecolor=BANT, edgecolor="none", zorder=0))
ax.text((K1X + K3X + K3W) / 2, ALT_UST + 0.035, "Included", fontsize=ASAMA,
        fontweight="bold", color="0.15", ha="center", va="center", zorder=1)

SOL_W, SAG_W = 0.470, 0.470
h_alt, h_ox = kutu(K1X, ALT_UST, SOL_W,
    "Eligible public DNA methylation datasets (n = 58)",
    ["56 GEO series (7,586 samples) and 2 ArrayExpress studies",
     "Tobacco/nicotine 31 · alcohol 14 · opioids 4 · cocaine 3 · "
     "methamphetamine 2 · injection drug use 2 · cannabis 1 · "
     "ketamine 1"], vurgu=True)

i_alt, i_ox = kutu(K3X + K3W - SAG_W, ALT_UST, SAG_W,
    "Reanalysed with one uniform pipeline (n = 47 GEO series)",
    ["49 exposure contrasts; 5,375 samples (Tables 3 and B1)",
     "Not reanalysable (n = 11): in vitro 4 · sequencing or "
     "region-level 3 · no processed matrix 1 · no exposure labels 1 · "
     "raw IDAT only 2 (Table A2)"], vurgu=True)

# ---- oklar ----
# Dikey akislar kolon icinde; kolonlar arasi gecisler bos koridorlarda
# dirsekle cizilir, boylece hicbir ok kutu uzerinden gecmez.
ok(a_ox, a_alt, a_ox, a_alt - 0.060)                     # tanimlanan -> yinelenen
dirsek(K1X + K1W, a_alt + 0.055, K2X, a_alt + 0.055)     # tanimlanan -> taranan
ok(d_ox, d_alt, d_ox, d_alt - 0.070)                     # taranan -> uygunluk
# Taranan -> dislanan kayitlar: kolonlar arasindaki bos koridordan inilir,
# yoksa yatay parca "Records identified" kutusunun uzerinden geciyordu.
SOL_KORIDOR = (K1X + K1W + K2X) / 2
_y = d_alt + 0.045
_hedef_y = c_alt + 0.170
yol([(K2X, _y), (SOL_KORIDOR, _y), (SOL_KORIDOR, _hedef_y),
     (K1X + K1W, _hedef_y)])
ok(e_ox, e_alt, e_ox, e_alt - 0.070)                     # uygunluk -> dislanan raporlar
KORIDOR = (K2X + K2W + K3X) / 2
dirsek(K2X + K2W, e_alt + 0.045, KORIDOR, ALT_UST + 0.060,
       once="yatay")                                     # uygunluk -> dahil edilen
ok(g_ox, g_alt, g_ox, ALT_UST + 0.060)                   # diger yontemler -> dahil
ok(K1X + SOL_W, ALT_UST - 0.075, K3X + K3W - SAG_W, ALT_UST - 0.075)  # uygun -> cozumlenen

print("en alt kenar: %.3f" % min(h_alt, i_alt))
fig.savefig(os.path.join(FIG_DIR, "Figure_2.png"), dpi=400)
fig.savefig(os.path.join(FIG_DIR, "Figure_2.tif"), dpi=600)
print("ok %.2fx%.2f inc" % (GENISLIK, YUKSEKLIK))
