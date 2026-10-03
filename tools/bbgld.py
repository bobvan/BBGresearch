#!/usr/bin/env python3
"""bbgld -- BBG Local Daemon, SKELETON. Right now it is the KF plus a monitoring UI.

WHAT THIS IS AND IS NOT. Bob's architecture has two cooperating systems inside bbgld with
a prioritised observation list between them: one that decides which observations would most
reduce the clock's uncertainty, one that maps them onto SDRs as those go idle. NEITHER IS
HERE. This is the state half -- a KF with its arms, and a way to look at it from a phone --
so the shape is visible before the scheduler is written. The slots are named and empty
rather than stubbed with plausible behaviour, because a stub that returns something is
harder to notice than one that returns nothing.

WHY THE STDLIB AND NO FRAMEWORK. A BBG clock is a Pi in a box doing real-time DSP and PHC
discipline, and every dependency is something that can fail in the field on a machine
nobody is sitting at. `http.server` + Server-Sent Events covers live monitoring with zero
installs and no build step. SSE rather than WebSocket because monitoring is one-way, SSE
reconnects by itself, and it works on mobile Safari without ceremony.

That is a defensible gen-1 answer, not a placeholder. What would push us off it: control
endpoints wanting real request validation, more than a handful of concurrent viewers, or
anything bidirectional. FastAPI + uvicorn is the natural next step when one of those
arrives -- async fits a daemon that is already doing I/O, SSE stays a one-liner, and the
schema comes free. It is not needed yet.

THE EXTINT ARM IS FED FROM REAL HARDWARE. It reads UBX-TIM-TM2 and folds it into the
filter. It does NOT steer anything -- no PHC writes, no radio locks taken. The SoOP arms
are declared and UNFED on purpose: watch their bias sd stay at the 1e8 prior while EXTINT's
phase sd collapses, which is the observability property the whole holdover argument rests
on, visible rather than asserted.
"""
import argparse, json, os, queue, sys, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bbgkf import BBGKalman, Arm, accest_to_sigma, prioritise, holdover_phase_sd

STATE = {"t": 0.0, "clock": {}, "arms": [], "notes": [], "source": "none",
         "holdover": {}, "queue": [],
         # Liveness of the measurement half, separate from the HTTP half. Added 2026-10-03 after
         # the daemon served a 2026-09-28 snapshot for five days with a green "live" pill: the
         # u-blox was unplugged, its tty node deleted, and the KF thread spun at 100 % of a core
         # on instant EOF reads of a dead fd -- never yielding, never erroring, never updating
         # STATE -- while the server thread answered every request with the stale blob. The UI
         # rendered whatever STATE held, so nothing was red. Same family as "health is recent log
         # output, not systemctl": a process being up says nothing about the thread that matters.
         "loop": {"state": "starting", "serial": None, "extint_age_s": None, "restarts": 0,
                  "last_error": None, "updated": 0.0}}
STALE_S = 5.0          # EXTINT is 1 Hz; this many seconds without one is a fault, not a gap
BY_ID = "/dev/serial/by-id/usb-u-blox_AG_-_www.u-blox.com_u-blox_GNSS_receiver-if00"


def log(msg):
    """Timestamped, flushed: the launch redirects stdout to ~/bbgld.log, and a loop that
    stops MUST leave a line there -- the 09-28 death left a 66-byte log from a week earlier."""
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()) + "  " + msg, flush=True)


def set_loop(**kw):
    with LOCK:
        STATE["loop"].update(kw); STATE["loop"]["updated"] = time.time()

