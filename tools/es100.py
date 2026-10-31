#!/usr/bin/env python3
"""es100 -- go/no-go WWVB test with an Everset ES100-MOD read directly from a Pi over I2C (Hardy, 2026-10-31).

Question it answers: does WWVB's phase-modulated broadcast decode at this site, with the dev kit's two 60 kHz ferrite
rods, and when?  Each attempt logs one JSON line: the raw registers, the decoded UTC time and status, which antenna,
and the host-clock time of the IRQ- falling edge, so `offset_ms` = edge time minus the WWVB second it marks.  The edge
is specified within +-100 ms of the second boundary [DS], so this is a presence test and a coarse integer-second check,
never a timing observable.  See docs/design/lf-receiver-buy-not-build.md, "ES100 go/no-go on clkPoC3".

WIRING (Pi 40-pin header; defaults below; all 3.3 V -- the module is NOT 5 V tolerant):
    ES100 VDD -> pin 1 (3V3)     GND -> pin 6     SDA -> pin 3 (GPIO2)     SCL -> pin 5 (GPIO3)
    EN  -> pin 11 (GPIO17, driven LOW when idle)       IRQ- -> pin 13 (GPIO27, input, pull-up)
  The Pi has I2C pull-ups on GPIO2/3: leave the module's own pull-ups unfitted.  The datasheet asks for a DEDICATED
  I2C bus ("reception is not compromised by serial interface traffic"), and this script reads nothing while a
  reception is running -- it waits on IRQ-.  Keep the rods >= 2 m from the Pi, its supply, monitors and LED lights.

  es100.py --help                  (prints this; touches no hardware)
  es100.py --selftest              (fake bus + fake GPIO; fires every branch; touches no hardware)
  es100.py probe                   (EN high, read Device ID and Status, EN low: is the module there?)
  es100.py run [--mode frame|track] [--antenna both|1|2] [--loop] [--out FILE]

Modes: `frame` = full 1-minute frame reception (~134 s per attempt; the module retries on its own until the timeout;
the go/no-go mode).  `track` = a 24.5 s tracking reception started at second :55; it needs the host clock within +-4 s
of UTC, which an NTP- or PHC-disciplined Pi easily is, and it gives the second only.
No pip packages: I2C by ioctl on /dev/i2c-N; GPIO by python3-gpiod (v2 or v1 API) or, failing that, `pinctrl`.
"""
import argparse, datetime, fcntl, glob, json, os, shutil, socket, subprocess, sys, time

ADDR = 0x32
I2C_SLAVE = 0x0703
CTRL_FRAME = {"both": 0x01, "2": 0x03, "1": 0x05, "both2first": 0x09}
CTRL_TRACK = {"1": 0x15, "2": 0x13}


# ------------------------------------------------------------------ decoding (pure, selftested)

def bcd(v, mask=0xFF):
    v &= mask
    return (v >> 4) * 10 + (v & 0x0F)


def decode(regs):
    """regs: 16 bytes, registers 0x00..0x0F.  Returns a dict; date/time only when RX_OK, as the datasheet says."""
    irq, st = regs[0x02], regs[0x03]
    d = {"irq_status": irq, "rx_complete": bool(irq & 0x01), "cycle_complete": bool(irq & 0x04),
         "status0": st, "rx_ok": bool(st & 0x01), "device_id": regs[0x0D]}
    if not d["rx_ok"]:
        return d
    d.update(antenna=2 if st & 0x02 else 1, tracking=bool(st & 0x80),
             lsw={0: "none", 1: "none", 2: "negative", 3: "positive"}[(st >> 3) & 0x03],
             dst={0: "not in effect", 2: "begins today", 3: "in effect", 1: "ends today"}[(st >> 5) & 0x03],
             second=bcd(regs[0x09], 0x7F))
    if not d["tracking"]:
        d.update(year=2000 + bcd(regs[0x04]), month=bcd(regs[0x05], 0x1F), day=bcd(regs[0x06], 0x3F),
                 hour=bcd(regs[0x07], 0x3F), minute=bcd(regs[0x08], 0x7F))
    return d


