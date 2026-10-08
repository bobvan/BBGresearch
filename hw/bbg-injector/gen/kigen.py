"""Label-connected KiCad 9 schematic generator.

Every pin gets a net label at its connection point (or a no-connect flag), so connectivity is
defined entirely by the net map in the design script and checked by kicad-cli ERC. Symbols are
copied from the stock KiCad libraries (flattening `extends`) or from the project's own library,
and written into the project's local library so the project opens identically anywhere.
"""
import copy
import os
import uuid as _uuid

from sexp import Sym, parse, dump, find, find1

STOCK = '/usr/share/kicad/symbols'
GRID = 1.27


def uid():
    return str(_uuid.uuid4())


def snap(v, g=2.54):
    return round(round(v / g) * g, 4)


class Lib:
    def __init__(self):
        self.cache = {}

    def _load(self, path):
        if path not in self.cache:
            tree = parse(open(path).read())[0]
            self.cache[path] = {e[1]: e for e in find(tree, 'symbol')}
        return self.cache[path]

    def get(self, libname, name, local_path=None):
        """Return a flattened symbol S-expr named `name`."""
        path = local_path if local_path else os.path.join(STOCK, libname + '.kicad_sym')
        syms = self._load(path)
        sym = copy.deepcopy(syms[name])
        ext = find1(sym, 'extends')
        if ext is None:
            return sym
        base = self.get(libname, ext[1], local_path)
        out = [Sym('symbol'), name]
        derived_props = {p[1]: p for p in find(sym, 'property')}
        for e in base[2:]:
            if isinstance(e, list) and e and e[0] == 'property' and e[1] in derived_props:
                out.append(derived_props.pop(e[1]))
            elif isinstance(e, list) and e and e[0] == 'symbol':
                sub = copy.deepcopy(e)
                sub[1] = name + sub[1][len(base[1]):]
                out.append(sub)
            else:
                out.append(copy.deepcopy(e))
        # insert any derived-only properties before the first sub-symbol
        idx = next(i for i, e in enumerate(out) if isinstance(e, list) and e and e[0] == 'symbol')
        for p in derived_props.values():
            out.insert(idx, p)
            idx += 1
        return out


def pins_of(sym, unit):
    """[(number, name, etype, x, y)] for unit `unit` (plus unit-0 common pins), body style 1."""
    res = []
    base = sym[1]
    for sub in find(sym, 'symbol'):
        tail = sub[1][len(base) + 1:]
        u, s = (int(v) for v in tail.split('_'))
        if u not in (0, unit) or s not in (0, 1):
            continue
        for p in find(sub, 'pin'):
            at = find1(p, 'at')
            num = find1(p, 'number')[1]
            nm = find1(p, 'name')[1]
            res.append((num, nm, str(p[1]), float(at[1]), float(at[2])))
    return res


def set_prop(sym, key, val):
    for p in find(sym, 'property'):
        if p[1] == key:
            p[2] = val
            return