# The observation list: Bob's boundary between the two halves of bbgld. The prioritiser
# writes it; a scheduler (not written) would consume it as SDRs go idle. `secs` is the
# radio time each costs, which is what turns a ranking into something schedulable.
CANDIDATES = [
    {"name": "ATSC ch26 pilot", "arm": "atsc-ch26", "sigma_ns": 1.0,
     "secs": 3.5, "n_updates": 4, "tune": "521.31 MHz"},
    {"name": "ATSC ch22 pilot", "arm": "atsc-ch22", "sigma_ns": 2.5,
     "secs": 3.5, "n_updates": 4, "tune": "obs 22"},
    {"name": "AM 720 carrier", "arm": "am-720", "sigma_ns": 60.0,
     "secs": 10.0, "n_updates": 10, "tune": "0.720 MHz"},
    {"name": "band survey 2-30 MHz", "arm": "-", "kind": "survey",
     "sigma_ns": 0.0, "secs": 120.0, "tune": "sweep"},
]
HORIZON_S = 300.0
LOCK = threading.Lock()
SUBS = []


def publish():
    with LOCK:
        blob = json.dumps(STATE)
    for q in list(SUBS):
        try:
            q.put_nowait(blob)
        except queue.Full:
            pass


def kf_loop(serial, fake):
    arms = [Arm("extint", 2.19, bias=False),
            Arm("atsc-ch26", 1.0), Arm("atsc-ch22", 2.5), Arm("am-720", 60.0)]
    kf = BBGKalman(arms)
    last = {a.name: None for a in arms}
    innov = {a.name: None for a in arms}
    src = "simulated" if fake else f"UBX-TIM-TM2 {serial}"

    hsd = [float("nan")]
    rank = [[]]
    nxt = [0.0]

    def reprice():
        """Recompute the queue. The covariance update is measurement-INDEPENDENT, so the
        value of an observation is known before it is taken -- that is what makes a queue
        possible at all. Repriced every few seconds rather than every update: it costs a
        few hundred 5x5 matrix ops and the answer does not change at 1 Hz."""
        hsd[0] = holdover_phase_sd(kf, HORIZON_S)
        rank[0] = prioritise(kf, CANDIDATES, HORIZON_S)

    def snapshot():
        if time.time() >= nxt[0]:
            reprice(); nxt[0] = time.time() + 5.0
        with LOCK:
            STATE["t"] = time.time()
            STATE["source"] = src
            STATE["clock"] = {"phase_ns": kf.phase, "phase_sd": kf.phase_sd,
                              "freq_ppb": kf.freq, "freq_sd": kf.freq_sd}
            STATE["arms"] = [
                {"name": a.name,
                 "kind": "EXTINT (defines phase)" if not a.bias else "SoOP",
                 "sigma_ns": a.sigma_ns,
                 "bias_ns": None if not a.bias else kf.bias(a.name),
                 "bias_sd": None if not a.bias else kf.bias_sd(a.name),
                 "last_s": None if last[a.name] is None else time.time() - last[a.name],
                 "innov_ns": innov[a.name]}
                for a in arms]
            STATE["holdover"] = {"horizon_s": HORIZON_S, "phase_sd_ns": hsd[0]}
            STATE["queue"] = rank[0]
            STATE["notes"] = [
                "passive: no PHC writes, no radio locks taken",
                "SoOP arms are DECLARED and UNFED -- their bias sd stays at the prior",
                f"queue ranks by holdover phase sd at {HORIZON_S:.0f} s, per second of radio time",
                "a SURVEY scores zero here and may still be the best thing to do -- see below",
                "the SCHEDULER is not implemented: nothing consumes this queue",
            ]
        publish()

    if fake:
        import random
        rng = random.Random(1)
        tp = tf = 0.0
        while True:
            tf += rng.gauss(0, 1.7); tp += tf
            kf.predict(1.0)
            y, _ = kf.update("extint", tp + rng.gauss(0, 2.19), accest_to_sigma(30.0))
            last["extint"], innov["extint"] = time.time(), y
            snapshot(); time.sleep(1.0)
    else:
        from tm2servo import tm2_stream, open_raw
        threading.Thread(target=ticker, args=(last,), daemon=True).start()
        run_hardware(serial, kf, last, innov, snapshot, open_raw, tm2_stream)


