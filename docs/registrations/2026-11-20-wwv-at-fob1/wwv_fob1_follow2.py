#!/usr/bin/env python3
"""Pull finished FoB1 WWV pieces from NewHat's RAM to gt and remove them from the host (Survey, 2026-11-19; v2 2026-11-20: three-digit piece numbers, cap2.log).  Runs on gt.
A piece is finished when its .json exists.  For each: rsync --bwlimit=2000 the .u8 and .json to DEST; check the local .u8
size equals 2 x n_samples from the sidecar; fsync; only then delete the two files on the host, by literal path, after the
basename has matched PIECE_RE.  Nothing else on the host is touched.  FAILED sidecars and the log are pulled, never deleted.
usage: wwv_fob1_follow.py HOST DEST --until HH:MM (UTC today) [--delete]"""
import sys, os, re, json, time, subprocess, datetime
if len(sys.argv) < 5 or sys.argv[3] != "--until": print(__doc__); sys.exit(0)
host, dest, until = sys.argv[1], sys.argv[2], sys.argv[4]; delete = "--delete" in sys.argv
HOSTDIR = "/dev/shm/wwv_fob1"; PIECE_RE = re.compile(r"^[A-Za-z0-9]+_[0-9]{8}T[0-9]{6}Z_p[0-9]{2,3}$")
if dest.startswith("/exp") and subprocess.run(["mountpoint", "-q", "/exp"]).returncode != 0: sys.exit("/exp is not mounted; refusing")
os.makedirs(dest, exist_ok=True); now = datetime.datetime.now(datetime.timezone.utc)
h, m = until.split(":"); t_end = now.replace(hour=int(h), minute=int(m), second=0, microsecond=0).timestamp(); done = set()
def say(s): print(time.strftime("%FT%TZ", time.gmtime()), s, flush=True)
while True:
    ls = subprocess.run(["ssh", "-n", host, f"ls {HOSTDIR} 2>/dev/null"], capture_output=True, text=True).stdout.split()
    for f in sorted(x for x in ls if x.endswith(".json") and not x.endswith(".FAILED.json")):
        base = f[:-5]
        if base in done or not PIECE_RE.match(base): continue
        rs = subprocess.run(["rsync", "-a", "--bwlimit=2000", "--partial", f"{host}:{HOSTDIR}/{base}.u8", f"{host}:{HOSTDIR}/{base}.json", dest + "/"])
        if rs.returncode != 0: say(f"rsync of {base} failed (rc {rs.returncode}); will retry"); continue
        side = json.load(open(f"{dest}/{base}.json")); want = 2 * int(side["n_samples"]); got = os.path.getsize(f"{dest}/{base}.u8")
        if got != want: say(f"{base}: local size {got} != {want}; NOT deleting, will retry"); continue
        for e in (".u8", ".json"):
            fd = os.open(f"{dest}/{base}{e}", os.O_RDONLY); os.fsync(fd); os.close(fd)
        if delete:
            for e in (".u8", ".json"): subprocess.run(["ssh", "-n", host, "rm", "-f", "--", f"{HOSTDIR}/{base}{e}"], check=False)
        done.add(base); say(f"{base}: pulled ({got/1e6:.1f} MB){', removed from host' if delete else ''}")
    subprocess.run(["rsync", "-a", "--bwlimit=2000", f"{host}:{HOSTDIR}/cap2.log", f"{host}:{HOSTDIR}/*.FAILED.json", dest + "/"], stderr=subprocess.DEVNULL)
    if time.time() > t_end: break
    time.sleep(15)
say(f"done; {len(done)} piece(s)")
