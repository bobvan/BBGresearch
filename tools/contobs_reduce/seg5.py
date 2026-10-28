import sys,numpy as np,time
exec(open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'cmc5.py')).read().split('res={}')[0])
m,S=load(sys.argv[1])
for s in S:
    k,rate=gate(s['t'],s['r']); t=s['t'][k]; r=s['r'][k]; r=r-np.polyval(np.polyfit(t-t[0],r,1),t-t[0])
    _,b=blocks(t,r,1.0)
    print(time.strftime('%H:%M:%S',time.gmtime(s['t'][0])), f"{s['t'][-1]-s['t'][0]:4.0f}s rate {rate*1e9:+7.2f} ppb  1s-sd {b.std()*1e9:7.1f} ns  maxdev {np.abs(b).max()*1e9:7.0f}  kept {k.mean()*100:5.1f}%  slips {s['slip']:3d} fade {s['fade']:6.1f}")