def edge_offset_ms(d, t_edge):
    """Host-clock edge time minus the WWVB instant it marks (UTC).  A frame gives the full date; tracking gives only the
    second, so its offset is taken modulo 60 s into (-30, +30] s.  None when nothing was received."""
    if not d.get("rx_ok"):
        return None
    if not d["tracking"]:
        try:
            w = datetime.datetime(d["year"], d["month"], d["day"], d["hour"], d["minute"], min(d["second"], 59),
                                  tzinfo=datetime.timezone.utc).timestamp() + (1 if d["second"] == 60 else 0)
        except ValueError:
            return None
        return round((t_edge - w) * 1e3, 3)
    ds = (t_edge % 60.0) - d["second"]
    ds = (ds + 30.0) % 60.0 - 30.0
    return round(ds * 1e3, 3)


# ------------------------------------------------------------------ hardware

class I2C:
    def __init__(self, bus, addr=ADDR):
        self.fd = os.open(f"/dev/i2c-{bus}", os.O_RDWR); fcntl.ioctl(self.fd, I2C_SLAVE, addr)

    def write(self, reg, val):
        os.write(self.fd, bytes((reg, val)))

    def read(self, reg, n=1):
        os.write(self.fd, bytes((reg,)))        # pointer write, STOP, then read (no repeated start needed)
        return os.read(self.fd, n)

    def close(self):
        os.close(self.fd)


HEADER_LABELS = ("pinctrl-bcm2711", "pinctrl-bcm2835", "pinctrl-rp1")   # Pi 4, Pi 3 and earlier, Pi 5


def _header_chips(gpiod):
    """gpiochips ordered so the 40-pin header's controller comes first, by LABEL.  On a Pi 5 with an older kernel,
    gpiochip0 is a 32-line brcmstb controller that would grant GPIO17/27 on the WRONG pins; the label avoids that."""
    found = sorted(glob.glob("/dev/gpiochip*"))
    def label(c):
        try:
            if gpiod is not None and hasattr(gpiod, "request_lines"):
                with gpiod.Chip(c) as ch: return ch.get_info().label
            if gpiod is not None:
                return gpiod.Chip(c).label()
        except Exception:
            pass
        try:
            return open(f"/sys/bus/gpio/devices/{os.path.basename(c)}/../label").read().strip()
        except OSError:
            return ""
    head = [c for c in found if label(c) in HEADER_LABELS]
    return head + [c for c in found if c not in head] if head else found


