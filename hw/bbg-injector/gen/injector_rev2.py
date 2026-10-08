#!/usr/bin/env python3
"""bbg-injector rev 2.0 — generator-agnostic injector board (Hardy, 2026-10-07).

Run from this directory:  python3 injector_rev2.py
Writes ../bbg-injector.kicad_sch, ../bbg-injector.kicad_sym and ../bom-rev2.csv.
Design record: docs/design/hat-and-injector-architecture.md (partition, interface)
and hw/bbg-injector/REV2-NOTES.md (what changed from rev 1.0 and why, defect by defect).
"""
import csv
import os

from kigen import Lib, Sheet

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
LOCAL_OLD = os.path.join(HERE, 'pe4312.kicad_sym')

L = Lib()
S = Sheet('bbg-injector', 'BBG Injector Board', '2.0', '2026-10-07', [
    'Generator-agnostic: PPS / COMB / LF_COMB / ADC_CLK arrive on u.FL as 3.3 V CMOS (i210 HAT, ClockMatrix or lab source)',
    'Antenna-side DSA per leg AHEAD of the taps: the comb is never attenuated with the signal',
    'LF: untuned TIA, single winding + gapped screen, VCM-referenced on +5V; ADC deferred to a breakout via J17',
    'Every PE4312 RF port at 0 VDC (datasheet note 3); comb/PPS DSAs power up at 31.5 dB, antenna DSAs at 0 dB',
], paper='A0')

# ---- symbols ----
R = S.use(L, 'Device', 'R')
C = S.use(L, 'Device', 'C')
Lx = S.use(L, 'Device', 'L')
FB = S.use(L, 'Device', 'FerriteBead')
COAX = S.use(L, 'Connector', 'Conn_Coaxial')
J2x8 = S.use(L, 'Connector_Generic', 'Conn_02x08_Odd_Even')
J1x2 = S.use(L, 'Connector_Generic', 'Conn_01x02')
J1x10 = S.use(L, 'Connector_Generic', 'Conn_01x10')
J1x14 = S.use(L, 'Connector_Generic', 'Conn_01x14')
EXP = S.use(L, 'Interface_Expansion', 'TCA9535PWR')
LDO = S.use(L, 'Regulator_Linear', 'TLV75533PDBV')
OPA = S.use(L, 'Amplifier_Operational', 'OPA1656ID')
EE = S.use(L, 'Memory_EEPROM', '24LC32')
SI = S.use(L, 'Oscillator', 'Si5351A-B-GT')
XO = S.use(L, 'Oscillator', 'ASE-xxxMHz')
DSA = S.use(L, None, 'PE4312', local=LOCAL_OLD)
FLAG = S.use(L, 'power', 'PWR_FLAG')

FP_R = 'bbg:R_0402_1005Metric'
FP_C = 'bbg:C_0402_1005Metric'
FP_C8 = 'bbg:C_0805_2012Metric'
FP_L = 'bbg:L_0603_1608Metric'
FP_L8 = 'bbg:L_0805_2012Metric'
FP_UFL = 'bbg:U.FL_Vertical'
FP_SMA = 'bbg:SMA_EdgeMount'
FP_DSA = 'bbg:QFN-20-1EP_4x4mm_P0.5mm_EP2.2x2.2mm'

refs = {}


def nref(p):
    refs[p] = refs.get(p, 0) + 1
    return '%s%d' % (p, refs[p])


def r(v, a, b, x, y, dnp=False, note=None, fp=FP_R):
    return S.place(R, nref('R'), v, x, y, {'1': a, '2': b}, footprint=fp, dnp=dnp, note=note)


def c(v, a, b, x, y, dnp=False, note=None, fp=FP_C):
    return S.place(C, nref('C'), v, x, y, {'1': a, '2': b}, footprint=fp, dnp=dnp, note=note)


def l(v, a, b, x, y, dnp=False, note=None, fp=FP_L):
    return S.place(Lx, nref('L'), v, x, y, {'1': a, '2': b}, footprint=fp, dnp=dnp, note=note)


def coax(v, net, x, y, fp=FP_UFL, dnp=False, note=None):
    return S.place(COAX, nref('J'), v, x, y, {'1': net, '2': 'GND'}, footprint=fp, dnp=dnp, note=note)


