"""Common-view ADEV/TDEV between two BBG clocks from bbgnd's pn511 cache (2026-10-11, the lead). Per channel: D = y_NewHat - y_MadHat per 240 s slot, station drift removed with the UNALIASED rate times the start-time difference, unwrapped slot to slot, then gap-aware overlapping ADEV and m-averaged TDEV. Rates and span are hard-coded for the first run; see docs/measurements/2026-10-11-fob0-fob1-common-view-deviations.md."""
import csv,statistics as S,math,json,time
H=15625.0; wrap=lambda x:(x+H/2)%H-H/2
C="/home/bob/.cache/bbgnd/"
import sys,calendar,os
# PLACEMENT=ep0 in the environment re-places post-2026-10-11 sessions with the OLD single-fit eps (see load()).
PLACEMENT=os.environ.get("PLACEMENT","used")
# span: argv ISO times (UTC); the default is the published run, 10-08 20:48Z -> 10-10 16:15Z.  It was hard-coded, and the
# hard-code is what let the page mislabel its span as ending 10-11 01:55Z (2026-10-11).  Rates below are per this span.
_iso=lambda s: float(calendar.timegm(time.strptime(s,"%Y-%m-%dT%H:%M:%SZ")))
T0=_iso(sys.argv[1]) if len(sys.argv)>1 else 1791492480.0
T1=_iso(sys.argv[2]) if len(sys.argv)>2 else 1791648900.0
print("span", time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(T0)), "->", time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(T1)), f"({(T1-T0)/3600:.1f} h)")
RATE={"19":92.85,"24":None,"33":22.82}
def load(site):
    d={}
    for r in csv.DictReader(open(C+f"{site}-obs-rtcm.csv")):
        if r["detected"]!="1" or r["epoch_ok"]!="1": continue
        t=float(r["t_session_start"])
        if T0<=t<T1:
            y=float(r["y_ns"])
            if PLACEMENT=="ep0":
                # From deploy/2026-10-11c (12:23:40Z 10-11) eps_ppb is a causal 15-session mean, so the identity below no
                # longer holds; refuse rather than return a plausible wrong series (take eps_a/eps_b from pn511-pilot-v2).
                if t>=1791721420.0: sys.exit("PLACEMENT=ep0 is invalid after 2026-10-11T12:23:40Z (smoothed eps_ppb); end the span before it")
                # ...and BEFORE the ep0/ep1-mean deploy (pilot-v2 from 02:28:00Z 10-11), eps_used IS eps_a, so the right
                # adjustment is ZERO and the formula below would add (eps_a - eps_b)*dt. The DEFAULT span lies wholly before
                # it, so without this check a bare `PLACEMENT=ep0 cvdev.py` returned a plausible wrong series (the lead's
                # review, 2026-10-29). The valid window is [02:28:00Z, 12:23:40Z) 10-11.
                if t<1791685680.0: sys.exit("PLACEMENT=ep0 is invalid before 2026-10-11T02:28:00Z (eps_used was eps_a then); start the span at or after it")
                # Sign checked 2026-10-29 through bbgad_pn511.station_phase itself: dy = (eps_a - eps_used)*dt to 0.0001 ns.
                # PAIRED counterfactual (Caleb, 2026-10-11): undo the ep0/ep1-mean placement on the SAME observations, so a
                # before/after comparison carries no night-to-night confound.  y depends on eps through (sU+idx-sA)/fse, so
                # y_ep0 - y_used = (eps_a - eps_used)*dt with eps_a = 2*eps_used - eps_b (verified against pilot-v2 eps_a_ppb
                # to 0.001 ppb on NewHat's 420 rows); dt = segment offset from ep0 plus half the folded fields (idx_mid not
                # logged; within a few %).  ppb x s = ns.  Valid only after the ep0/ep1-mean deploy (pilot-v2 from 02:28Z 10-11).
                dt=(float(r["sU"])-float(r["sA"]))/2048000.0+float(r["fields"])*0.0241972/2
                y+=(float(r["eps_ppb"])-float(r["eps_b_ppb"]))*dt
            d[(int(r["slot240"]),r["channel"])]=(t,y)
    return d
N,M=load("NewHat"),load("MadHat")
series={}
for ch in ("19","33"):
    slots=sorted(s for s,c in N if c==ch and (s,c) in M); r=RATE[ch]
    u={};p=None;bigstep=0
    for s in slots:
        x=wrap(N[(s,ch)][1]-M[(s,ch)][1]-r*(N[(s,ch)][0]-M[(s,ch)][0]))
        if p is not None:
            st=wrap(x-p); bigstep+=abs(st)>H/4; x=p+st
        u[s]=x;p=x
    series[ch]=u; print("ch",ch,"n",len(u),"unwrap steps > cell/4:",bigstep)
s0=min(min(v) for v in series.values()); s1=max(max(v) for v in series.values())
grid=list(range(s0,s1+1))
def arr(d): 
    m=S.mean(d.values()); return [d.get(s,None) for s in grid]
X={ch:arr(series[ch]) for ch in series}
# channel average: mean of the two after removing each channel's own mean
mu={ch:S.mean(series[ch].values()) for ch in series}
X["avg"]=[(X["19"][i]-mu["19"]+X["33"][i]-mu["33"])/2 if X["19"][i] is not None and X["33"][i] is not None else None for i in range(len(grid))]
tau0=240.0
def adev_tdev(x,m):
    # overlapping, gap-aware on phase x (ns): second difference over m
    d=[x[i+2*m]-2*x[i+m]+x[i] for i in range(len(x)-2*m) if None not in (x[i],x[i+m],x[i+2*m])]
    if len(d)<8: return None
    tau=m*tau0; avar=S.mean(v*v for v in d)/(2*tau*tau)
    # TDEV via MVAR needs averages; approximate with averaged phases over m (gap-aware)
    avg=[]
    for i in range(len(x)-m+1):
        w=x[i:i+m]
        avg.append(None if None in w else sum(w)/m)
    dd=[avg[i+2*m]-2*avg[i+m]+avg[i] for i in range(len(avg)-2*m) if None not in (avg[i],avg[i+m],avg[i+2*m])]
    tdev=math.sqrt(S.mean(v*v for v in dd)/6) if len(dd)>=8 else None
    return tau, math.sqrt(avar)*1e-9, tdev, len(d)
res={}
for k,x in X.items():
    rows=[]
    m=1
    while True:
        o=adev_tdev(x,m)
        if o is None: break
        rows.append(o); m=max(m+1,int(m*1.6))
    res[k]=rows
    print(k, " ".join("%gs:ADEV %.2e TDEV %.1fns(n%d)"%(t,a,(td or float('nan')),n) for t,a,td,n in rows))
json.dump({"res":res,"grid0":s0,"series":{k:[(s*240.0,v) for s,v in series[k].items()] for k in series}},open("dev.json","w"))
