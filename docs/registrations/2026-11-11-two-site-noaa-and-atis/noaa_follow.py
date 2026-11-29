#!/usr/bin/env python3
"""Follow 10-min NOAA pieces in a capture host's RAM (/dev/shm/cv_noaa) and reduce each through the FROZEN noaapauses
block_metrics (tools/noaapauses.py, 490331ca), with the same chunking and mixing as its stream(). Saves per-50-ms-block arrays
(cf, audio, frequency) for KZZ81 162.425 and KWO39 162.550, keeps the FIRST piece's raw on gt as the sample, and deletes each
reduced piece from the host (literal paths, pattern-checked, after the arrays are written and flushed).
Transfer is rsync --bwlimit=2000 (the NewHat rule).
usage: noaa_follow.py HOST LABEL STATE_DIR --until 2026-11-12T02:05:00Z [--delete]"""
import sys, os, re, json, time, subprocess, hashlib, importlib.util
import numpy as np
TOOL = "/home/bob/git/BBGresearch-survey/tools/noaapauses.py"
assert hashlib.sha256(open(TOOL, "rb").read()).hexdigest().startswith("490331ca")
spec = importlib.util.spec_from_file_location("noaapauses", TOOL); N = importlib.util.module_from_spec(spec); spec.loader.exec_module(N)
HOSTDIR = "/dev/shm/cv_noaa"
PIECE_RE = re.compile(r"^[A-Za-z0-9]+_noaa_[0-9]{8}T[0-9]{6}Z_p[0-9]{2}$")
CHANNELS = (162.425e6, 162.550e6)


def reduce_local(path, fs=240000.0, fc=162.475e6, chunk_s=10.0):
    out = {}
    for ch in CHANNELS:
        n = int(fs * chunk_s); off = ch - fc; cfs, auds, fps = [], [], []; t0 = 0; carry = np.zeros(0, np.complex64)
        blk = int(round(N.BLK_S * fs / N.DEC))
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
        out[f"{ch/1e6:.3f}"] = (np.concatenate(cfs), np.concatenate(auds), np.concatenate(fps))
    return out


def safe_delete(host, base):
    if not PIECE_RE.match(base): raise SystemExit(f"refusing delete of {base!r}")
    for ext in (".u8", ".json", ".stderr"):
        subprocess.run(["ssh", "-n", host, "rm", "-f", "--", f"{HOSTDIR}/{base}{ext}"], check=False)


def main():
    a = sys.argv[1:]; host, label, sd = a[0], a[1], a[2]
    until = time.mktime(time.strptime(a[a.index("--until") + 1], "%Y-%m-%dT%H:%M:%SZ")) - time.timezone
    delete = "--delete" in a
    os.makedirs(os.path.join(sd, "blocks"), exist_ok=True); os.makedirs(os.path.join(sd, "sample"), exist_ok=True)
    tmp = os.path.join(sd, "tmp"); os.makedirs(tmp, exist_ok=True)
    done_p = os.path.join(sd, "done.json"); done = set(json.load(open(done_p))) if os.path.exists(done_p) else set()
    while True:
        ls = subprocess.run(["ssh", "-n", host, f"ls {HOSTDIR} 2>/dev/null"], capture_output=True, text=True).stdout.split()
        ready = sorted({f[:-5] for f in ls if f.endswith(".json") and f.startswith(label + "_noaa_")})   # .json = piece complete
        for base in ready:
            if base in done or not PIECE_RE.match(base): continue
            subprocess.run(["rsync", "-a", "--bwlimit=2000", "--partial", f"{host}:{HOSTDIR}/{base}.u8", f"{host}:{HOSTDIR}/{base}.json",
                            f"{host}:{HOSTDIR}/{base}.stderr", tmp + "/"], check=True)
            lp = os.path.join(tmp, base + ".u8")
            red = reduce_local(lp)
            np.savez(os.path.join(sd, "blocks", base + ".npz"), **{f"{k}_{n}": v for k, (c, au, fr) in red.items()
                                                                    for n, v in (("cf", c), ("audio", au), ("freq", fr))})
            os.rename(os.path.join(tmp, base + ".json"), os.path.join(sd, "blocks", base + ".json"))
            if not done:                                       # first piece: keep the raw sample on gt
                os.rename(lp, os.path.join(sd, "sample", base + ".u8"))
            else:
                os.remove(lp)
            done.add(base)
            with open(done_p + ".tmp", "w") as fh: json.dump(sorted(done), fh); fh.flush(); os.fsync(fh.fileno())
            os.replace(done_p + ".tmp", done_p)
            if delete: safe_delete(host, base)
        if time.time() > until and not [b for b in ready if b not in done]: break
        time.sleep(60)


if __name__ == "__main__":
    main()
