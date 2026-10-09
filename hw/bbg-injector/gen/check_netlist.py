#!/usr/bin/env python3
"""Check that KiCad reads the schematic's connectivity exactly as the generator intended.

ERC alone cannot catch a wrong net that is electrically legal, so this exports KiCad's own netlist
and compares it, net by net and pin by pin, with the net map in injector_rev2.py.
Run from this directory:  python3 check_netlist.py      (exit status 1 on any mismatch)
  --selftest  first renames two labels in a scratch copy and REQUIRES the check to fail there
              (house rule: a check that has never fired is not evidence).
"""
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)


def intended():
    g = runpy.run_path(os.path.join(HERE, 'injector_rev2.py'))
    return {n: sorted(list(p) for p in pins) for n, pins in g['S'].netpins.items()}


def kicad_nets(sch):
    out = os.path.join(tempfile.mkdtemp(), 'n.xml')
    subprocess.run(['kicad-cli', 'sch', 'export', 'netlist', '--format', 'kicadxml', '-o', out, sch],
                   check=True, capture_output=True)
    got = {}
    for n in ET.parse(out).getroot().iter('net'):
        nodes = sorted([x.get('ref'), x.get('pin')] for x in n.iter('node') if not x.get('ref').startswith('#'))
        if nodes:
            got[n.get('name').lstrip('/')] = nodes
    return got


def compare(want, got):
    bad = [k for k, v in want.items() if got.get(k) != v]
    extra = [k for k in got if k not in want and not k.startswith('unconnected')]
    return bad, extra


def main():
    want = intended()     # also regenerates the schematic from the script
    sch = os.path.join(PROJ, 'bbg-injector.kicad_sch')
    if '--selftest' in sys.argv:
        d = tempfile.mkdtemp()
        for f in os.listdir(PROJ):
            p = os.path.join(PROJ, f)
            (shutil.copytree if os.path.isdir(p) else shutil.copy)(p, os.path.join(d, f))
        bsch = os.path.join(d, 'bbg-injector.kicad_sch')
        t = open(bsch).read().replace('(label "XO_OUT"', '(label "XO_OUT_BROKEN"', 1)
        t = t.replace('(label "TAP_A"', '(label "TAP_B"', 1)
        open(bsch, 'w').write(t)
        bad, extra = compare(want, kicad_nets(bsch))
        if not bad:
            print('SELFTEST FAILED: the check did not fire on a deliberately broken copy')
            sys.exit(2)
        print('selftest: fired on the broken copy (%d nets mismatched) - OK' % len(bad))
    bad, extra = compare(want, kicad_nets(sch))
    print('intended nets %d, mismatches %d, unexpected nets %s' % (len(want), len(bad), extra or 'none'))
    for k in bad:
        print('  MISMATCH', k)
    sys.exit(1 if bad or extra else 0)


if __name__ == '__main__':
    main()
