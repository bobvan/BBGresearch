#!/usr/bin/env python3
"""bbgnd -- the BBG network daemon, PROTOTYPE (runs on gt beside bbgnd_caster).
Vocabulary (Bob, 2026-10-06; GLOSSARY *SigClock*): each signal watched is a SigClock; bbgnd's estimate of it is its SigNetCorr.

Two things today, both shown on a web page like bbgld's (http://gt:8788/):
  * CLOCKS it has heard from: every mount in the caster's sourcetable is pulled and its 1313 heartbeat decoded (who,
    when, how late, executive phase, code version, EXTINT age, arm count).  Read-only subscriber, like any peer.
  * SIGNALS it is watching: each clock's per-session PN511 log is fetched, run through the transmitter filter
    (bbgnd_txfilter.TxFilter, every site updating) and summarised per transmitter (rate, phase uncertainty) and per
    site (last seen, detections in the last hour, last fold peak).
⚠ PROTOTYPE DATA PATH: the logs are PULLED BY SSH from gt.  That breaks the design rule that every connection is initiated
by the BBG clock (inter-clock-exchange §8) and it is acceptable only while offline-first.  The production path is the
clock pushing an observation payload to a bbgnd-only upload mount (exchange §9), which is not built.

    bbgnd.py --caster 127.0.0.1:2113 --port 8788 --obs MadHat=MadHat:/var/lib/bbgld/pn511-obs.csv,/var/lib/bbgld/pn511-obs-v2.csv,/var/lib/bbgld/pn511-obs-v3.csv \\
             --obs NewHat=NewHat:... --site MadHat=FoB0 --site NewHat=FoB1 --ref NewHat
"""
import argparse, csv, json, os, socket, subprocess, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rtcm1313 as R
import bbgnd_txfilter as T

VERSION = "2026-10-06"
GPS_EPOCH_UNIX, GPS_UTC = 315964800, 18
LOCK = threading.Lock()
STATE = {"t": None, "version": VERSION, "code": None, "clocks": {}, "signals": [], "sites": {}, "notes": [], "last_solve": None}
DEFAULT_RATE = {19: -92.46, 24: -78.93, 33: -22.85}          # station rates, ppb, measured 2026-10-06 (fallback prior)


# ------------------------------------------------------------------ clocks: heartbeats through the caster
def sourcetable(caster):
    h, p = caster.split(":")
    with socket.create_connection((h, int(p)), timeout=10) as s:
        s.sendall(b"GET / HTTP/1.0\r\nUser-Agent: NTRIP bbgnd/" + VERSION.encode() + b"\r\n\r\n")
        buf = b""
        while True:
            d = s.recv(4096)
            if not d: break
            buf += d
            if b"ENDSOURCETABLE" in buf: break
    return [ln.split(";")[1] for ln in buf.decode(errors="replace").splitlines() if ln.startswith("STR;")]


def puller(caster, mount):
    while True:
        try:
            h, p = caster.split(":"); s = socket.create_connection((h, int(p)), timeout=30)
            s.sendall(f"GET /{mount} HTTP/1.0\r\nUser-Agent: NTRIP bbgnd/{VERSION}\r\n\r\n".encode())
            head = s.recv(64)
            if not head.startswith(b"ICY 200") and not head.startswith(b"HTTP/1.1 200"):
                raise ConnectionError(f"no live /{mount}")
            buf = head.split(b"\r\n\r\n", 1)[1] if b"\r\n\r\n" in head else b""
            s.settimeout(45)
            while True:
                d = s.recv(4096)
                if not d: raise ConnectionError("caster closed the stream")
                t_rx = time.time(); buf += d
                frames, used = R.parse_frames(buf); buf = buf[used:]
                for pl in frames:
                    if R.msg_number(pl) != R.MSG: continue
                    hb = R.hb_decode(pl)
                    if not hb: continue
                    lat = t_rx - (hb["gps_ns"] / 1e9 + GPS_EPOCH_UNIX - GPS_UTC)
                    with LOCK:
                        STATE["clocks"][mount] = {"name": hb["reporter"] or mount, "mount": mount, "last_rx": t_rx, "latency_ms": lat * 1e3,
                                                  "phase": hb["phase"], "code": hb["code"], "extint_age_s": hb.get("extint_age_s"),
                                                  "arms": hb.get("arms"), "error": None}
        except Exception as e:
            with LOCK:
                c = STATE["clocks"].setdefault(mount, {"name": mount, "mount": mount, "last_rx": None})
                c["error"] = f"{type(e).__name__}: {e}"
            time.sleep(10)


