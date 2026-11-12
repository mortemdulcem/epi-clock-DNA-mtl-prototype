import os
import pandas as pd,numpy as np,subprocess,os,re,sys,json,gzip,time
from scipy import stats
from statsmodels.stats.multitest import multipletests
import cfg
B='/usr/local/lib/python3.13/site-packages/biolearn/data/'
REF={'450K':pd.read_csv(B+'450K_reinius_12_reference.csv',index_col=0),
     'EPIC':pd.read_csv(B+'EPIC_salas_18_reference.csv',index_col=0)}
REFCPG=set().union(*[set(r.index) for r in REF.values()])
BLOOD=re.compile(r'blood|pbmc|lympho|leukoc|t cells|cord|cd8|cd4|monocyt|granulo',re.I)
def base(g): return f"https://ftp.ncbi.nlm.nih.gov/geo/series/{g[:-3]}nnn/{g}/"
def stream(url):
    lp=os.path.join(os.path.dirname(os.path.abspath(__file__)),'dl',url.rsplit('/',1)[-1])
    if os.path.exists(lp) and os.path.getsize(lp)>1000:
        return subprocess.Popen(['bash','-c',f"gzip -dc '{lp}'"],stdout=subprocess.PIPE)
    return subprocess.Popen(['bash','-c',f"curl -sS -f --retry 3 -m 14400 '{url}' | gzip -dc"],stdout=subprocess.PIPE)
def sniff_url(url):
    # Yerel kopya varsa ondan oku. Eskiden bu islev yalnizca ayiriciyi
    # anlamak icin dosyanin tamamini agdan cekmeye calisiyordu ve zaman
    # asimi yoktu; bu ortamda GEO erisimi izin listesi disinda oldugu icin
    # cagri dakikalarca asili kaliyor ve islem yuklemeye bile varamiyordu
    # (GSE89181'de 9 dakika, CPU 13 saniye).
    lp=os.path.join(os.path.dirname(os.path.abspath(__file__)),'dl',url.rsplit('/',1)[-1])
    if os.path.exists(lp) and os.path.getsize(lp)>1000:
        kaynak = f"gzip -dc '{lp}'"
    else:
        kaynak = f"curl -sS -f --retry 2 -m 120 '{url}' | gzip -dc 2>/dev/null"
    # Bos satirlar da atlanir. Seri matris dosyalarinda metadata bloklari
    # arasinda bos satir bulunuyor; bunlar '!' ya da '#' ile baslamadigi icin
    # filtreden geciyor ve head -1 bos satiri aliyordu. Sonuc: ayirici sekme
    # yerine r'\s+' olarak dondurulup pandas C motorundan dusuyor ve 250 MB'lik
    # dosya dakikalarca ayristiriliyordu (GSE89181'de 9 dakika).
    l=subprocess.run(['bash','-c',
                      kaynak + " 2>/dev/null | grep -v '^[!#]' | awk 'NF' | head -1"],
                     capture_output=True,text=True).stdout
    return '\t' if '\t' in l else (',' if ',' in l else r'\s+')
def design(m,y,cov,fe):
    X=pd.DataFrame({'const':1.0,'exp':np.asarray(y,float)},index=m.index)
    for c in cov:
        if c not in m: continue
        v=m[c].replace({'nan':np.nan,'NA':np.nan,'None':np.nan})
        n=pd.to_numeric(v,errors='coerce')
        if not fe and n.notna().mean()>0.8:
            if n.std()>0: X[c]=n.fillna(n.median())
        else:
            dm=pd.get_dummies(v.fillna('NA'),prefix=c,drop_first=True,dtype=float)
            dm=dm.loc[:,dm.std()>0]; X=pd.concat([X,dm],axis=1)
    return X
def drop_collinear(X):
    q,r=np.linalg.qr(X.values.astype(float)); keep=np.abs(np.diag(r))>1e-8
    return X.loc[:,keep]
def colmap(cols,m,mode=None):
    keys={}
    for i,row in m.iterrows():
        cand={row.gsm,str(row.title),str(row.description),str(row.source),str(row.get('sentrix','')),str(row.title).split('_')[0]}
        cand|=set(re.split(r'[ _,;\[\]]+',str(row.title)))|set(re.findall(r'\[(.*?)\]',str(row.title)))
        cand|=set(re.findall(r'(\d{10,12}_R\d\dC\d\d)',' '.join(map(str,row.values))))
        if mode=='title_prefix': cand={str(row.title).split('_')[0]}
        if mode=='desc_X': cand=set(re.findall(r'\bX\d+\b',' '.join(map(str,row.values))))
        for c in cand:
            if c and c!='nan': keys.setdefault(c,set()).add(i)
    mp={}
    for c in cols:
        cc=re.sub(r'\.AVG_Beta$','',str(c).strip('"').strip().lstrip('﻿'))
        if re.search(r'detection|pval|p\.val|detp',cc,re.I) or cc.endswith('.Intensity'): continue
        hit=keys.get(cc)
        if hit and len(hit)==1: mp[c]=next(iter(hit))
    return mp
