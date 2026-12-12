#!/usr/bin/env python3
"""A watermark (32 kHz comb + 1 Hz PPS) from a Raspberry Pi 5's RP1 PIO state machines.

STATUS: designed and SIMULATED only (Hardy, 2026-12-12). Never run on hardware. This file touches no hardware:
it assembles the two programs, proves their timing in a cycle-exact simulation (--selftest), and writes the C
header the loader (piowm_load.c) compiles against (--emit-header).

Clock: the PIO runs at clk_sys = 200 MHz (5 ns per cycle), from the Pi's 50 MHz crystal; clkdiv must be 1.

COMB state machine (side-set pin = comb): a square wave of 6250 cycles = 32,000 Hz exactly, 50 % duty.
  Every M-th period can be made ONE cycle (5 ns) longer or shorter: that is the frequency control.
  The mode is one delay field (D) in one instruction, chosen at load:
    D = 3  free-running, no slips          D = 2  slip LENGTHENS (slows the comb; for a FAST crystal)
    D = 4  slip SHORTENS (speeds the comb; for a SLOW crystal)
  Average rate offset = -/+ 1/(6250*M): M = 8 is 20 ppm, M = 1 is 160 ppm (the limit).
  The host changes M by writing M-1 to the TX FIFO; it takes effect at the next slip. An empty FIFO keeps M.
  Fine control means the host feeding a dithered sequence of M values (error diffusion); the edges then stay
  within about one 5 ns slip of the ideal, the same kind of sawtooth the i210's 8 ns tick gives.
PPS state machine (side-set pin = PPS, input pin = the comb pin): counts comb periods, high for H and low for
  32000-H, so the PPS follows the comb, slips included, at a fixed delay after a comb rising edge.
  The FIRST pulse after start is a transient (one comb period short): discard it.

Usage:  piowm.py --selftest        prove the timing in simulation (no hardware)
        piowm.py --emit-header     write piowm_programs.h beside this file
"""
import bisect
import sys

CYCLES_PER_HALF = 3125          # 200e6 / 64000
PERIODS_PER_SECOND = 32000
M32 = 0xFFFFFFFF

# ---- a minimal PIO assembler: side-set 1 (not optional), so 4 delay bits ---------------------------------
def _w(op, arg, side, delay=0):
    assert 0 <= delay <= 15 and side in (0, 1)
    return (op << 13) | (side << 12) | (delay << 8) | arg

def JMP(addr, side, cond="always", delay=0):
    c = {"always": 0, "!x": 1, "x--": 2, "!y": 3, "y--": 4}[cond]
    return _w(0, (c << 5) | addr, side, delay)

def WAIT_PIN(level, index, side, delay=0):
    return _w(1, (level << 7) | (1 << 5) | index, side, delay)

def PULL(side, block=True, delay=0):
    return _w(4, (1 << 7) | ((1 if block else 0) << 5), side, delay)

_R = {"pins": 0, "x": 1, "y": 2, "null": 3, "isr": 6, "osr": 7}
def MOV(dst, src, side, delay=0):
    return _w(5, (_R[dst] << 5) | _R[src], side, delay)

def NOP(side, delay=0):
    return MOV("y", "y", side, delay)

def comb_program(D):
    """D: 3 free-run, 2 lengthen, 4 shorten. Returns (words, wrap_target, wrap)."""
    assert D in (2, 3, 4)
    T = 2 + D                           # cycles of the normal tail; the high half is padded by the same
    p = [
        PULL(0),                        # 0  N  (delay-loop reload)
        MOV("isr", "osr", 0),           # 1
        PULL(0),                        # 2  M-1
        MOV("y", "osr", 0),             # 3  OSR keeps M-1
        MOV("x", "isr", 1, delay=T),    # 4  <- wrap target; comb RISES here
        JMP(5, 1, "x--"),               # 5  N+1 cycles
        MOV("x", "isr", 0),             # 6  comb FALLS here
        JMP(7, 0, "x--"),               # 7  N+1 cycles
        JMP(13, 0, "y--"),              # 8  normal period -> 13
        MOV("x", "osr", 0),             # 9  slip path: keep M-1 through an empty pull
        PULL(0, block=False),           # 10 new M-1 if the host sent one, else OSR <- X (unchanged)
        MOV("y", "osr", 0),             # 11
        JMP(4, 0),                      # 12 slip path is 5 cycles
        NOP(0, delay=D),                # 13 normal path is 2+D cycles; wraps to 4
    ]
    return p, 4, 13

def comb_N(D):
    return CYCLES_PER_HALF - 2 - (2 + D)

