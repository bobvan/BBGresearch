#!/usr/bin/env python3
# Versioned 2026-10-07: folded PN511 delay profiles (FoB0 NANO1 spool copy + FoB1 run13 BBG0); input paths are those archives.
"""Folded PN511 delay profiles: average |correlation| over all fields of a capture, aligned on the field grid (step searched
over +-4 ppm for the dongle clock), and list the significant peaks relative to the strongest."""
import os,sys,json,glob,numpy as np
sys.path.insert(0,'/home/bob/git/BBGresearch-survey/tools'); import pn511_core as P
W=80   # +-80 samples = +-39 us
def load(p):
    b=np.fromfile(p,dtype=np.uint8); return ((b[0::2]-127.5)/127.5+1j*(b[1::2]-127.5)/127.5).astype(np.complex128)
def profile(x,R,lo,ch):
    pil=P.channel_edge(ch)+309440.559; off=lo-pil
    ref=P.reference(R,lo,pil,[(off-0.45*R,off+0.45*R)])
    m=np.abs(P.correlate(x,ref)); med=np.median(m); mad=np.median(np.abs(m-med))*1.4826
    best=None
    for ppm in np.arange(-4,4.01,0.25):
        step=P.FIELD_T*R*(1+ppm*1e-6)
        n=int((m.size-2*W-2)//step)
        # anchor: coarse fold phase by maximum of folded sum over one field
        L=int(step)
        f=np.zeros(L)
        for j in range(n): s=int(round(j*step)); f+=m[s:s+L]
        k0=int(np.argmax(f))
        prof=np.zeros(2*W+1)
        cnt=0
        for j in range(n+1):
            c=int(round(k0+j*step))
            if c-W<0 or c+W+1>m.size: continue
            prof+=m[c-W:c+W+1]; cnt+=1
        prof/=max(cnt,1)
        pk=prof.max()
        if best is None or pk>best[0]: best=(pk,ppm,prof,cnt)
    pk,ppm,prof,cnt=best
    sig=(prof-med)/(mad/np.sqrt(cnt)+1e-12)       # fold SNR in sigma of the folded floor
    imax=int(np.argmax(prof))
    peaks=[]
    for i in range(2,2*W-1):
        if prof[i]>=prof[i-1] and prof[i]>=prof[i+1] and prof[i]>=prof[i-2] and prof[i]>=prof[i+2] and sig[i]>=5:
            peaks.append((i-imax, round(20*np.log10((prof[i]-med)/(prof[imax]-med)),1), round(float(sig[i]),0)))
    return ppm,cnt,peaks
rows=[]
def run(tag,files):
    for p,R,lo,ch,t in files:
        try: ppm,cnt,peaks=profile(load(p),R,lo,ch)
        except Exception as e: print(tag,ch,'ERR',e); continue
        rel=[(int(a),float(b),float(c)) for a,b,c in peaks if b>=-25 and a!=0]
        print(f"{tag:22s} ch{ch} {t}  fields {cnt:3d} step {ppm:+.2f}ppm  peaks(offset samp, dB, sig): {rel}",flush=True)
        rows.append(dict(tag=tag,ch=ch,t=t,peaks=peaks))
# FoB0: MadHat NANO1 spool (indoor feed) 10-06
S='/home/bob/bbg-archive/madhat-spool-run13-window/var/lib/bbgld/spool/20261006/'
f0=[]
for j in sorted(glob.glob(S+'*NANO1*ch1[9].json')+glob.glob(S+'*NANO1*ch2[4].json')+glob.glob(S+'*NANO1*ch3[3].json')):
    d=json.load(open(j)); iq=S+os.path.basename(d['iq'])
    if os.path.exists(iq): f0.append((iq,d['rate_hz'],d['fc_hz'],int(''.join(c for c in d['label'] if c.isdigit())),os.path.basename(j)[9:15]))
run('FoB0 NANO1 indoor',f0)
# FoB1: run13 BBG0 10-06 full-raw cycles
A='/home/bob/survey_night_archive/newhat/run13/BBG0/'
f1=[]
for l in open(A+'scan.jsonl'):
    r=json.loads(l)
    if r.get('kind')=='cap' and r.get('raw') and r['label'] in ('ATSC ch19','ATSC ch24','ATSC ch33'):
        import datetime as dt
        f1.append((A+r['raw'],r['rate_hz'],r['fc_hz'],int(r['label'][7:]),dt.datetime.fromtimestamp(r['t'],dt.timezone.utc).strftime('%H%M%S')))
run('FoB1 BBG0 run13',f1)
json.dump(rows,open('echo_profile.json','w'))
