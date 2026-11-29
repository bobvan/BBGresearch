#!/usr/bin/env python3
"""Part 2 NOAA (REGISTRATION ce3442c8): run the FROZEN tools/noaapauses.py (sha 490331ca, verified at run time) on the vertical-
dipole 90-min record. I/O-only wrapper: noaapauses.stream() reads 'HOST:PATH' over ssh; the record is already on gt, so this
reads the local file with the identical chunking and mixing, then calls the frozen block_metrics() and judge() unchanged.
usage: part2_noaa_local.py FILE.u8 OUT.json"""
import sys, json, hashlib, importlib.util
import numpy as np
TOOL = "/home/bob/git/BBGresearch-survey/tools/noaapauses.py"
h = hashlib.sha256(open(TOOL, "rb").read()).hexdigest()
assert h.startswith("490331ca"), h
spec = importlib.util.spec_from_file_location("noaapauses", TOOL); N = importlib.util.module_from_spec(spec); spec.loader.exec_module(N)


def stream_local(path, fs=240000.0, fc=162.475e6, ch=162.425e6, chunk_s=10.0):
    n = int(fs * chunk_s); off = ch - fc
    cfs, auds, fps = [], [], []; t0 = 0; carry = np.zeros(0, np.complex64); blk = int(round(N.BLK_S * fs / N.DEC))
    with open(path, "rb") as fh:
        while True:
            b = fh.read(2 * n)
            if not b: break
            u = np.frombuffer(b, np.uint8).astype(np.float32); x = ((u[0::2] - 127.5) + 1j * (u[1::2] - 127.5)) / 127.5
            t = (t0 + np.arange(len(x))) / fs; t0 += len(x)
            y = x * np.exp(-2j * np.pi * off * t); m = (len(y) // N.DEC) * N.DEC
            z = np.concatenate([carry, y[:m].reshape(-1, N.DEC).mean(axis=1).astype(np.complex64)])
            k = (len(z) // blk) * blk; carry = z[k:]
            c, a, f = N.block_metrics(z[:k], fs / N.DEC); cfs.append(c); auds.append(a); fps.append(f)
    return np.concatenate(cfs), np.concatenate(auds), np.concatenate(fps)


if __name__ == "__main__":
    cf, aud, fpk = stream_local(sys.argv[1])
    res = N.judge(cf, aud, fpk); res["frozen_tool_sha256"] = h; res["wrapper"] = "part2_noaa_local.py (I/O only)"
    json.dump(res, open(sys.argv[2], "w"), indent=1); print(json.dumps(res, indent=1))