def dsa(ref_note, rf1, rf2, le, x, y, power_up_db):
    """PE4312 in serial mode. Power-up state = the C pins (datasheet 'Power-up control settings').
    C16 and Data take a 10k series resistor (datasheet Table 9 note 1)."""
    lvl = '+3V3' if power_up_db == 31.5 else 'GND'
    ref = nref('U')
    c16 = 'DSA_C16_' + ref
    dat = 'DSA_DATA_' + ref
    S.place(DSA, ref, 'PE4312C-Z', x, y, {
        '2': rf1, '14': rf2, '3': dat, '4': 'DSA_CLK', '5': le, '13': '+3V3',
        '6': '+3V3', '9': '+3V3', '10': 'GND', '11': 'GND', '18': 'GND', '12': 'GND', '21': 'GND',
        '1': c16, '15': lvl, '16': lvl, '17': lvl, '19': lvl, '20': lvl, '7': 'GND', '8': 'GND',
    }, footprint=FP_DSA, note=ref_note + '; power-up %.1f dB' % power_up_db)
    r('10k', c16, lvl, x + 38.1, y - 7.62, note='PE4312 note 1: series R at C16')
    r('10k', 'DSA_DATA', dat, x + 38.1, y + 12.7, note='PE4312 note 1: series R at Data')
    c('100n', '+3V3', 'GND', x + 58.42, y - 7.62)
    return ref


# ================= Block 1: ribbon, power, control  (y = 40) =================
y = 40
S.text('1  RIBBON / POWER / CONTROL  (interface: docs/design/hat-and-injector-architecture.md)', 20, y - 25)
S.place(J2x8, nref('J'), 'RIBBON_2x8_1.27', 30, y, {
    '1': '+5V_RAW', '2': '+5V_RAW', '3': 'GND', '4': 'GND', '5': 'SDA', '6': 'SCL', '7': 'GND', '8': 'INT_N',
    '9': 'ADC_SCLK', '10': 'ADC_CS', '11': 'ADC_SDO_A', '12': 'ADC_SDO_B', '13': 'GND', '14': 'ADC_SDI',
    '15': 'RESET_N', '16': 'GND'}, footprint='bbg:PinHeader_2x08_P1.27mm_Vertical')
S.place(FB, nref('FB'), '600R@100MHz', 80, y, {'1': '+5V_RAW', '2': '+5V_F'}, footprint=FP_L)
c('10u', '+5V_RAW', 'GND', 100, y, fp=FP_C8)
c('10u', '+5V_F', 'GND', 120, y, fp=FP_C8)
c('100n', '+5V_F', 'GND', 140, y)
S.place(LDO, nref('U'), 'TLV75533PDBV', 170, y, {'IN': '+5V_F', 'EN': '+5V_F', 'GND': 'GND', 'OUT': '+3V3'}, footprint='bbg:SOT-23-5',
        note='3.3 V for DSAs (VDD 2.3-5.5 V), expander, EEPROM, Si5351, XO')
c('1u', '+5V_F', 'GND', 200, y)
c('1u', '+3V3', 'GND', 220, y)
c('100n', '+3V3', 'GND', 240, y)
r('4k7', 'SDA', '+3V3', 260, y, dnp=True, note='I2C pull-ups live on the HAT; fit only if run stand-alone')
r('4k7', 'SCL', '+3V3', 280, y, dnp=True, note='I2C pull-ups live on the HAT; fit only if run stand-alone')
S.flag(FLAG, '+5V_RAW', 300, y)
S.flag(FLAG, '+5V_F', 315, y)
S.flag(FLAG, 'GND', 330, y)

y = 95
exp = {'VCC': '+3V3', 'GND': 'GND', 'SDA': 'SDA', 'SCL': 'SCL', '~{INT}': 'INT_N', 'A0': 'GND', 'A1': 'GND',
       'A2': 'GND', 'P00': 'DSA_CLK', 'P01': 'DSA_DATA', 'P02': 'LE_COMB', 'P03': 'LE_PPS', 'P04': 'LE_ANT_A',
       'P05': 'LE_ANT_B', 'P06': 'XO_EN', 'P07': 'GPIO_P07'}
for i in range(8):
    exp['P1%d' % i] = 'GPIO_P1%d' % i
S.place(EXP, nref('U'), 'TCA9535PWR', 40, y, exp, footprint='bbg:TSSOP-24_4.4x7.8mm_P0.65mm', note='I2C 0x20; drives every DSA serial line, LE and XO_EN')
c('100n', '+3V3', 'GND', 80, y - 15)
S.place(EE, nref('U'), '24LC32A', 120, y, {'A0': 'GND', 'A1': 'GND', 'A2': 'GND', 'VCC': '+3V3', 'GND': 'GND',
                                           'SDA': 'SDA', 'SCL': 'SCL', 'WP': 'GND'},
        footprint='bbg:SOIC-8_3.9x4.9mm_P1.27mm', note='I2C 0x50: board ID, rev, DSA delay tables, pad values as STEPPED')
