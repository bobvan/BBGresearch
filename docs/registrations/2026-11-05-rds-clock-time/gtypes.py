# DIAGNOSTIC (post hoc, unregistered): RDS group-type census per station, to check the CT decoder is not missing 4A groups.
import sys, json, collections, numpy as np
sys.path.insert(0, ".")
import rdsct as R
cap, stations = sys.argv[1], [float(s) for s in sys.argv[2].split(",")]
side = json.load(open(cap[:-3] + ".json")); fs = float(side["rate_hz"]); fc = float(side["freq_hz"])
raw = np.fromfile(cap, np.uint8)
iq = ((raw[0::2].astype(np.float32) - 127.5) + 1j * (raw[1::2].astype(np.float32) - 127.5)) / 127.5; del raw
out = {}
for f in stations:
    mpx = R.station_mpx(iq, fs, f * 1e6 - fc); fs2 = fs / 10
    phi, fp, _ = R.pilot_phase(mpx, fs2)
    bits, c, Tb, q = R.rds_bits(mpx, fs2, phi, fp)
    gs = R.groups_from_bits(bits)
    ty = collections.Counter(f"{(b[1]>>12)&15}{'AB'[(b[1]>>11)&1]}" for _, b in gs)
    pis = collections.Counter(f"{b[0]:04X}" for _, b in gs)
    # PS name from 0A/0B groups (segment address = B & 3, chars in D)
    ps = [" "] * 8
    for _, b in gs:
        if (b[1] >> 12) & 15 == 0:
            a = b[1] & 3; ps[2*a] = chr((b[3] >> 8) & 0x7F) or " "; ps[2*a+1] = chr(b[3] & 0x7F) or " "
    out[f] = dict(n=len(gs), types=dict(ty.most_common()), pi=dict(pis.most_common(3)), ps="".join(ps), pilot_hz=fp, bitq=q)
    print(f"{f:6.1f}  n {len(gs):5d}  PI {dict(pis.most_common(2))}  PS '{''.join(ps)}'  types {dict(ty.most_common())}", flush=True)
json.dump(out, open(f"gtypes_{fc/1e6:.1f}.json", "w"), indent=1)