def deconvolve(Bsub,ref):
    s=ref.index.intersection(Bsub.index)
    if len(s)<0.5*len(ref): return None
    Rf=ref.loc[s].values; Y=Bsub.loc[s].values
    from scipy.optimize import nnls
    out=[]
    for j in range(Y.shape[1]):
        y=Y[:,j]; ok=~np.isnan(y)
        if ok.sum()<10: out.append(np.full(Rf.shape[1],np.nan)); continue
        w,_=nnls(Rf[ok],y[ok]); s_=w.sum()
        out.append(w/s_ if s_>0 else w)
    return pd.DataFrame(out,index=Bsub.columns,columns=ref.columns)
def analyse(key):
    c=cfg.C[key]; g=c.get('gse',key)
    m=pd.read_csv(f'meta/{g}.csv',dtype=str)
    if 'pid' in c['cov']: m['pid']=m.description.str.split('-').str[0]
    y=c['label'](m); m=m[y.notna()].copy(); y=y[y.notna()]
    if c['src']=='matrix':
        ls=subprocess.run(['curl','-sS','-m','60',base(g)+'matrix/'],capture_output=True,text=True).stdout
        files=re.findall(r'href="(GSE[^"]+_series_matrix\.txt\.gz)"',ls)
        paths=['URL:'+base(g)+'matrix/'+f for f in files]
    else:
        paths=['URL:'+base(g)+'suppl/'+c['src']]
    BUF=[];IDS=[];mm=None
    for p in paths:
        url=p[4:]; sep=sniff_url(url); pr=stream(url)
        rdr=pd.read_csv(pr.stdout,sep=sep,comment='!' if c['src']=='matrix' else None,
                        skiprows=c.get('skip'),usecols=c.get('usecols'),index_col=0,chunksize=40000,low_memory=False,engine='c')
        mp=None; skip=False
        for ch in rdr:
            if c.get('idx'): ch=ch.set_index(c['idx'])
            if mp is None:
                if c['src']=='matrix': mp={col:i for col in ch.columns for i in m.index if m.at[i,'gsm']==str(col).strip('"')}
                elif c.get('mapfile'):
                    g2=json.load(open(c['mapfile'])); gi={m.at[i,'gsm']:i for i in m.index}
                    mp={col:gi[g2[str(col).strip('"')]] for col in ch.columns if str(col).strip('"') in g2 and g2[str(col).strip('"')] in gi}
                else: mp=colmap(list(ch.columns),m,c.get('colmap'))
                used=[i for i in m.index if i in set(mp.values())]
                inv={v:k for k,v in mp.items()}
                if mm is None:
                    mm=m.loc[used]; yy=y.loc[used]; cols=[inv[i] for i in used]
                else:
                    if not set(mm.index).issubset(set(used)): skip=True; break
                    cols=[inv[i] for i in mm.index]
            ch.index=ch.index.astype(str).str.strip('"').str.replace(r'_[A-Z]{2}\d+$','',regex=True)
            ch=ch[~ch.index.duplicated()]; ch=ch[ch.index.str.startswith('cg')]
            if not len(ch): continue
            V=ch[cols].apply(pd.to_numeric,errors='coerce').values.astype('float32')
            ok=np.isnan(V).mean(1)<=0.1; V=V[ok]; ids=ch.index[ok]
            if not len(V): continue
            rm=np.nanmean(V,1); ii=np.where(np.isnan(V)); V[ii]=rm[ii[0]]
            BUF.append(V); IDS.append(np.asarray(ids))
        pr.kill() if skip else pr.wait()
    V=np.concatenate(BUF); ids=np.concatenate(IDS); del BUF
    ismv=np.nanmax(V)>1.5 or np.nanmin(V)<-0.5
    def tob(a):   # float32 chunk -> beta float64
        a=a.astype('float64'); return 1/(1+2**(-a)) if ismv else a
    def tom(a):
        a=a.astype('float64')
        if ismv: return a
        b=np.clip(a,1e-3,1-1e-3); return np.log2(b/(1-b))
    # ---- cell composition (blood-like only) ----
    cells=None
    if BLOOD.search(c['tissue']):
        sel=np.isin(ids,list(REFCPG))
        bdf=pd.DataFrame(tob(V[sel]),index=ids[sel],columns=list(mm.gsm))
        best=None
        for pk,ref in REF.items():
            sub=bdf.loc[bdf.index.intersection(ref.index)]
            r=deconvolve(sub,ref)
            if r is not None and r.notna().all(axis=1).mean()>0.9:
                cov=len(ref.index.intersection(ids))/len(ref)
                if best is None or cov>best[0]: best=(cov,pk,r)
        if best: cells=best[2]; cellref=best[1]; cellcov=best[0]
        del bdf
    X=drop_collinear(design(mm,yy,c['cov'],c.get('fe',False)))
    ncov_known=X.shape[1]-2
    if cells is not None:
        cc=cells.copy(); cc.index=X.index
        cc=cc.loc[:,cc.std()>0.005]
        if cc.shape[1]>1: cc=cc.iloc[:,:-1]
        X=drop_collinear(pd.concat([X,cc.add_prefix('cell_')],axis=1))
    Xv=X.values.astype(float); H=Xv@np.linalg.pinv(Xv.T@Xv)@Xv.T
    var=V.var(1); top=np.argsort(-var)[:20000]
    Rm=tom(V[top]).T; Rm=Rm-H@Rm
    k=int(min(5,max(0,len(mm)//12))); npc=0
    if k>0 and len(mm)>X.shape[1]+k+3:
        Rz=(Rm-Rm.mean(0))/(Rm.std(0)+1e-9)
        U,S,_=np.linalg.svd(Rz,full_matrices=False)
        PC=U[:,:k]*S[:k]
        X=drop_collinear(pd.concat([X,pd.DataFrame(PC,index=X.index,columns=[f'PC{i+1}' for i in range(k)])],axis=1))
        npc=k
    del Rm
    Xv=X.values.astype(float); XtXi=np.linalg.pinv(Xv.T@Xv); dof=len(mm)-Xv.shape[1]
    yv=np.asarray(yy,float); m1=yv==1; m0=yv==0
    EFF=[];SE=[];DB=[]
    for a in range(0,len(ids),50000):
        Mc=tom(V[a:a+50000]); Bc=tob(V[a:a+50000])
        bh=XtXi@Xv.T@Mc.T; r=Mc.T-Xv@bh; s2=(r**2).sum(0)/dof
        EFF.append(bh[1]); SE.append(np.sqrt(s2*XtXi[1,1]))
        DB.append(Bc[:,m1].mean(1)-Bc[:,m0].mean(1))
        del Mc,Bc
    eff=np.concatenate(EFF); se=np.concatenate(SE); dbeta=np.concatenate(DB)
    t=eff/se; p=2*stats.t.sf(np.abs(t),dof); q=multipletests(p,method='fdr_bh')[1]
    del V
    res=dict(key=key,gse=g,sub=c['sub'],tissue=c['tissue'],n_exposed=int(yv.sum()),n_control=int((1-yv).sum()),
             n_cov_known=int(ncov_known),n_cell=int(0 if cells is None else X.filter(like='cell_').shape[1]),n_pc=npc,
             cell_ref=(cellref if cells is not None else None),cell_cov=(round(cellcov,3) if cells is not None else None),
             n_cpg=int(len(p)),fdr05=int((q<0.05).sum()),fdr05_db05=int(((q<0.05)&(np.abs(dbeta)>0.05)).sum()),
             lambda_gc=float(np.median(stats.chi2.ppf(1-np.clip(p,1e-300,1),1))/0.4549),
             max_abs_dbeta=float(np.nanmax(np.abs(dbeta))),
             ahrr_t=float(t[list(ids).index('cg05575921')]) if 'cg05575921' in set(ids) else None,
             ahrr_db=float(dbeta[list(ids).index('cg05575921')]) if 'cg05575921' in set(ids) else None)
    np.savez_compressed(f'res2/{key}.npz',p=p.astype('float32'),t=t.astype('float32'),eff=eff.astype('float32'),
                        se=se.astype('float32'),dbeta=dbeta.astype('float32'),ids=ids)
    if cells is not None: cells.to_csv(f'res2/{key}_cells.csv')
    mm.to_csv(f'res2/{key}_meta.csv',index=False)
    json.dump(res,open(f'res2/{key}.json','w')); print(json.dumps(res),flush=True)
    return res
if __name__=='__main__':
    for k in sys.argv[1:]:
        if os.path.exists(f'res2/{k}.json'): continue
        t0=time.time()
        try: analyse(k)
        except Exception as e: print(k,'ERROR',repr(e)[:300],flush=True)
        print(k,'time',round(time.time()-t0),flush=True)