c('100n', '+3V3', 'GND', 150, y - 15)
gp = {'%d' % (i + 1): 'GPIO_P1%d' % i for i in range(8)}
gp.update({'9': 'GPIO_P07', '10': 'GND'})
S.place(J1x10, nref('J'), 'SPARE_GPIO', 190, y, gp, footprint='bbg:PinHeader_1x10_P2.54mm_Vertical',
        note='bodge header: expander spares')

# ================= Block 2: comb path (y = 170) =================
y = 170
S.text('2  COMB: u.FL in -> 50R term (DNP) -> HP ~550 kHz -> LP ~1 GHz (bypassable) -> TP|0R|TP -> pi-pad -> DSA -> taps', 20, y - 25)
coax('COMB_IN', 'COMB_IN', 20, y)
r('49.9', 'COMB_IN', 'GND', 40, y, dnp=True, note='fit if the source expects a 50R load')
c('5n6', 'COMB_IN', 'COMB_HP', 60, y, note='HP with L: ~550 kHz (rev 1.0 values; passes MF comb lines)')
l('15u', 'COMB_HP', 'GND', 80, y, fp=FP_L8)
c('3p3', 'COMB_HP', 'GND', 100, y, note='LP 3rd-order Butterworth ~1 GHz: keeps comb off 1575 MHz, passes UHF TV (rev 1.0 LP was ~700 MHz)')
l('15n', 'COMB_HP', 'COMB_LP', 120, y, note='replace with 0R and DNP the 3p3 caps to bypass the LP')
c('3p3', 'COMB_LP', 'GND', 140, y)
coax('TP_COMB_A', 'COMB_LP', 160, y, note='test point A (test-points-and-bodge-provisions.md)')
r('0', 'COMB_LP', 'COMB_PAD', 180, y, note='bodge 0R: remove to break the path / inject at B')
coax('TP_COMB_B', 'COMB_PAD', 200, y, note='test point B')
r('0', 'COMB_PAD', 'COMB_B', 220, y, note='pi-pad series (0R = no pad)')
r('DNP', 'COMB_PAD', 'GND', 240, y, dnp=True, note='pi-pad shunt')
r('DNP', 'COMB_B', 'GND', 260, y, dnp=True, note='pi-pad shunt')
dsa('comb DSA', 'COMB_B', 'COMB_ATT', 'LE_COMB', 300, y, 31.5)
y2 = y + 40
r('1k', 'COMB_ATT', 'TAP_A', 20, y2, note='comb tap, leg A')
r('1k', 'COMB_ATT', 'TAP_B', 40, y2, note='comb tap, leg B')
r('DNP', 'COMB_ATT', 'TAP_A', 60, y2, dnp=True, note='parallel tap footprint (acceptance: depopulate)')
r('DNP', 'COMB_ATT', 'TAP_B', 80, y2, dnp=True, note='parallel tap footprint')
c('10p', 'COMB_PAD', 'UHF_HP', 110, y2, dnp=True, note='UHF-only branch (field req 4): HP ahead of the comb DSA, higher level into leg B only')
r('DNP', 'UHF_HP', 'TAP_B', 130, y2, dnp=True, note='UHF branch tap; value set on the bench')

# ================= Block 3: PPS path (y = 260) =================
y = 260
S.text('3  PPS: u.FL in -> 50R term (DNP) -> DC block (PE4312 RF ports must be 0 VDC) -> pi-pad -> DSA -> taps', 20, y - 25)
coax('PPS_IN', 'PPS_IN', 20, y)
r('49.9', 'PPS_IN', 'GND', 40, y, dnp=True)
c('100n', 'PPS_IN', 'PPS_AC', 60, y, note='DC block: rev 1.0 put the PPS DC level on the DSA RF port')
r('0', 'PPS_AC', 'PPS_B', 80, y, note='pi-pad series')
r('DNP', 'PPS_AC', 'GND', 100, y, dnp=True)
r('DNP', 'PPS_B', 'GND', 120, y, dnp=True)
dsa('PPS DSA', 'PPS_B', 'PPS_ATT', 'LE_PPS', 160, y, 31.5)
r('1k', 'PPS_ATT', 'TAP_A', 240, y, note='PPS tap, leg A')
r('1k', 'PPS_ATT', 'TAP_B', 260, y, note='PPS tap, leg B')
r('DNP', 'PPS_ATT', 'TAP_A', 280, y, dnp=True)
r('DNP', 'PPS_ATT', 'TAP_B', 300, y, dnp=True)