class Sheet:
    def __init__(self, project, title, rev, date, comments, paper='A1'):
        self.project = project
        self.title, self.rev, self.date, self.comments, self.paper = title, rev, date, comments, paper
        self.root = uid()
        self.libsyms = {}      # local name -> flattened symbol
        self.items = []
        self.netpins = {}      # net -> [(ref, pin)]
        self.flag_n = 0
        self.bom = []

    def use(self, lib, libname, name, local=None, alias=None):
        alias = alias or name
        if alias not in self.libsyms:
            s = lib.get(libname, name, local)
            s[1] = alias
            # rename sub-symbols to the alias
            for sub in find(s, 'symbol'):
                sub[1] = alias + sub[1][len(name):] if sub[1].startswith(name) else sub[1]
            self.libsyms[alias] = s
        return alias

    def place(self, alias, ref, value, x, y, nets, unit=1, footprint=None, dnp=False,
              nc_ok=(), note=None, in_bom=True):
        sym = self.libsyms[alias]
        x, y = snap(x), snap(y)
        pins = pins_of(sym, unit)
        props = []
        fp = footprint if footprint is not None else next(
            (p[2] for p in find(sym, 'property') if p[1] == 'Footprint'), '')
        props.append([Sym('property'), 'Reference', ref, [Sym('at'), x, y - 5.08, 0],
                      [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]])
        props.append([Sym('property'), 'Value', value, [Sym('at'), x, y + 5.08, 0],
                      [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]])
        props.append([Sym('property'), 'Footprint', fp, [Sym('at'), x, y, 0],
                      [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('hide'), Sym('yes')]]])
        props.append([Sym('property'), 'Datasheet', '', [Sym('at'), x, y, 0],
                      [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('hide'), Sym('yes')]]])
        if note:
            props.append([Sym('property'), 'Note', note, [Sym('at'), x, y, 0],
                          [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('hide'), Sym('yes')]]])
        node = [Sym('symbol'), [Sym('lib_id'), 'bbg:' + alias], [Sym('at'), x, y, 0], [Sym('unit'), unit],
                [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('yes' if in_bom else 'no')],
                [Sym('on_board'), Sym('yes')], [Sym('dnp'), Sym('yes' if dnp else 'no')],
                [Sym('uuid'), uid()]] + props
        seen = set()
        for num, nm, et, px, py in pins:
            if num in seen:
                continue
            seen.add(num)
            node.append([Sym('pin'), num, [Sym('uuid'), uid()]])
        node.append([Sym('instances'), [Sym('project'), self.project,
                                        [Sym('path'), '/' + self.root, [Sym('reference'), ref], [Sym('unit'), unit]]]])
        self.items.append(node)
        used = set()
        for num, nm, et, px, py in pins:
            ax, ay = round(x + px, 4), round(y - py, 4)
            net = nets.get(num, nets.get(nm))
            key = (num, ax, ay)
            if key in used:
                continue
            used.add(key)
            if net is None:
                if et == 'no_connect':
                    continue
                if num not in nc_ok and nm not in nc_ok and nets.get('*NC') is not True:
                    raise KeyError('%s pin %s (%s) has no net and is not declared NC' % (ref, num, nm))
                self.items.append([Sym('no_connect'), [Sym('at'), ax, ay], [Sym('uuid'), uid()]])
            else:
                self.items.append([Sym('label'), net, [Sym('at'), ax, ay, 0],
                                   [Sym('effects'), [Sym('font'), [Sym('size'), 1.0, 1.0]],
                                    [Sym('justify'), Sym('left'), Sym('bottom')]], [Sym('uuid'), uid()]])
                self.netpins.setdefault(net, []).append((ref, num))
        if unit == 1 and in_bom:
            self.bom.append((ref, value, fp, dnp, note or ''))
        return pins

    def flag(self, alias, net, x, y):
        self.flag_n += 1
        ref = '#FLG%02d' % self.flag_n
        node = [Sym('symbol'), [Sym('lib_id'), 'bbg:' + alias], [Sym('at'), snap(x), snap(y), 0], [Sym('unit'), 1],
                [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('no')], [Sym('on_board'), Sym('yes')],
                [Sym('dnp'), Sym('no')], [Sym('uuid'), uid()],
                [Sym('property'), 'Reference', ref, [Sym('at'), snap(x), snap(y) + 2.54, 0],
                 [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('hide'), Sym('yes')]]],
                [Sym('property'), 'Value', 'PWR_FLAG', [Sym('at'), snap(x), snap(y) - 3.81, 0],
                 [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]],
                [Sym('property'), 'Footprint', '', [Sym('at'), snap(x), snap(y), 0],
                 [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('hide'), Sym('yes')]]],
                [Sym('property'), 'Datasheet', '', [Sym('at'), snap(x), snap(y), 0],
                 [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]], [Sym('hide'), Sym('yes')]]],
                [Sym('pin'), '1', [Sym('uuid'), uid()]],
                [Sym('instances'), [Sym('project'), self.project,
                                    [Sym('path'), '/' + self.root, [Sym('reference'), ref], [Sym('unit'), 1]]]]]
        self.items.append(node)
        self.items.append([Sym('label'), net, [Sym('at'), snap(x), snap(y), 0],
                           [Sym('effects'), [Sym('font'), [Sym('size'), 1.0, 1.0]],
                            [Sym('justify'), Sym('left'), Sym('bottom')]], [Sym('uuid'), uid()]])

    def text(self, s, x, y, size=2.0):
        self.items.append([Sym('text'), s, [Sym('exclude_from_sim'), Sym('no')], [Sym('at'), snap(x), snap(y), 0],
                           [Sym('effects'), [Sym('font'), [Sym('size'), size, size]], [Sym('justify'), Sym('left')]],
                           [Sym('uuid'), uid()]])

    def write(self, sch_path, lib_path):
        tb = [Sym('title_block'), [Sym('title'), self.title], [Sym('date'), self.date], [Sym('rev'), self.rev],
              [Sym('company'), 'BBGresearch']]
        for i, c in enumerate(self.comments, 1):
            tb.append([Sym('comment'), i, c])
        libs = [Sym('lib_symbols')]
        for alias, s in sorted(self.libsyms.items()):
            s2 = copy.deepcopy(s)
            s2[1] = 'bbg:' + alias
            libs.append(s2)
        doc = [Sym('kicad_sch'), [Sym('version'), 20250114], [Sym('generator'), 'bbg-gen'],
               [Sym('generator_version'), '9.0'], [Sym('uuid'), self.root], [Sym('paper'), self.paper], tb, libs]
        doc += self.items
        doc.append([Sym('sheet_instances'), [Sym('path'), '/', [Sym('page'), '1']]])
        doc.append([Sym('embedded_fonts'), Sym('no')])
        open(sch_path, 'w').write(dump(doc) + '\n')
        lib = [Sym('kicad_symbol_lib'), [Sym('version'), 20241209], [Sym('generator'), 'bbg-gen'],
               [Sym('generator_version'), '9.0']]
        for alias, s in sorted(self.libsyms.items()):
            lib.append(copy.deepcopy(s))
        open(lib_path, 'w').write(dump(lib) + '\n')


