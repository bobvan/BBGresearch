import numpy as np, sys
rows=[]
for l in open("extint-20261010T031626Z.csv"):
    if l.startswith("#"): continue
    p=l.rstrip("\n").split(",")
    try: tu=float(p[0]); ph=float(p[1]); wn=int(p[12]); tow=int(p[13]); lat=float(p[9])
    except: continue
    if tu>1791652000: rows.append((wn*604800+tow/1000.0, ph*1e-9, lat))
a=np.array(rows); a=a[np.argsort(a[:,0])]
gt=a[:,0]; x=a[:,1]; lat=a[:,2]
# de-duplicate edge times (keep first)
u,idx=np.unique(np.round(gt).astype(np.int64),return_index=True); gt=u.astype(float); x=x[idx]; lat=lat[idx]
s=(gt-gt[0]).astype(int); g=np.full(s.max()+1,np.nan); g[s]=x
print("edges %d over %.2f h; missing %d; late-regime fraction %.2f"%(len(x),(gt[-1]-gt[0])/3600,int(np.isnan(g).sum()),np.mean(lat>500)))
d2=np.diff(g,2); ok=~np.isnan(d2)
r=np.median(np.abs(d2[ok]-np.median(d2[ok])))*1.4826
print("2nd diff by EDGE time: robust sd %.1f ns, |d2|>200ns: %d"%(r*1e9,int(np.sum(np.abs(d2[ok])>200e-9))))
bad=np.where(np.abs(np.nan_to_num(d2))>200e-9)[0]
for b in bad: g[b+1]=np.nan
m=~np.isnan(g); tt=np.arange(len(g))[m]; xx=g[m]
lin=np.polyfit(tt,xx,1); q=np.polyfit(tt,xx,2)
print("mean frequency offset %+.1f ppb; linear drift %+.2f ppb/h"%(lin[0]*1e9, 2*q[0]*1e9*3600))
def oadev(ph,m):
    d=ph[2*m:]-2*ph[m:-m]+ph[:-2*m]; d=d[~np.isnan(d)]
    return (np.sqrt(np.mean(d**2)/(2*m*m)), len(d)) if len(d)>20 else (np.nan,len(d))
def tdev(ph,m):
    k=len(ph)//m; xb=np.array([np.nanmean(ph[i*m:(i+1)*m]) if np.any(~np.isnan(ph[i*m:(i+1)*m])) else np.nan for i in range(k)])
    d=xb[2:]-2*xb[1:-1]+xb[:-2]; d=d[~np.isnan(d)]
    return np.sqrt(np.mean(d**2)/6) if len(d)>5 else np.nan
print("  tau(s)      ADEV        TDEV(ns)")
for mm in (1,2,4,10,30,100,300,1000,3000,10000):
    ad,n=oadev(g,mm); print("  %6d   %.2e (n%6d)   %8.1f"%(mm,ad,n,tdev(g,mm)*1e9))
