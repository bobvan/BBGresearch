import numpy as np,sys,subprocess
d=lambda s: subprocess.check_output(['date','-u','-d',s,'+%s']).decode().strip()
sys.argv=['x','r5_MadHat','ep5',d('2026-10-12 03:37'),d('2026-10-12 12:00')]
_p=__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'ppsedge.py'); __file__=_p; exec(open(_p).read().split("nb=2000;")[0])
w=0.025; offs=np.arange(-40,40.01,0.25)
def jump(ph,rr,o):
    # fields just after an edge at phase o (and at o+0.5, sign-flipped) minus fields just before; wander cancels at <25 ms
    out=[]
    for e,sg in ((o,1),(o+0.5,-1)):
        x=((ph-e+0.5)%1.0)-0.5          # signed distance from edge, in s
        a=rr[(x>0)&(x<w)]; b=rr[(x<0)&(x>-w)]; out.append(sg*(a.mean()-b.mean()))
    return np.mean(out)
for nm,k in (('all',np.ones(g.size,bool)),('1st half',g<np.median(g)),('2nd half',g>=np.median(g))):
    s=np.array([jump(phase[k],r[k],o/1e3) for o in offs]); i=np.argmax(np.abs(s))
    # bootstrap-free se: the jump estimator's noise from the high-offset region (|o| in 30..40 ms, no edge in window)
    far=np.abs(offs)>=30; nse=np.std(s[far])
    hm=np.where(np.abs(s)>=abs(s[i])/2)[0]
    print(f"{nm:8s}: peak local jump {s[i]*1e9:+.2f} ns at {offs[i]:+.2f} ms (no-edge sd {nse*1e9:.2f}); half-max span {offs[hm[0]]:+.1f}..{offs[hm[-1]]:+.1f} ms; jump at 0/+6.4 ms {s[np.argmin(abs(offs))]*1e9:+.2f}/{s[np.argmin(abs(offs-6.43))]*1e9:+.2f}, at -6.4 {s[np.argmin(abs(offs+6.43))]*1e9:+.2f}")