def pps_program():
    p = [
        PULL(0),                        # 0  L-1 (low periods)
        MOV("isr", "osr", 0),           # 1
        PULL(0),                        # 2  H-1 (high periods), stays in OSR
        MOV("x", "osr", 1),             # 3  <- wrap target; PPS RISES here
        WAIT_PIN(0, 0, 1),              # 4
        WAIT_PIN(1, 0, 1),              # 5
        JMP(4, 1, "x--"),               # 6
        MOV("x", "isr", 0),             # 7  PPS FALLS here
        WAIT_PIN(0, 0, 0),              # 8
        WAIT_PIN(1, 0, 0),              # 9
        JMP(8, 0, "x--"),               # 10 wraps to 3
    ]
    return p, 3, 10

# ---- a cycle-exact simulator of that subset ---------------------------------------------------------------
class SM:
    """Event-driven: self.t is the cycle in which the next instruction executes."""
    def __init__(self, prog, wrap_target, wrap, fifo, pin_in=None):
        self.p, self.wt, self.w = prog, wrap_target, wrap
        self.pc = 0; self.x = self.y = self.isr = self.osr = 0
        self.fifo = list(fifo); self.t = 0; self.pin = 0; self.edges = []   # (cycle, new level)
        self.pin_in = pin_in                                                # f(cycle) -> (level, next change)

    def _reg(self, name):
        return {"x": self.x, "y": self.y, "isr": self.isr, "osr": self.osr, "null": 0}[name]

    def step(self):
        ins = self.p[self.pc]
        op, side, delay, arg = ins >> 13, (ins >> 12) & 1, (ins >> 8) & 15, ins & 0xFF
        nxt = self.wt if self.pc == self.w else self.pc + 1
        t = self.t
        if op == 1:                                              # wait pin: side-set applies when it starts
            self._side(side, t)
            level = arg >> 7
            while True:
                cur, change = self.pin_in(t)
                if cur == level:
                    break
                t = change
            self.t = t + 1 + delay; self.pc = nxt; return
        self._side(side, t)
        dur = 1
        if op == 0:
            cond, addr = arg >> 5, arg & 31
            if cond == 0:
                nxt = addr
            elif cond == 2:
                if addr == self.pc and delay == 0:               # the delay loop, taken in one go
                    dur = self.x + 1; self.x = M32
                elif self.x != 0:
                    self.x -= 1; nxt = addr
                else:
                    self.x = M32
            elif cond == 4:
                if self.y != 0:
                    self.y -= 1; nxt = addr
                else:
                    self.y = M32
            else:
                raise NotImplementedError(cond)
        elif op == 4:
            block = (arg >> 5) & 1
            if self.fifo:
                self.osr = self.fifo.pop(0)
            elif block:
                raise RuntimeError("blocking pull on an empty FIFO")
            else:
                self.osr = self.x
        elif op == 5:
            dst, src = arg >> 5, arg & 7
            names = {v: k for k, v in _R.items()}
            val = self._reg(names[src])
            setattr(self, names[dst], val)
        else:
            raise NotImplementedError(op)
        self.t = t + dur + delay; self.pc = nxt

    def _side(self, level, t):
        if level != self.pin:
            self.pin = level; self.edges.append((t, level))

SYNC = 2    # the input synchroniser: a state machine sees a pin two cycles late

def run_comb(D, M, n_edges, pushes=()):
    """pushes: [(after_edge_count, value)] host writes to the TX FIFO, timed by comb edges."""
    prog, wt, w = comb_program(D)
    sm = SM(prog, wt, w, [comb_N(D), M - 1])
    pushes = sorted(pushes)
    while len(sm.edges) < n_edges:
        while pushes and len(sm.edges) >= pushes[0][0]:
            sm.fifo.append(pushes.pop(0)[1])
        sm.step()
    return sm.edges[:n_edges]

def run_pps(comb_edges, H, n_edges):
    times = [t for t, _ in comb_edges]
    def pin_in(t):
        i = bisect.bisect_right(times, t - SYNC) - 1
        cur = comb_edges[i][1] if i >= 0 else 0
        if i + 1 >= len(times):
            raise RuntimeError("comb edge list exhausted")
        return cur, times[i + 1] + SYNC
    prog, wt, w = pps_program()
    sm = SM(prog, wt, w, [PERIODS_PER_SECOND - H - 1, H - 1], pin_in)
    while len(sm.edges) < n_edges:
        sm.step()
    return sm.edges[:n_edges]