class GPIO:
    """EN output and IRQ- input with falling-edge timestamps.  Tries python3-gpiod v2, then v1, then pinctrl polling."""

    def __init__(self, en, irq, chip=None):
        self.en_n, self.irq_n, self.kind = en, irq, None
        try:
            import gpiod
        except ImportError:
            gpiod = None
        chips = [chip] if chip else _header_chips(gpiod)
        if gpiod is not None and hasattr(gpiod, "request_lines"):            # libgpiod v2
            from gpiod.line import Direction, Value, Bias, Edge
            for c in chips:
                try:
                    self.req = gpiod.request_lines(c, consumer="es100", config={
                        en: gpiod.LineSettings(direction=Direction.OUTPUT, output_value=Value.INACTIVE),
                        irq: gpiod.LineSettings(direction=Direction.INPUT, bias=Bias.PULL_UP, edge_detection=Edge.FALLING)})
                    self.kind, self._V = "gpiod2", Value; self.chip = c; break
                except Exception:
                    continue
        elif gpiod is not None:                                               # libgpiod v1
            for c in chips:
                try:
                    ch = gpiod.Chip(c); self.l_en = ch.get_line(en); self.l_irq = ch.get_line(irq)
                    self.l_en.request(consumer="es100", type=gpiod.LINE_REQ_DIR_OUT, default_vals=[0])
                    self.l_irq.request(consumer="es100", type=gpiod.LINE_REQ_EV_FALLING_EDGE,
                                       flags=getattr(gpiod, "LINE_REQ_FLAG_BIAS_PULL_UP", 0))
                    self.kind = "gpiod1"; self.chip = c; break
                except Exception:
                    continue
        if self.kind is None and os.path.isdir("/sys/class/gpio") and os.access("/sys/class/gpio/export", os.W_OK):
            try:
                self._sysfs_open(en, irq); self.kind = "sysfs"
            except Exception as e:
                self._sysfs_err = f"{type(e).__name__}: {e}"
        if self.kind is None:
            if not shutil.which("pinctrl"):
                raise RuntimeError("no usable GPIO backend: install python3-libgpiod, make /sys/class/gpio writable, or run "
                                   f"on Raspberry Pi OS (pinctrl)  [sysfs: {getattr(self, '_sysfs_err', 'n/a')}]")
            subprocess.run(["pinctrl", "set", str(irq), "ip", "pu"], check=True)
            subprocess.run(["pinctrl", "set", str(en), "op", "dl"], check=True)
            self.kind = "pinctrl"; self.chip = None

    def _sysfs_open(self, en, irq):
        """Legacy sysfs GPIO (clkPoC3, Debian trixie on a CM4: no libgpiod, no pinctrl, export writable by `dialout`).
        Line numbers are offset by the header controller's base (512 for pinctrl-bcm2711 on 6.x kernels).  sysfs cannot
        set a pull, which is fine here: the ES100 drives IRQ- push-pull [DS: VOH at IOH 2 mA]."""
        base = None
        for g in sorted(glob.glob("/sys/class/gpio/gpiochip*")):
            if open(g + "/label").read().strip() in HEADER_LABELS:
                base = int(open(g + "/base").read()); self.chip = f"sysfs:{os.path.basename(g)}"; break
        if base is None:
            raise RuntimeError("no header gpiochip in /sys/class/gpio")
        self._sys = {}
        for name, n in (("en", en), ("irq", irq)):
            d = f"/sys/class/gpio/gpio{base + n}"
            if not os.path.isdir(d):
                with open("/sys/class/gpio/export", "w") as f: f.write(str(base + n))
                for _ in range(100):                                       # udev sets group permissions asynchronously
                    if os.access(d + "/direction", os.W_OK): break
                    time.sleep(0.02)
            self._sys[name] = d
        with open(self._sys["en"] + "/direction", "w") as f: f.write("low")      # output, driven LOW, atomically
        with open(self._sys["irq"] + "/direction", "w") as f: f.write("in")
        with open(self._sys["irq"] + "/edge", "w") as f: f.write("falling")
        self._irq_fd = os.open(self._sys["irq"] + "/value", os.O_RDONLY)

    def en(self, high):
        if self.kind == "sysfs":
            with open(self._sys["en"] + "/value", "w") as f: f.write("1" if high else "0")
            return
        if self.kind == "gpiod2":
            self.req.set_value(self.en_n, self._V.ACTIVE if high else self._V.INACTIVE)
        elif self.kind == "gpiod1":
            self.l_en.set_value(1 if high else 0)
        else:
            subprocess.run(["pinctrl", "set", str(self.en_n), "op", "dh" if high else "dl"], check=True)

    def irq_level(self):
        if self.kind == "sysfs":
            os.lseek(self._irq_fd, 0, 0); return int(os.read(self._irq_fd, 2)[:1] or b"0")
        if self.kind == "gpiod2":
            return 1 if self.req.get_value(self.irq_n) == self._V.ACTIVE else 0
        if self.kind == "gpiod1":
            return self.l_irq.get_value()
        out = subprocess.run(["pinctrl", "get", str(self.irq_n)], capture_output=True, text=True).stdout
        return 1 if "| hi" in out else 0

    def wait_falling(self, timeout_s):
        """Block until IRQ- falls; return (realtime_s, monotonic_s, how) or None on timeout.  The kernel event carries a
        MONOTONIC timestamp; it is mapped to REALTIME by sampling both clocks once, which is good to << 1 ms."""
        mono_to_real = time.time() - time.monotonic()
        if self.kind == "sysfs":
            import select
            os.lseek(self._irq_fd, 0, 0); os.read(self._irq_fd, 2)                # clear any stale event first
            p = select.poll(); p.register(self._irq_fd, select.POLLPRI | select.POLLERR)
            if p.poll(timeout_s * 1000.0):
                m = time.monotonic(); t = time.time()                            # stamped at wake: ~sub-ms on an idle Pi
                os.lseek(self._irq_fd, 0, 0); os.read(self._irq_fd, 2)
                return t, m, "sysfs-poll"
            return None
        if self.kind == "gpiod2":
            import datetime as _dt
            if self.req.wait_edge_events(_dt.timedelta(seconds=timeout_s)):
                ev = self.req.read_edge_events()[0]; m = ev.timestamp_ns / 1e9
                return m + mono_to_real, m, "gpiod2-event"
            return None
        if self.kind == "gpiod1":
            if self.l_irq.event_wait(sec=int(timeout_s), nsec=int((timeout_s % 1) * 1e9)):
                ev = self.l_irq.event_read(); m = ev.sec + ev.nsec / 1e9
                return m + mono_to_real, m, "gpiod1-event"
            return None
        t_end = time.monotonic() + timeout_s; prev = self.irq_level()             # pinctrl: ~5 ms polling
        while time.monotonic() < t_end:
            cur = self.irq_level()
            if prev == 1 and cur == 0:
                m = time.monotonic(); return time.time(), m, "pinctrl-poll"
            prev = cur; time.sleep(0.005)
        return None

    def close(self):
        try:
            self.en(False)
        finally:
            if self.kind == "sysfs":
                os.close(self._irq_fd)                                           # lines stay exported, EN driven LOW
            elif self.kind == "gpiod2":
                self.req.release()
            elif self.kind == "gpiod1":
                self.l_en.release(); self.l_irq.release()