def run_hardware(serial, kf, last, innov, snapshot, open_raw, tm2_stream,
                 window_s=10.0, backoff_s=2.0, max_restarts=None):
    """Feed the EXTINT arm from the receiver and SURVIVE the receiver going away.

    tm2_stream(fd, secs) is a generator that runs for `secs` and yields per TIM-TM2.  On a tty
    whose device node was removed, read() returns EOF instantly, so the generator spins for
    `secs` yielding NOTHING and raising NOTHING.  Hence: short windows, and a window with zero
    yields is treated as a fault -- close, log, back off, reopen (by-id path survives
    re-enumeration; /dev/ttyACMn does not).  Any exception is logged with its text, never
    swallowed, and the loop continues.  `max_restarts` exists for the selftest only."""
    restarts = 0; fd = None
    while True:
        try:
            fd = open_raw(serial)
            set_loop(state="ok", serial=str(serial), last_error=None)
            log(f"EXTINT source open: {serial}")
            while True:
                got = 0
                for ph, acc, ok, *_ in tm2_stream(fd, window_s):
                    got += 1
                    kf.predict(1.0)
                    if ok:
                        y, _ = kf.update("extint", ph, accest_to_sigma(acc))
                        last["extint"], innov["extint"] = time.time(), y
                    snapshot()
                if got == 0:
                    raise OSError(f"no TIM-TM2 in {window_s:g} s on {serial}: EOF spin or receiver gone")
        except Exception as e:
            restarts += 1
            set_loop(state="reopening", last_error=f"{type(e).__name__}: {e}", restarts=restarts)
            log(f"EXTINT loop fault #{restarts}: {type(e).__name__}: {e} -- reopening in {backoff_s:g} s")
            try:
                if fd is not None: os.close(fd)
            except Exception:
                pass
            fd = None
            publish()
            if max_restarts is not None and restarts >= max_restarts:
                return restarts
            time.sleep(backoff_s)


def tick_once(last, stale_s=STALE_S, now=None):
    """One heartbeat: advance STATE.t and the EXTINT age even when no event arrives, so a stuck
    measurement thread shows as a growing age and a red pill instead of a frozen snapshot."""
    now = time.time() if now is None else now
    age = None if last.get("extint") is None else now - last["extint"]
    with LOCK:
        L = STATE["loop"]
        L["extint_age_s"] = age
        if L["state"] in ("ok", "stale"):
            L["state"] = "stale" if (age is None or age > stale_s) else "ok"
        STATE["t"] = now
    publish()
    return STATE["loop"]["state"]


def ticker(last):
    while True:
        try:
            tick_once(last)
        except Exception as e:          # the heartbeat must not die quietly either
            log(f"ticker fault: {type(e).__name__}: {e}")
        time.sleep(1.0)


