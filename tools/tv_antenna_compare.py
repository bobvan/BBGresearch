import json,glob,sys,numpy as np
D='/home/bob/survey_tv_antenna/'
B=json.load(open(sorted(glob.glob(D+'tv-baseline-'+(sys.argv[2] if len(sys.argv)>2 else 'before')+'-*.json'))[-1]))
A=json.load(open(sorted(glob.glob(D+'tv-baseline-'+(sys.argv[1] if len(sys.argv)>1 else 'after-outdoor')+'-*.json'))[-1]))
print('after:', A['tag'], A['conditions_used']['attenuate'], A['conditions_used']['rbw'])
def st(R,key,ch):
    x=np.array([s[key].get(str(ch), np.nan) for s in R['sweeps']],float); x=x[~np.isnan(x)]
    return np.median(x),(x.std(ddof=1) if x.size>1 else 0.0)
print('%-9s %8s %8s %7s %6s' % ('channel','before','after','delta','noise'))
for key,chs in (('uhf',range(14,37)),('vhf',range(7,14))):
    for ch in chs:
        b,sb=st(B,key,ch); a,sa=st(A,key,ch)
        flag = '  floor-limited before' if b < -106 else ''
        print('%s ch%-3d %8.1f %8.1f %+7.1f %6.1f%s' % (key,ch,b,a,a-b,(sb*sb+sa*sa)**0.5,flag))
for ch in (19,22,24,25,33,34,35):
    b,_=st(B,'pilot_peak_dbm_rbw3k',ch); a,_=st(A,'pilot_peak_dbm_rbw3k',ch); print('pilot ch%d: %.1f -> %.1f (%+.1f)' % (ch,b,a,a-b))
fb=np.median([s['fm_mean_dbm'] for s in B['sweeps']]); fa=np.median([s['fm_mean_dbm'] for s in A['sweeps']]); print('FM band mean: %.1f -> %.1f (%+.1f)' % (fb,fa,fa-fb))