def watcher(caster):
    started = set()
    while True:
        try:
            for m in sourcetable(caster):
                if m not in started:
                    started.add(m); threading.Thread(target=puller, args=(caster, m), daemon=True).start()
        except Exception as e:
            note(f"sourcetable: {type(e).__name__}: {e}")
        time.sleep(60)


def note(msg):
    with LOCK:
        STATE["notes"] = (STATE["notes"] + [f"{time.strftime('%H:%M:%SZ', time.gmtime())} {msg}"])[-8:]


# ------------------------------------------------------------------ signals: per-session observation logs -> the filter
def fetch(name, spec, cache):
    """spec 'host:path1,path2' -> local copies.  Returns the list of local files that exist."""
    host, paths = spec.split(":", 1); out = []
    plist = paths.split(",")
    for i, p in enumerate(plist):
        dst = os.path.join(cache, f"{name}-{os.path.basename(p)}")
        if i < len(plist) - 1 and os.path.exists(dst):   # only the LAST path is live; older logs no longer change -- fetch once
            out.append(dst); continue
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", host, "cat", p], capture_output=True, timeout=60)
        if r.returncode == 0 and r.stdout:
            tmp = dst + ".tmp"; open(tmp, "wb").write(r.stdout); os.replace(tmp, dst)
        if os.path.exists(dst): out.append(dst)
    return out


def site_stats(files, now):
    """Per channel: last seen, detections and sessions in the last hour, last fold peak, median logged station rate."""
    rows = []
    for f in files:
        rows += list(csv.DictReader(open(f)))
    st = {}
    for r in rows:
        try:
            ch = int(r["channel"]); t = float(r["t_session_start"])
        except (KeyError, ValueError):
            continue
        d = st.setdefault(ch, {"last": None, "n_hour": 0, "det_hour": 0, "peak": None, "rates": []})
        if t > now - 3600:
            d["n_hour"] += 1; d["det_hour"] += r.get("detected") == "1"
        if d["last"] is None or t > d["last"]:
            d["last"] = t; d["peak"] = float(r["peak"]) if r.get("peak") else None
        if r.get("station_rate_ppb"):
            d["rates"].append(float(r["station_rate_ppb"]))
    return st


def solve(a, cache):
    now = time.time(); data = {}; stats = {}
    for name, spec in a.obs.items():
        try:
            files = fetch(name, spec, cache)
        except Exception as e:
            note(f"fetch {name}: {type(e).__name__}: {e}"); files = [os.path.join(cache, f) for f in os.listdir(cache) if f.startswith(name + "-") and f.endswith(".csv")]
        merged = {}
        for f in files:
            merged.update(T.load(f, "smooth"))
        data[name] = merged; stats[name] = site_stats(files, now)
    slots = sorted(set().union(*[set(d) for d in data.values()])) if data else []
    if not slots or a.ref not in data:
        note("no observations yet"); return
    keep = [s for s in slots if s >= slots[-1] - int(a.window_h * 3600 / T.SLOT)]
    data = {k: {s: v[s] for s in keep if s in v} for k, v in data.items()}
    chans = sorted({c for d in data.values() for s in d for c in d[s]})
    prior = {}
    for ch in chans:                                            # rate prior: the clocks' own logged station rates, else the default
        rs = [r for st in stats.values() for r in st.get(ch, {}).get("rates", [])][-60:]
        rate = float(np.median(rs)) if len(rs) >= 5 else DEFAULT_RATE.get(ch)
        if rate is not None: prior[ch] = -rate                  # y units: a SLOW station advances y
    p = {"sd_n": {k: 150.0 for k in data}, "sd_e": {k: 250.0 for k in data}, "q_omega": 1e-5, "q_theta": 1.0}
    f = T.TxFilter(chans, list(data), a.ref, omega0=prior if len(prior) == len(chans) else None,
                   b_init=T.b_modes(data, a.ref, len(keep)), **p)
    t0 = keep[0]; gated = 0; nobs = 0
    for s in keep:
        f.predict((s - t0) * T.SLOT)
        for site in [a.ref] + [x for x in data if x != a.ref]:
            if s in data[site]:
                _, n, g = f.update(site, data[site][s]); gated += g; nobs += n
    sig = []
    for j, ch in enumerate(chans):
        watch = []
        for name in data:
            st = stats.get(name, {}).get(ch)
            if not st: continue
            watch.append({"clock": name, "site": a.site.get(name, ""), "age_s": None if st["last"] is None else now - st["last"],
                          "det_hour": st["det_hour"], "n_hour": st["n_hour"], "peak": st["peak"],
                          "b_ns": None if name == a.ref else float(f.x[f.ib(name, j)])})
        sig.append({"name": f"ATSC ch{ch} · PN511", "observable": "field sync (one SigClock per observable signal)", "channel": ch,
                    "rate_ppb": -float(f.x[2 * j + 1]), "rate_sd_ppb": float(np.sqrt(f.P[2 * j + 1, 2 * j + 1])),
                    "phase_sd_ns": float(np.sqrt(f.P[2 * j, 2 * j])), "prior_ppb": None if ch not in prior else -prior[ch], "watching": watch})
    with LOCK:
        STATE["signals"] = sig; STATE["last_solve"] = {"t": now, "slots": len(keep), "window_h": a.window_h, "obs": nobs, "gated": gated,
                                                        "ref": a.ref}
        STATE["sites"] = a.site


