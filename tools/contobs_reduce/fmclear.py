import numpy as np
fc=32000.; N=31250/8  # ticks per period, 8 ns
P=np.array([5440.,21440.,32000-5440.,32000-21440.])  # pilot offsets mod 32k, both sideband signs
def fm(adj): return fc*((N/(1+adj))%1)
def clear(adj,Mmax):
    f=fm(adj); d=[]
    for M in range(-Mmax,Mmax+1):
        x=(M*f)%fc
        dd=np.abs(((x-P)+fc/2)%fc-fc/2).min(); d.append(dd)
    return min(d)
for Mmax in (6,8):
  print("Mmax",Mmax)
  for a in np.arange(-40,41,1.0):
    print(f"{a:+5.0f} ppm f_m={fm(a*1e-6):7.0f} Hz clear={clear(a*1e-6,Mmax):6.0f} Hz")
