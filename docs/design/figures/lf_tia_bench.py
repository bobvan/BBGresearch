"""Render the bench LF TIA schematic (docs/design/lf-tia-bench-build.md).
Needs: pip install schemdraw.   Run: python3 lf_tia_bench.py   -> lf-tia-bench.svg
(then, for a PDF: rsvg-convert -f pdf lf-tia-bench.svg -o lf-tia-bench.pdf)"""
import schemdraw
import schemdraw.elements as elm

U = 2.5
schemdraw.config(fontsize=11, unit=U)
with schemdraw.Drawing(file='lf-tia-bench.svg', show=False) as d:
    # ---------- stage 1: transimpedance amplifier ----------
    op1 = d.add(elm.Opamp(leads=True).label('U1A NE5532\n− 2, + 3, out 1', loc='center', ofst=(-0.15, 0), fontsize=8))
    d += elm.Line().left(U * 0.4).at(op1.in2)
    d += elm.Ground()
    d += elm.Line().left(U * 0.8).at(op1.in1)
    sn = d.add(elm.Dot().label('summing node', loc='bottom', ofst=(0.9, -0.1), fontsize=9))
    # feedback: Rf || Cf  (above)
    d += elm.Line().up(U * 0.9).at(sn.center)
    a = d.here
    d += elm.Resistor().right().tox(op1.out).label('Rf  10 kΩ')
    d += elm.Line().down().toy(op1.out)
    d += elm.Line().up(U * 0.9).at(a)
    d += elm.Capacitor().right().tox(op1.out).label('Cf  33 pF')
    d += elm.Line().down(U * 0.9)
    # ferrite rod: summing node -> rod -> (Cb || Rd) -> ground
    d += elm.Line().left(U * 1.6).at(sn.center)
    d += elm.Inductor2(loops=4).down().label('ferrite rod\n5–10 mH\nuntuned\nlead ≤ 1 m', loc='bottom', ofst=0.25, fontsize=9)
    d += elm.Line().down(U * 0.3)
    top = d.here
    d += elm.Capacitor().down().label('Cb  2.2 µF', loc='bottom')
    d += elm.Line().down(U * 0.2)
    bot = d.here
    d += elm.Ground()
    d += elm.Line().left(U * 1.0).at(top)
    d += elm.Resistor().down().toy(bot).label('Rd  10 kΩ', loc='top')
    d += elm.Line().right().tox(bot)
    # injection: INJ -> Cinj -> Rinj -> summing node (from below)
    d += elm.Line().down(U * 2.9).at(sn.center)
    d += elm.Resistor().right().label('Rinj  1 MΩ', loc='bottom')
    d += elm.Capacitor().right().label('Cinj  100 nF', loc='bottom')
    d += elm.Line().right(U * 0.3)
    d += elm.Dot(open=True).label('INJ (SMA)\ncomb + PPS', loc='bottom', fontsize=9)

    # ---------- stage 2: non-inverting x10.1, ~530 kHz roll-off ----------
    d += elm.Line().right(U * 0.5).at(op1.out)
    d += elm.Dot().label('TIA_OUT', loc='top', fontsize=9)
    d += elm.Line().right(U * 0.5)
    op2 = d.add(elm.Opamp(leads=True).flip().anchor('in2').label('U1B NE5532\n+ 5, − 6, out 7', loc='center', ofst=(-0.15, 0), fontsize=8))
    # with flip(): in2 (+) is on top, in1 (-) below
    d += elm.Line().left(U * 0.4).at(op2.in1)
    n2 = d.add(elm.Dot())
    d += elm.Line().down(U * 0.9)
    b = d.here
    d += elm.Resistor().right().tox(op2.out).label('Rf2  9.1 kΩ', loc='bottom')
    d += elm.Line().up().toy(op2.out)
    d += elm.Line().down(U * 0.9).at(b)
    d += elm.Capacitor().right().tox(op2.out).label('Cf2  33 pF', loc='bottom')
    d += elm.Line().up(U * 0.9)
    d += elm.Line().left(U * 0.7).at(n2.center)
    d += elm.Resistor().down().label('Rg  1 kΩ', loc='bottom')
    d += elm.Ground()
    # ---------- stage 3 (optional): AM low-pass, 4th-order Butterworth ~150 kHz, two unity-gain MFB sections ----------
    def mfb(start, r, c1, c2, name, pins, k):
        d.add(elm.Line().right(U * 0.3).at(start))
        d.add(elm.Resistor().right().label(f'R{k}1  {r}', loc='bottom', fontsize=9))
        a = d.add(elm.Dot())
        d.add(elm.Capacitor().down().at(a.center).label(f'C{k}1  {c1}', loc='top', fontsize=9))
        d.add(elm.Ground())
        d.add(elm.Resistor().right().at(a.center).label(f'R{k}3  {r}', loc='bottom', fontsize=9))
        op = d.add(elm.Opamp(leads=True).anchor('in1').label(f'{name} NE5532\n{pins}', loc='center', ofst=(-0.15, 0), fontsize=8))
        d.add(elm.Line().left(U * 0.3).at(op.in2))
        d.add(elm.Ground())
        d.add(elm.Line().up(U * 0.9).at(op.in1))
        d.add(elm.Capacitor().right().tox(op.out).label(f'C{k}2  {c2}', fontsize=9))
        d.add(elm.Dot())
        d.add(elm.Line().down().toy(op.out))
        d.add(elm.Line().up(U * 1.8).at(a.center))
        d.add(elm.Resistor().right().tox(op.out).label(f'R{k}2  {r}', fontsize=9))
        d.add(elm.Line().down(U * 0.9))
        return op.out
    o3 = mfb(op2.out, '3.0 kΩ', '560 pF', '220 pF', 'U2A', '− 2, + 3, out 1', 3)
    o4 = mfb(o3, '2.7 kΩ', '1.5 nF', '100 pF', 'U2B', '− 6, + 5, out 7', 4)
    # output
    d += elm.Resistor().right().at(o4).label('Ro  49.9 Ω')
    d += elm.Line().right(U * 0.3)
    d += elm.Dot(open=True).label('OUT (SMA)\n→ X310 LFRX', loc='bottom', fontsize=9)

    # ---------- notes ----------
    d += elm.Label().at((op1.in1[0] - U * 3.2, op1.in1[1] - U * 4.4)).label(
        'U1 = NE5532P (DIP-8): pin 8 = +9 V, pin 4 = −9 V (two 9 V batteries); 100 nF + 10 µF per rail at the chip.\n'
        'Gain 10 kΩ × 10.1 ≈ 101 kΩ (U2 adds none).  TIA corner 1/(2π·10k·33p) ≈ 480 kHz; stage-2 roll-off ≈ 530 kHz.\n'
        'Cb ‖ Rd is the DC block in the loop: without it the DC gain 1 + Rf/R(winding) rails the output.\n'
        'Functional build: any capacitor types.  Delay/tempco test (LF-4) only: Cf, Cf2 C0G; Cb film.\n'
        'U2 (optional, AM low-pass) = a second NE5532P on the same rails: two inverting unity-gain MFB sections, 4th-order\n'
        'Butterworth ~150 kHz (Q 0.53 / 1.29): −0.1 dB at 60 kHz, −0.4 dB at 100 kHz, −44 dB at 530 kHz, −66 dB at 1 MHz (ideal).\n'
        'Two inversions cancel.  Without U2, wire U1B pin 7 straight to Ro.  Filter caps: C0G/film for LF-4.',
        halign='left', fontsize=9)