def solver(a):
    cache = os.path.expanduser("~/.cache/bbgnd"); os.makedirs(cache, exist_ok=True)
    while True:
        try:
            solve(a, cache)
        except Exception as e:
            note(f"solve: {type(e).__name__}: {e}")
        time.sleep(a.refresh)


# ------------------------------------------------------------------ the page
PAGE = """<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>bbgnd</title>
<style>
:root{--bg:#f7f7f5;--fg:#16181d;--mut:#6b7280;--line:#e2e2df;--card:#fff;--ok:#0a7c4a;--warn:#a85b00;--bad:#c0392b}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#111317;--fg:#e8e8e6;--mut:#8b929e;--line:#262a31;--card:#181b21;--ok:#3ddc97;--warn:#f0a44a;--bad:#ff6b5b}}
:root[data-theme=dark]{--bg:#111317;--fg:#e8e8e6;--mut:#8b929e;--line:#262a31;--card:#181b21;--ok:#3ddc97;--warn:#f0a44a;--bad:#ff6b5b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.5 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;padding:16px}
h1{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);margin:0 0 14px;font-weight:600}
h1+p{margin:-8px 0 12px;color:var(--mut);font-size:12px}
.wrap{overflow-x:auto;margin-bottom:22px}table{border-collapse:collapse;width:100%;min-width:620px}
th{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);text-align:right;padding:6px 10px;
border-bottom:1px solid var(--line);font-weight:600}
th:first-child,td:first-child{text-align:left}
td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums;
font-family:ui-monospace,Menlo,monospace;vertical-align:top}
.nm{font-family:inherit;font-weight:600}.un{color:var(--mut)}
.pill{display:inline-block;font:600 10px/1 ui-sans-serif;letter-spacing:.05em;padding:4px 7px;border-radius:99px;
border:1px solid var(--line);color:var(--mut)}
.pill.ok{color:var(--ok);border-color:var(--ok)}.pill.warn{color:var(--warn);border-color:var(--warn)}
.pill.bad{color:#fff;background:var(--bad);border-color:var(--bad)}
.sub{display:block;font-size:12px;color:var(--mut);font-family:inherit}
ul{margin:0;padding-left:18px;color:var(--mut);font-size:12px}
</style>
<h1>bbgnd &middot; network <span id=st class=pill>connecting</span> <span id=ver class=pill></span></h1>
<h1>clocks heard from</h1>
<p>Every clock publishing a heartbeat through the caster. A clock is live if its last heartbeat is under 30 s old.</p>
<div class=wrap><table><thead><tr><th>clock</th><th>site</th><th>status</th><th>last heard</th><th>delivery</th>
<th>phase</th><th>GNSS age</th><th>arms</th><th>code</th></tr></thead><tbody id=clocks></tbody></table></div>
<h1>SigClocks watched <span id=solve class=pill></span></h1>
<p>A SigClock is the clock behind one observable signal. Its SigNetCorr is bbgnd's estimate from every contributing clock's observations. Rate is against UTC via GPS; negative means the clock runs slow.</p>
<div class=wrap><table><thead><tr><th>SigClock</th><th>SigNetCorr rate</th><th>phase &plusmn;</th><th>observed by</th></tr></thead><tbody id=sigs></tbody></table></div>
<h1>notes</h1><ul id=notes></ul>
<script>
const f=(v,d)=>v===null||v===undefined?'&mdash;':(+v).toFixed(d);
const age=s=>s===null||s===undefined?'never':s<90?f(s,0)+' s ago':s<5400?f(s/60,0)+' min ago':f(s/3600,1)+' h ago';
function render(s){
 const now=Date.now()/1000; ver.textContent='v'+s.version;
 const cl=Object.values(s.clocks).sort((a,b)=>a.name.localeCompare(b.name)); let live=0;
 clocks.innerHTML=cl.map(c=>{const a=c.last_rx?now-c.last_rx:null; const ok=a!==null&&a<30; live+=ok;
  const pill=ok?'<span class="pill ok">live</span>':(c.error?`<span class="pill bad">down</span>`:'<span class="pill warn">stale</span>');
  return `<tr><td class=nm>${c.name}${c.error&&!ok?`<span class=sub>${c.error}</span>`:''}</td><td class=nm>${(s.sites||{})[c.mount]||(s.sites||{})[c.name]||''}</td>
  <td>${pill}</td><td>${age(a)}</td><td>${f(c.latency_ms,0)} ms</td><td class=nm>${c.phase||'&mdash;'}</td>
  <td>${c.extint_age_s===undefined?'&mdash;':f(c.extint_age_s,1)+' s'}</td><td>${c.arms??'&mdash;'}</td><td class=un>${c.code||''}</td></tr>`}).join('')
  ||'<tr><td colspan=9 class=un>no clocks heard yet</td></tr>';
 st.textContent=live+' of '+cl.length+' clocks live'; st.className='pill '+(live&&live==cl.length?'ok':'warn');
 const L=s.last_solve; solve.textContent=L?`${L.slots} sessions over ${L.window_h} h, solved ${age(now-L.t)}`:'not solved yet';
 sigs.innerHTML=s.signals.map(g=>`<tr><td class=nm>${g.name}<span class=sub>${g.observable}</span></td>
  <td>${f(g.rate_ppb,1)} ppb<span class=sub>&plusmn; ${f(g.rate_sd_ppb,2)}</span></td><td>${f(g.phase_sd_ns,0)} ns</td>
  <td style="text-align:left">${g.watching.map(w=>`<div><span class=nm>${w.clock}</span> <span class=un>${w.site}</span> &middot;
  ${w.det_hour}/${w.n_hour} sessions in the last hour &middot; last ${age(w.age_s)}, fold peak ${f(w.peak,0)}</div>`).join('')}</td></tr>`).join('')
  ||'<tr><td colspan=4 class=un>no observations yet</td></tr>';
 notes.innerHTML=(s.notes||[]).map(n=>`<li>${n}</li>`).join('');
}
async function tick(){try{const r=await fetch('api/state');render(await r.json())}catch(e){st.textContent='bbgnd unreachable';st.className='pill bad'}}
tick();setInterval(tick,5000);
</script>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            b = PAGE.encode(); ct = "text/html; charset=utf-8"
        elif self.path == "/api/state":
            with LOCK:
                STATE["t"] = time.time(); b = json.dumps(STATE).encode()
            ct = "application/json"
        else:
            self.send_response(404); self.end_headers(); return
        self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)


def main():
    ap = argparse.ArgumentParser(description="bbgnd -- BBG network daemon (prototype): clocks heard, signals watched")
    ap.add_argument("--caster", default="127.0.0.1:2113"); ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--obs", action="append", default=[], help="CLOCK=host:path[,path...] (PROTOTYPE ssh pull)")
    ap.add_argument("--site", action="append", default=[], help="CLOCK=site label, e.g. MadHat=FoB0")
    ap.add_argument("--ref", required=True, help="reference clock for the transmitter phases (b = 0 there)")
    ap.add_argument("--refresh", type=float, default=240.0); ap.add_argument("--window-h", type=float, default=12.0)
    a = ap.parse_args()
    a.obs = dict(x.split("=", 1) for x in a.obs); a.site = dict(x.split("=", 1) for x in a.site)
    try:
        STATE["code"] = subprocess.run(["git", "-C", HERE, "describe", "--always", "--dirty", "--tags"], capture_output=True, text=True).stdout.strip()
    except Exception:
        pass
    print(f"bbgnd {VERSION} ({STATE['code']}) on :{a.port}; caster {a.caster}; obs from {list(a.obs)}; ref {a.ref}", flush=True)
    threading.Thread(target=watcher, args=(a.caster,), daemon=True).start()
    threading.Thread(target=solver, args=(a,), daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()


if __name__ == "__main__":
    main()