PAGE = """<!doctype html><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>bbgld</title>
<style>
:root{--bg:#f7f7f5;--fg:#16181d;--mut:#6b7280;--line:#e2e2df;--card:#fff;--ok:#0a7c4a;--warn:#a85b00}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#111317;--fg:#e8e8e6;--mut:#8b929e;--line:#262a31;--card:#181b21;--ok:#3ddc97;--warn:#f0a44a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:14px/1.5 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;padding:16px}
h1{font-size:15px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);margin:0 0 14px;font-weight:600}
.grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));margin-bottom:18px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.lab{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut)}
.val{font:600 24px/1.2 ui-monospace,SFMono-Regular,Menlo,monospace;margin-top:4px;
font-variant-numeric:tabular-nums}
.sd{font-size:12px;color:var(--mut);font-variant-numeric:tabular-nums}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;min-width:560px}
th{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);
text-align:right;padding:6px 10px;border-bottom:1px solid var(--line);font-weight:600}
th:first-child,td:first-child{text-align:left}
td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;
font-variant-numeric:tabular-nums;font-family:ui-monospace,Menlo,monospace}
.nm{font-family:inherit;font-weight:600}.un{color:var(--mut)}
.pill{display:inline-block;font:600 10px/1 ui-sans-serif;letter-spacing:.05em;
padding:4px 7px;border-radius:99px;border:1px solid var(--line);color:var(--mut)}
.pill.live{color:var(--ok);border-color:var(--ok)}
.pill.dead{color:#fff;background:#c0392b;border-color:#c0392b}
ul{margin:14px 0 0;padding-left:18px;color:var(--mut);font-size:12px}
</style>
<h1>bbgld &middot; clock state <span id=st class="pill">connecting</span></h1>
<div class=grid id=clock></div>
<div class=wrap><table><thead><tr><th>arm</th><th>kind</th><th>sigma ns</th>
<th>bias ns</th><th>bias sd</th><th>innov ns</th><th>last</th></tr></thead>
<tbody id=arms></tbody></table></div>
<h1 style="margin-top:22px">observation queue <span class=pill id=hz></span></h1>
<div class=wrap><table><thead><tr><th>observation</th><th>tune</th><th>cost s</th>
<th>holdover after</th><th>gain ns</th><th>bits</th><th>ns per s</th></tr></thead>
<tbody id=queue></tbody></table></div>
<ul id=notes></ul>
<script>
const f=(v,d)=>v===null||v===undefined?'&mdash;':(+v).toFixed(d);
function card(l,v,s){return `<div class=card><div class=lab>${l}</div>
<div class=val>${v}</div><div class=sd>${s}</div></div>`}
function render(s){
 const c=s.clock;
 clock.innerHTML=card('phase',f(c.phase_ns,1)+' ns','&plusmn; '+f(c.phase_sd,2))
  +card('frequency',f(c.freq_ppb,2)+' ppb','&plusmn; '+f(c.freq_sd,2))
  +card('source',s.source,(s.loop&&s.loop.last_error)?('ERROR: '+s.loop.last_error):(s.loop&&s.loop.extint_age_s!=null?('EXTINT '+f(s.loop.extint_age_s,1)+' s ago'):'passive'));
 const L=s.loop||{}; const bad=L.state!=='ok';
 st.textContent=bad?(L.state+(L.extint_age_s!=null?' · EXTINT '+f(L.extint_age_s,0)+' s ago':'')):'live';
 st.className='pill '+(bad?'dead':'live');
 arms.innerHTML=s.arms.map(a=>{
  const unfed=a.last_s===null;
  return `<tr class=${unfed?'un':''}><td class=nm>${a.name}</td><td>${a.kind}</td>
  <td>${f(a.sigma_ns,2)}</td><td>${f(a.bias_ns,2)}</td><td>${f(a.bias_sd,1)}</td>
  <td>${f(a.innov_ns,2)}</td><td>${unfed?'never':f(a.last_s,1)+' s'}</td></tr>`}).join('');
 const h=s.holdover||{};
 hz.textContent = h.phase_sd_ns==null?'':`holdover ${(+h.phase_sd_ns).toFixed(2)} ns @ ${h.horizon_s}s`;
 queue.innerHTML=(s.queue||[]).map(q=>{
  const dead=!(q.per_s>0);
  return `<tr class=${dead?'un':''}><td class=nm>${q.name}</td><td>${q.tune||''}</td>
  <td>${f(q.secs,1)}</td><td>${f(q.after_ns,2)}</td><td>${f(q.gain_ns,2)}</td>
  <td>${f(q.bits,2)}</td><td><b>${f(q.per_s,3)}</b></td></tr>`
  +(q.note?`<tr class=un><td colspan=7 style="font-family:inherit;text-align:left">&nbsp;&nbsp;${q.note}</td></tr>`:'')}).join('');
 notes.innerHTML=s.notes.map(n=>`<li>${n}</li>`).join('');
}
const es=new EventSource('/api/stream');
es.onopen=()=>{st.textContent='connected';st.className='pill'};  // render() decides live/dead from s.loop
es.onerror=()=>{st.textContent='reconnecting';st.className='pill'};
es.onmessage=e=>render(JSON.parse(e.data));
</script>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _hdr(self, ctype, extra=()):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        for k, v in extra:
            self.send_header(k, v)
        self.end_headers()

    def do_GET(self):
        if self.path == "/":
            self._hdr("text/html; charset=utf-8")
            self.wfile.write(PAGE.encode())
        elif self.path == "/api/state":
            with LOCK:
                b = json.dumps(STATE).encode()
            self._hdr("application/json"); self.wfile.write(b)
        elif self.path == "/api/stream":
            q = queue.Queue(maxsize=4); SUBS.append(q)
            self._hdr("text/event-stream",
                      [("Cache-Control", "no-cache"), ("Connection", "keep-alive")])
            try:
                with LOCK:
                    self.wfile.write(b"data: " + json.dumps(STATE).encode() + b"\n\n")
                self.wfile.flush()
                while True:
                    self.wfile.write(b"data: " + q.get().encode() + b"\n\n")
                    self.wfile.flush()
            except Exception:
                pass
            finally:
                if q in SUBS: SUBS.remove(q)
        else:
            self.send_response(404); self.end_headers()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--serial", default=BY_ID,
                    help="receiver tty; default is the by-id path, which survives re-enumeration")
    ap.add_argument("--fake", action="store_true", help="simulate the EXTINT arm")
    ap.add_argument("--selftest", action="store_true", help="prove the loop survives a dead receiver")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
    threading.Thread(target=kf_loop, args=(a.serial, a.fake), daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", a.port), H)
    print(f"bbgld monitoring on http://0.0.0.0:{a.port}/   (KF only; no steering)",
          flush=True)
    srv.serve_forever()


def _selftest():
    """Three constructed faults, each of which the 2026-09-28 code would have passed silently."""
    import io, contextlib
    kf = BBGKalman([Arm("extint", 2.19, bias=False)]); last = {"extint": None}; innov = {"extint": None}
    snaps = []
    def snapshot(): snaps.append(time.time())
    # A. EOF spin: the stream yields twice, then every window yields nothing.
    calls = [0]
    def stream_eof(fd, secs):
        calls[0] += 1
        if calls[0] == 1:
            yield (12, 15, True); yield (-7, 15, True)
        time.sleep(min(secs, 0.05))      # a dead fd "runs" the window and yields nothing
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        n = run_hardware("/dev/fake0", kf, last, innov, snapshot, lambda s: 3, stream_eof,
                         window_s=0.1, backoff_s=0.01, max_restarts=2)
    assert n == 2 and STATE["loop"]["state"] == "reopening", (n, STATE["loop"])
    assert "no TIM-TM2" in STATE["loop"]["last_error"] and "no TIM-TM2" in out.getvalue(), out.getvalue()
    assert len(snaps) == 2, len(snaps)
    print("  A. dead-fd EOF spin -> fault logged, reopen attempted, state 'reopening'   PASS")
    # B. open fails (receiver unplugged, node gone): loop logs, backs off, keeps going.
    def open_missing(s): raise FileNotFoundError(2, "No such file or directory", s)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        n = run_hardware(BY_ID, kf, last, innov, snapshot, open_missing, stream_eof,
                         window_s=0.1, backoff_s=0.01, max_restarts=3)
    assert n == 3 and "FileNotFoundError" in STATE["loop"]["last_error"] and out.getvalue().count("fault #") == 3
    print("  B. receiver node missing -> 3 logged faults, loop still alive               PASS")
    # C. heartbeat: an EXTINT 10 s old turns the state 'stale' and exposes the age.
    set_loop(state="ok"); last["extint"] = time.time() - 10.0
    st = tick_once(last, stale_s=STALE_S)
    assert st == "stale" and 9.9 < STATE["loop"]["extint_age_s"] < 11, STATE["loop"]
    last["extint"] = time.time(); assert tick_once(last) == "ok"
    print("  C. heartbeat: 10 s without EXTINT -> 'stale' with age; fresh -> 'ok'        PASS")
    print("selftest OK -- the 09-28 silent spin is now a logged fault, a reopen, and a red pill")


if __name__ == "__main__":
    main()