# ================= Block 4: RF legs (y = 330, 400) =================
for k, (leg, yy, what) in enumerate((('A', 330, 'L: direct-sampling MF/HF dongle'), ('B', 400, 'U: tuner VHF/UHF dongle'))):
    S.text('4%s  LEG %s (%s): ANT -> DC block -> antenna-side DSA -> leg filter -> tap -> DC block -> SDR' % ('ab'[k], leg, what), 20, yy - 25)
    coax('ANT_' + leg, 'ANT_' + leg, 20, yy, fp=FP_SMA, note='to the enclosure wall')
    c('100n', 'ANT_' + leg, 'ANT_%s_DC' % leg, 40, yy, note='0 VDC at the DSA; blocks an external antenna bias')
    dsa('antenna-side DSA leg ' + leg + ' (PE4312 spec 1 MHz-4 GHz: below 1 MHz unspecified)',
        'ANT_%s_DC' % leg, 'LEG_%s_ATT' % leg, 'LE_ANT_' + leg, 80, yy, 0.0)
    coax('TP_LEG_' + leg, 'LEG_%s_ATT' % leg, 160, yy, note='test point after the antenna DSA')
    r('0', 'LEG_%s_ATT' % leg, 'TAP_' + leg, 180, yy,
      note='leg filter SERIES: 0R, or a cap for a high-pass (rev 1.0 FoB1 U leg: 15 pF)')
    l('DNP', 'TAP_' + leg, 'GND', 200, yy, dnp=True, note='leg filter SHUNT: L for a 2nd-order HP, or pad')
    c('100n', 'TAP_' + leg, 'SDR_' + leg, 220, yy, note='0 VDC on the tap network; blocks the SDR bias-tee (no active-antenna feed through this board)')
    coax('SDR_' + leg, 'SDR_' + leg, 240, yy, note='to the dongle')
    coax('SDR_%s_SMA' % leg, 'SDR_' + leg, 260, yy, fp=FP_SMA, dnp=True, note='alternate SMA')

# ================= Block 5: SDR clock, all DNP (y = 470) =================
y = 470
S.text('5  SDR CLOCK (DNP until a dongle with an external-clock input is proven): REF_25M -> Si5351A -> 28.8 MHz x (1 + ~3 ppm)', 20, y - 25)
coax('REF_25M', 'REF_25M', 20, y, dnp=True)
r('49.9', 'REF_25M', 'GND', 40, y, dnp=True)
c('100n', 'REF_25M', 'SI_XA', 60, y, dnp=True, note='XA driven by an external clock: ASSUMED supported, verify in the Si5351 datasheet/AN619')
S.place(SI, nref('U'), 'Si5351A-B-GT', 100, y, {'VDD': '+3V3', 'VDDO': '+3V3', 'GND': 'GND', 'XA': 'SI_XA',
                                                'SCL': 'SCL', 'SDA': 'SDA', 'CLK0': 'SI_CLK0', 'CLK1': 'SI_CLK1',
                                                'CLK2': 'SI_CLK2'}, footprint='bbg:MSOP-10_3x3mm_P0.5mm', dnp=True, nc_ok=('XB',),
        note='I2C 0x60; INTEGER chains only, or it manufactures deterministic PM')
c('100n', '+3V3', 'GND', 130, y - 15, dnp=True)
for i, (net, name) in enumerate((('SI_CLK0', 'SDR_CLK_A'), ('SI_CLK1', 'SDR_CLK_B'), ('SI_CLK2', 'SPARE_CLK'))):
    r('33', net, name, 160 + 40 * i, y, dnp=True)
    coax(name, name, 180 + 40 * i, y, dnp=True)