def selftest():
    # 1. free-running: every half-period exactly 3125 cycles, for more than two seconds
    e = run_comb(3, 1000, 64000 * 3 + 400)
    d = {b[0] - a[0] for a, b in zip(e, e[1:])}
    assert d == {CYCLES_PER_HALF}, d
    assert e[0][1] == 1
    # 2. PPS from that comb: one second = 200,000,000 cycles; width H periods; fixed delay after a comb rise
    H = 3200                                                    # 100 ms
    # (the FIRST pulse after start is a start-up transient, one comb period short: discard it)
    p = run_pps(e, H, 7)
    rises = [t for t, l in p if l == 1][1:]; falls = [t for t, l in p if l == 0][1:]
    assert len(rises) >= 3 and [b - a for a, b in zip(rises, rises[1:])] == [200_000_000] * (len(rises) - 1), rises
    assert falls[0] - rises[0] == H * 6250, falls[0] - rises[0]
    comb_rises = [t for t, l in e if l == 1]
    lag = {t - comb_rises[bisect.bisect_right(comb_rises, t) - 1] for t in rises}
    assert len(lag) == 1 and 0 < min(lag) < 8, lag
    pps_lag = min(lag)
    # 3. slips: one cycle longer (D=2) or shorter (D=4) every M-th period, all in the low half
    for D, sign in ((2, +1), (4, -1)):
        for M in (1, 2, 8, 9, 100):
            e = run_comb(D, M, 2 * M * 6 + 3)
            rs = [t for t, l in e if l == 1]
            periods = [b - a for a, b in zip(rs, rs[1:])]
            assert all(periods[i] == 6250 + (sign if (i + 1) % M == 0 else 0)
                       for i in range(len(periods))), (D, M, periods[:20])
            highs = {b[0] - a[0] for a, b in zip(e, e[1:]) if a[1] == 1}
            assert highs == {CYCLES_PER_HALF}, highs               # the high half never moves
    # 4. a new M from the host takes effect at the next slip and then holds
    e = run_comb(2, 4, 2 * 40, pushes=[(3, 7 - 1)])
    rs = [t for t, l in e if l == 1]
    periods = [b - a for a, b in zip(rs, rs[1:])]
    slips = [i for i, v in enumerate(periods) if v == 6251]
    assert slips[:4] == [3, 10, 17, 24], slips                     # first slip on M=4, then every 7
    # 5. the PPS follows a slipping comb: one second is 32000 periods, slips included
    M = 8
    e = run_comb(2, M, 64000 * 3 + 400)
    p = run_pps(e, H, 7)
    rises = [t for t, l in p if l == 1][1:]
    assert rises[1] - rises[0] == 200_000_000 + PERIODS_PER_SECOND // M, rises[1] - rises[0]
    # 6. the programs fit together in the 32-instruction memory
    n = len(comb_program(3)[0]) + len(pps_program()[0])
    assert n <= 32, n
    print("selftest OK: 6 checks; comb+PPS use %d of 32 instructions; PPS rises %d cycles (%d ns) after a comb "
          "rising edge" % (n, pps_lag, pps_lag * 5))

def emit_header(path):
    out = ["// Generated by piowm.py --emit-header. Do not edit.",
           "// UNTESTED ON HARDWARE (2026-12-12): simulated only.", "#include <stdint.h>", ""]
    for D, name in ((3, "free"), (2, "lengthen"), (4, "shorten")):
        prog, wt, w = comb_program(D)
        out.append("static const uint16_t piowm_comb_%s[] = { %s };" % (name, ", ".join("0x%04x" % x for x in prog)))
        out.append("#define PIOWM_COMB_%s_N %d" % (name.upper(), comb_N(D)))
    prog, wt, w = comb_program(3)
    out += ["#define PIOWM_COMB_LEN %d" % len(prog), "#define PIOWM_COMB_WRAP_TARGET %d" % wt,
            "#define PIOWM_COMB_WRAP %d" % w, ""]
    prog, wt, w = pps_program()
    out.append("static const uint16_t piowm_pps[] = { %s };" % ", ".join("0x%04x" % x for x in prog))
    out += ["#define PIOWM_PPS_LEN %d" % len(prog), "#define PIOWM_PPS_WRAP_TARGET %d" % wt,
            "#define PIOWM_PPS_WRAP %d" % w, "#define PIOWM_PERIODS_PER_SECOND %d" % PERIODS_PER_SECOND, ""]
    open(path, "w").write("\n".join(out))
    print("wrote", path)

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif "--emit-header" in sys.argv:
        import os
        emit_header(os.path.join(os.path.dirname(os.path.abspath(__file__)), "piowm_programs.h"))
    else:
        print(__doc__)