def clock_note():
    """What the host clock is disciplined by, recorded beside every result (CLAUDE.md: record what you did not set)."""
    out = {}
    for cmd, key in ((["timedatectl", "show", "-p", "NTPSynchronized", "--value"], "ntp_synced"),
                     (["chronyc", "-c", "tracking"], "chrony_tracking")):
        if shutil.which(cmd[0]):
            try:
                out[key] = subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.strip()
            except Exception as e:
                out[key] = f"error: {e}"
    return out


# ------------------------------------------------------------------ one attempt

def attempt(bus, gpio, mode="frame", antenna="both", timeout_s=400.0, sleep=time.sleep, now=time.time):
    """EN high -> wait for IRQ- high (wakeup) -> START -> wait for the IRQ- edge -> read all 16 registers.  In frame
    mode a CYCLE_COMPLETE edge (a failed minute) is logged and the module retries by itself until RX_COMPLETE or the
    timeout.  EN is always left LOW (RULE 2: leave it defined)."""
    rec = {"mode": mode, "antenna_req": antenna, "t_start": round(now(), 3), "cycles_failed": 0}
    try:
        if mode == "track":
            t = now(); wait = (55.0 - (t % 60.0)) % 60.0 - 0.3                    # EN ~0.3 s before :55, START at :55
            if wait < 0: wait += 60.0
            sleep(wait)
        gpio.en(True)
        t0 = time.monotonic()
        while gpio.irq_level() == 0 and time.monotonic() - t0 < 1.0:
            sleep(0.002)
        sleep(0.01)                                                               # > the 1 ms wakeup [DS]
        if mode == "track":
            t = now(); sleep(max(0.0, (55.0 - (t % 60.0)) % 60.0) if (t % 60.0) < 55.0 else 0.0)
            ctrl = CTRL_TRACK["2" if antenna == "2" else "1"]
        else:
            ctrl = CTRL_FRAME[antenna]
        bus.write(0x00, ctrl); rec["control0"] = ctrl; rec["t_cmd"] = round(now(), 3)
        t_end = time.monotonic() + timeout_s
        while True:
            left = t_end - time.monotonic()
            ev = gpio.wait_falling(left) if left > 0 else None
            if ev is None:
                rec["result"] = "timeout"; break
            regs = list(bus.read(0x00, 16))                                       # reading IRQ Status re-arms IRQ-
            d = decode(regs)
            if d["rx_complete"]:
                rec.update(result="rx_ok" if d["rx_ok"] else "rx_complete_without_rx_ok", regs=regs, **d,
                           t_edge=round(ev[0], 4), t_edge_mono=round(ev[1], 4), edge_source=ev[2],
                           offset_ms=edge_offset_ms(d, ev[0]))
                break
            rec["cycles_failed"] += 1                                             # CYCLE_COMPLETE: it retries itself
            if mode == "track":
                rec.update(result="track_failed", regs=regs, **d, t_edge=round(ev[0], 4)); break
    finally:
        try:
            bus.write(0x00, 0x00)
        except Exception:
            pass
        gpio.en(False)
    rec["t_end"] = round(now(), 3)
    return rec