# ================= Block 6: LF front end (y = 540, 620) =================
y = 540
S.text('6  LF SDR FRONT END: loopstick (single winding + gapped screen) -> TIA @ VCM -> RC ~340 kHz -> follower -> J17 (ADC breakout)', 20, y - 25)
r('10k', '+5V_F', 'VCM', 20, y)
r('10k', 'VCM', 'GND', 40, y)
c('10u', 'VCM', 'GND', 60, y, fp=FP_C8)
c('100n', 'VCM', 'GND', 80, y)
for k, ax in enumerate('AB'):
    yy = y + 0 if k == 0 else y + 45
    xx = 110
    S.place(J1x2, nref('J'), 'LOOP_' + ax, xx, yy, {'1': 'LOOP_' + ax, '2': 'VCM'},
            footprint='bbg:PinHeader_1x02_P2.54mm_Vertical', note='winding to the TIA summing node; return to VCM')
    S.place(OPA, 'U9', 'OPA1656ID', xx + 30, yy, {'+': 'VCM', '-': 'LOOP_' + ax, '~': 'TIA_' + ax}, unit=k + 1, footprint='bbg:SOIC-8_3.9x4.9mm_P1.27mm')
    r('100k', 'TIA_' + ax, 'LOOP_' + ax, xx + 55, yy, note='TIA gain; set by LF-4')
    c('2p2', 'TIA_' + ax, 'LOOP_' + ax, xx + 75, yy,
      note='TIA feedback C: 723 kHz with 100k (rev 1.0 10p gave 159 kHz, too close to 100 kHz); set by LF-4')
    r('1M', 'LF_COMB_AC', 'LOOP_' + ax, xx + 95, yy, dnp=True, note='LF comb current injection (arm B)')
    r('1M', 'PPS_AC', 'LOOP_' + ax, xx + 115, yy, dnp=True, note='PPS current injection (arm B)')
    r('1k', 'TIA_' + ax, 'AA_' + ax, xx + 135, yy, note='anti-alias RC ~340 kHz (rev 1.0: 2k2/1n = 72 kHz, below eLoran)')
    c('470p', 'AA_' + ax, 'GND', xx + 155, yy, note='C0G')
    S.place(OPA, 'U10', 'OPA1656ID', xx + 185, yy, {'+': 'AA_' + ax, '-': 'LF_' + ax, '~': 'LF_' + ax}, unit=k + 1, footprint='bbg:SOIC-8_3.9x4.9mm_P1.27mm',
            note='follower (rev 1.0 U5 was miswired)')
S.place(OPA, 'U9', 'OPA1656ID', 360, y, {'V+': '+5V_F', 'V-': 'GND'}, unit=3, footprint='bbg:SOIC-8_3.9x4.9mm_P1.27mm')
S.place(OPA, 'U10', 'OPA1656ID', 380, y, {'V+': '+5V_F', 'V-': 'GND'}, unit=3, footprint='bbg:SOIC-8_3.9x4.9mm_P1.27mm')
c('100n', '+5V_F', 'GND', 400, y)
c('100n', '+5V_F', 'GND', 420, y)
refs['U'] = max(refs.get('U', 0), 10)

y = 640
coax('LF_COMB_IN', 'LF_COMB_IN', 20, y, note='6.4 kHz LF comb (DNP chain until the LF PoC decides)')
c('100n', 'LF_COMB_IN', 'LF_COMB_AC', 40, y, note='AC couple into the 1M injection resistors')
coax('ADC_CLK_IN', 'ADC_CLK_IN', 70, y, dnp=True, note='arm A: PHC- or ClockMatrix-derived ADC clock from the HAT')
r('0', 'ADC_CLK_IN', 'ADC_CLK', 90, y, dnp=True, note='fit for arm A')
S.place(XO, nref('Y'), 'XO (rate per LF PoC)', 120, y, {'EN': 'XO_EN', 'Vdd': '+3V3', 'GND': 'GND', 'OUT': 'XO_OUT'},
        footprint='bbg:Oscillator_SMD_3.2x2.5mm_4Pin', note='arm B: free-running ADC clock')
c('100n', '+3V3', 'GND', 145, y - 15)
r('0', 'XO_OUT', 'ADC_CLK', 160, y, note='fit for arm B (default)')
lf = {'1': 'LF_A', '2': 'LF_B', '3': 'VCM', '4': 'GND', '5': 'ADC_CLK', '6': 'ADC_SCLK', '7': 'ADC_CS',
      '8': 'ADC_SDO_A', '9': 'ADC_SDO_B', '10': 'ADC_SDI', '11': 'RESET_N', '12': '+5V_F', '13': '+3V3', '14': 'GND'}
S.place(J1x14, nref('J'), 'LF_TO_ADC', 200, y, lf, footprint='bbg:PinHeader_1x14_P2.54mm_Vertical',
        note='ADC DEFERRED (REV2-NOTES): breakout/eval ADC; arm A needs CS/CNV driven by the clock edge, not the Pi SPI')

S.write(os.path.join(PROJ, 'bbg-injector.kicad_sch'), os.path.join(PROJ, 'bbg-injector.kicad_sym'))
with open(os.path.join(PROJ, 'bom-rev2.csv'), 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['ref', 'value', 'footprint', 'dnp', 'note'])
    for row in sorted(S.bom, key=lambda t: (t[0].rstrip('0123456789'), int(''.join(ch for ch in t[0] if ch.isdigit()) or 0))):
        w.writerow([row[0], row[1], row[2], 'DNP' if row[3] else '', row[4]])
singles = {n: p for n, p in S.netpins.items() if len(p) < 2}
print('nets:', len(S.netpins), ' single-pin nets:', singles or 'none')
