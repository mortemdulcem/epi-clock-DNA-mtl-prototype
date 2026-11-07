
import gzip, io, re, json, urllib.request, numpy as np, pandas as pd, time
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
acc = "GSE70977"
u = f"https://ftp.ncbi.nlm.nih.gov/geo/series/GSE70nnn/{acc}/matrix/{acc}_series_matrix.txt.gz"
urllib.request.urlretrieve(u, f"{acc}_series_matrix.txt.gz")
meta, skip, n = {}, 0, 0
with gzip.open(f"{acc}_series_matrix.txt.gz","rt",encoding="utf8",errors="replace") as f:
    for i,line in enumerate(f):
        if line.startswith("!Sample_geo_accession"): meta["gsm"] = [x.strip('"') for x in line.rstrip("\n").split("\t")[1:]]
        if line.startswith("!Sample_characteristics_ch1"):
            vals = [x.strip('"') for x in line.rstrip("\n").split("\t")[1:]]
            meta.setdefault("ch", []).append(vals)
        if line.startswith("!series_matrix_table_begin"): skip = i+1; break
ch = meta["ch"]
def field(prefix):
    for vals in ch:
        if vals and vals[0].lower().startswith(prefix): return [v.split(":",1)[1].strip() if ":" in v else "" for v in vals]
fields = {p: field(p) for p in ["packyrs","age","gender","sex","smoking","current","status"]}
print({k:(v[:4] if v else None) for k,v in fields.items()})
df = pd.read_csv(f"{acc}_series_matrix.txt.gz", sep="\t", skiprows=skip, index_col=0, low_memory=False, comment="!")
df = df.apply(pd.to_numeric, errors="coerce").astype("float32")
df = df.dropna(thresh=int(df.shape[1]*0.95)).fillna(df.mean(axis=1)) if False else df.dropna()
print("beta matrisi:", df.shape)
py = pd.to_numeric(pd.Series(fields["packyrs"]), errors="coerce").values
ok = np.isfinite(py)
df = df.loc[:, np.array(meta["gsm"])[ok]] if df.columns[0].startswith("GSM") else df.iloc[:, ok]
y = py[ok]; print("etiketli örnek:", len(y), "| pack-year aralığı:", y.min(), y.max(), "| medyan:", np.median(y), "| sıfır:", int((y==0).sum()))
df.to_pickle("beta_GSE70977.pkl"); np.save("y_GSE70977.npy", y)
age = pd.to_numeric(pd.Series(fields["age"]), errors="coerce").values[ok] if fields["age"] else None
np.save("age_GSE70977.npy", age if age is not None else np.zeros(len(y)))
print("tamam")