# ------------------------------------------------------------------ selftest

def _selftest():
    # decode: the datasheet's own examples (2049 -> 0x49, Nov -> 0x11, 26th -> 0x26, 23 h -> 0x23, 57 min -> 0x57, 48 s -> 0x48)
    regs = [0] * 16; regs[0x02] = 0x01; regs[0x03] = 0x01 | (3 << 5) | (3 << 3)
    regs[4:10] = [0x49, 0x11, 0x26, 0x23, 0x57, 0x48]; regs[0x0D] = 0x10
    d = decode(regs)
    assert (d["year"], d["month"], d["day"], d["hour"], d["minute"], d["second"]) == (2049, 11, 26, 23, 57, 48), d
    assert d["antenna"] == 1 and d["dst"] == "in effect" and d["lsw"] == "positive" and not d["tracking"], d
    w = datetime.datetime(2049, 11, 26, 23, 57, 48, tzinfo=datetime.timezone.utc).timestamp()
    assert edge_offset_ms(d, w + 0.042) == 42.0 and edge_offset_ms(d, w - 0.09) == -90.0
    # no RX_OK: no date, no offset (the registers are invalid by the datasheet)
    r2 = list(regs); r2[0x03] = 0x00; d2 = decode(r2); assert "year" not in d2 and edge_offset_ms(d2, w) is None
    # tracking: second only, offset wraps mod 60 (edge at :59.95 marking second 0 -> -50 ms, not +59.95 s)
    r3 = [0] * 16; r3[0x02] = 0x01; r3[0x03] = 0x81 | 0x02; r3[0x09] = 0x00
    d3 = decode(r3); assert d3["tracking"] and d3["antenna"] == 2 and "year" not in d3
    assert edge_offset_ms(d3, 1_000_000_019.95) == -50.0, edge_offset_ms(d3, 1_000_000_019.95)  # 1e9+19.95 = :59.95

    class FakeBus:
        def __init__(self, script): self.script, self.writes, self.n = script, [], 0
        def write(self, reg, val): self.writes.append((reg, val))
        def read(self, reg, n=1):
            r = self.script[min(self.n, len(self.script) - 1)]; self.n += 1; return bytes(r)
    class FakeGPIO:
        def __init__(self, edges): self.edges, self.en_hist, self.lvl = list(edges), [], 1
        def en(self, high): self.en_hist.append(bool(high))
        def irq_level(self): return 1
        def wait_falling(self, timeout_s):
            if not self.edges: return None
            t = self.edges.pop(0); return (t, t, "fake")
    fail = [0] * 16; fail[0x02] = 0x04                                             # CYCLE_COMPLETE, no RX_OK
    # FIRED: two failed minutes then a success -> rx_ok, cycles_failed 2, EN left LOW, START 0x01 then stop 0x00
    b, g = FakeBus([fail, fail, regs]), FakeGPIO([w - 120, w - 60, w + 0.031])
    rec = attempt(b, g, sleep=lambda s: None, now=lambda: w)
    assert rec["result"] == "rx_ok" and rec["cycles_failed"] == 2 and rec["offset_ms"] == 31.0, rec
    assert b.writes[0] == (0x00, 0x01) and b.writes[-1] == (0x00, 0x00) and g.en_hist[-1] is False, (b.writes, g.en_hist)
    # FIRED: no edge at all (no signal, dead module) -> timeout, still EN LOW and START cleared
    b, g = FakeBus([fail]), FakeGPIO([])
    rec = attempt(b, g, timeout_s=0.01, sleep=lambda s: None, now=lambda: w)
    assert rec["result"] == "timeout" and g.en_hist[-1] is False and b.writes[-1] == (0x00, 0x00), rec
    # FIRED: antenna-2-only frame uses 0x03; tracking on antenna 1 uses 0x15 and a failed track stops at once
    b, g = FakeBus([regs]), FakeGPIO([w]); attempt(b, g, antenna="2", sleep=lambda s: None, now=lambda: w)
    assert b.writes[0] == (0x00, 0x03)
    b, g = FakeBus([fail]), FakeGPIO([w]); rec = attempt(b, g, mode="track", antenna="1", sleep=lambda s: None, now=lambda: w)
    assert b.writes[0] == (0x00, 0x15) and rec["result"] == "track_failed", rec
    # FIRED: an exception mid-attempt still leaves EN LOW
    class BadBus(FakeBus):
        def write(self, reg, val):
            if val: raise OSError("I2C NAK")
            super().write(reg, val)
    b, g = BadBus([regs]), FakeGPIO([w])
    try:
        attempt(b, g, sleep=lambda s: None, now=lambda: w); assert False, "expected the NAK to propagate"
    except OSError:
        pass
    assert g.en_hist[-1] is False
    print("es100 selftest OK -- BCD decode (datasheet examples), RX_OK gating, tracking mod-60 offset, retry-until-RX_OK,"
          " timeout, antenna/track control words, EN left LOW on success, timeout and fault")


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", nargs="?", choices=("probe", "run"))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--bus", type=int, default=1); ap.add_argument("--addr", type=lambda s: int(s, 0), default=ADDR)
    ap.add_argument("--en", type=int, default=17); ap.add_argument("--irq", type=int, default=27)
    ap.add_argument("--chip", default=None, help="gpiochip device (default: the first that grants the lines)")
    ap.add_argument("--mode", choices=("frame", "track"), default="frame")
    ap.add_argument("--antenna", choices=("both", "1", "2", "both2first"), default="both")
    ap.add_argument("--timeout", type=float, default=400.0, help="seconds per attempt (frame: ~134 s per minute tried)")
    ap.add_argument("--loop", action="store_true", help="repeat attempts until interrupted")
    ap.add_argument("--gap", type=float, default=5.0, help="seconds between attempts in --loop")
    ap.add_argument("--out", default=None, help="JSONL log (default ~/es100/es100-<UTC date>.jsonl)")
    a = ap.parse_args()
    if a.selftest:
        _selftest(); return
    if not a.cmd:
        ap.print_help(); return
    if not os.path.exists(f"/dev/i2c-{a.bus}"):
        sys.exit(f"/dev/i2c-{a.bus} missing: enable I2C (raspi-config, or dtparam=i2c_arm=on) and reboot")
    out = a.out or os.path.expanduser(time.strftime("~/es100/es100-%Y%m%d.jsonl", time.gmtime()))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    bus, gpio = I2C(a.bus, a.addr), GPIO(a.en, a.irq, a.chip)
    host = socket.gethostname()
    try:
        if a.cmd == "probe":
            gpio.en(True); time.sleep(0.05)
            r = list(bus.read(0x00, 16)); gpio.en(False)
            print(json.dumps({"host": host, "probe": True, "gpio": gpio.kind, "chip": gpio.chip, "device_id": r[0x0D],
                              "regs": r, "irq_level_idle": gpio.irq_level()}))
            return
        with open(out, "a") as f:
            f.write(json.dumps({"ev": "start", "host": host, "t": round(time.time(), 3), "gpio": gpio.kind, "chip": gpio.chip,
                                "bus": a.bus, "en": a.en, "irq": a.irq, "mode": a.mode, "antenna": a.antenna,
                                "clock": clock_note()}) + "\n"); f.flush()
            while True:
                rec = attempt(bus, gpio, a.mode, a.antenna, a.timeout)
                rec["host"] = host
                f.write(json.dumps(rec) + "\n"); f.flush()
                print(json.dumps({k: rec.get(k) for k in ("result", "antenna", "second", "minute", "hour", "offset_ms",
                                                           "cycles_failed")}), flush=True)
                if not a.loop:
                    break
                time.sleep(a.gap)
    except KeyboardInterrupt:
        pass
    finally:
        gpio.close(); bus.close()


if __name__ == "__main__":
    main()