def box_symbol(name, left, right, ref='U', value=None, footprint='', pitch=2.54):
    """A rectangular symbol. left/right: lists of (number, name, etype) top to bottom; None = gap.
    Pin connection points sit on a 2.54 mm grid, 2.54 mm long pins."""
    n = max(len(left), len(right))
    h = (n + 1) * pitch
    w = 15.24
    top = h / 2

    def pin(num, nm, et, x, y, ang):
        return [Sym('pin'), Sym(et), Sym('line'), [Sym('at'), x, y, ang], [Sym('length'), 2.54],
                [Sym('name'), nm, [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]],
                [Sym('number'), num, [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]]]
    body = [Sym('symbol'), name + '_0_1',
            [Sym('rectangle'), [Sym('start'), -w / 2, top], [Sym('end'), w / 2, -top],
             [Sym('stroke'), [Sym('width'), 0.254], [Sym('type'), Sym('default')]], [Sym('fill'), [Sym('type'), Sym('background')]]]]
    pins = [Sym('symbol'), name + '_1_1']
    for i, p in enumerate(left):
        if p:
            pins.append(pin(p[0], p[1], p[2], -w / 2 - 2.54, round(top - (i + 1) * pitch, 4), 0))
    for i, p in enumerate(right):
        if p:
            pins.append(pin(p[0], p[1], p[2], w / 2 + 2.54, round(top - (i + 1) * pitch, 4), 180))

    def prop(k, v, y, hide=False):
        e = [Sym('effects'), [Sym('font'), [Sym('size'), 1.27, 1.27]]]
        if hide:
            e.append([Sym('hide'), Sym('yes')])
        return [Sym('property'), k, v, [Sym('at'), 0, y, 0], e]
    return [Sym('symbol'), name, [Sym('pin_names'), [Sym('offset'), 0.508]],
            [Sym('exclude_from_sim'), Sym('no')], [Sym('in_bom'), Sym('yes')], [Sym('on_board'), Sym('yes')],
            prop('Reference', ref, top + 1.27), prop('Value', value or name, -top - 1.27),
            prop('Footprint', footprint, 0, True), prop('Datasheet', '', 0, True), body, pins]
