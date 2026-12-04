import sys, numpy as np
A,B=sys.argv[1],sys.argv[2]; F=[];R=[]
for T in (4000000,10000000,16000000,22000000,28000000):
    a=np.load("/tmp/caleb-wb/corner/%s_%d.npy"%(A,T)); b=np.load("/tmp/caleb-wb/corner/%s_%d.npy"%(B,T)); assert np.allclose(a[:,0],b[:,0]); F+=list(a[:,0]); R+=list(a[:,1]-b[:,1])
F=np.array(F);R=np.array(R); print("ratio %s/%s, median per band:"%(A,B))
for lo,hi in ((0.7,2),(2,4),(4,6),(6,8),(8,10),(10,14),(14,20),(20,32)):
    m=(F>=lo*1e6)&(F<hi*1e6); r=np.median(R[m]); fm=np.median(F[m]); p=10**(r/10); fc=fm*np.sqrt(1/p-1) if p<1 else float("nan")
    print("  %4.1f-%2d MHz: %+6.2f dB (n=%d, sd %.2f)  implied corner %.1f MHz"%(lo,hi,r,m.sum(),R[m].std(),fc/1e6))
best=(1e9,0,0)
for fc in np.arange(2e6,30e6,0.05e6):
    mdl=10*np.log10(F**2/(F**2+fc**2)); g=np.median(R-mdl); e=np.median(np.abs(R-mdl-g))
    if e<best[0]: best=(e,fc,g)
print("fit: fc %.2f MHz, offset %+.2f dB, median abs residual %.2f dB -> C = %.1f pF at 1030 ohm"%(best[1]/1e6,best[2],best[0],1e12/(2*np.pi*1030*best[1])))
m=F<10e6; best=(1e9,0)
for fc in np.arange(2e6,30e6,0.05e6):
    e=np.median(np.abs(R[m]-10*np.log10(F[m]**2/(F[m]**2+fc**2))))
    if e<best[0]: best=(e,fc)
print("fit below 10 MHz only, no offset: fc %.2f MHz (residual %.2f dB) -> C = %.1f pF"%(best[1]/1e6,best[0],1e12/(2*np.pi*1030*best[1])))
