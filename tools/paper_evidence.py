#!/usr/bin/env python3
"""paper_evidence -- build a paper's EVIDENCE INDEX from its claim register (the lead, 2026-10-30, Bob's request: separate
the measurements that substantiate a paper's claims from the rest, and give each paper one pointer to them).

Measurement pages are NOT moved: docs/measurements/ stays the single home of every result with its conditions (204 pages,
~130 in-repo and ~65 memory references would break, and a page's role changes as the papers change). Instead this reads
`docs/papers/<paper>/claim-register.md`, takes every measurement page each claim cites, and writes
`docs/papers/<paper>/evidence.md`: claim -> status -> the pages it rests on.  It REFUSES a claim that cites a page which
does not exist, and FLAGS a supporting page that docs/measurements/README.md marks as retracted or superseded.

usage: paper_evidence.py PAPER [--check]      (--check: report problems, write nothing; exit 1 if any)
       paper_evidence.py --selftest"""
import os, re, sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MEAS = os.path.join(ROOT, "docs", "measurements")
PAGE_RE = re.compile(r"(?:docs/measurements/)?(\d{4}-\d{2}-\d{2}-[A-Za-z0-9_.-]+?\.md)")
DOC_RE = re.compile(r"(docs/(?:design|writeups|reference)/[A-Za-z0-9_./-]+?\.md)")          # a derivation's owner (Survey)
NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")


def numbers_in(cell):
    """The number tokens a claim's NUMBER cell asserts (>= 2 significant characters, so '1' or '2' alone are not tested),
    normalised: thousands commas dropped, unicode minus ignored."""
    out = set()
    for t in NUM_RE.findall(cell.replace("\u2212", "-")):
        t = t.replace(",", "")
        if len(t.replace(".", "")) >= 2: out.add(t)
    return out
STATUS_HEADINGS = {"established": "established", "bounded": "bounded", "open": "open", "retracted": "retracted"}


def split_cells(line):
    """Split a markdown table row on UNESCAPED pipes only (GLOSSARY, Symbols: a checker that splits on every pipe fires on
    exactly the rows that obeyed the escaping rule)."""
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def parse_register(text):
    """Yield (status, claim, pages) for every table row under a status heading (## Established / Bounded / Open / Retracted)."""
    status = None
    for line in text.splitlines():
        m = re.match(r"^(#{2,3})\s+(\w+)", line)
        if m:
            known = STATUS_HEADINGS.get(m.group(2).lower())
            if known: status = known
            elif m.group(1) == "##": status = None        # an unknown ## section is not claims (Caleb: Symbols, Reference-chain review)
            continue                                       # an unknown ### inherits its ## section's status
        if status is None or not line.startswith("|") or re.match(r"^\|\s*-", line):
            continue
        cells = split_cells(line)
        if not cells or cells[0].lower() in ("claim", ""):
            continue
        live = re.sub(r"~~.*?~~", "", line)                # a struck-through page is not support (Caleb)
        pages = sorted(set(PAGE_RE.findall(live)))
        docs = sorted(set(DOC_RE.findall(live)))
        derived = bool(re.search(r"\[D\]|\bderived\b", live, re.I))
        gap = bool(re.search(r"PROVENANCE GAP", live))
        yield status, cells[0], pages, docs, derived, gap, (cells[1] if len(cells) > 1 else "")


def retracted_pages(index_text):
    """Pages docs/measurements/README.md marks RETRACTED or SUPERSEDED in their row's status cell."""
    out = set()
    for line in index_text.splitlines():
        if not line.startswith("|"): continue
        cells = split_cells(line)
        if len(cells) < 3: continue
        pages = PAGE_RE.findall(cells[1])
        st = cells[-1]
        own = re.search(r"\b(retracted|superseded|withdrawn)\b", st, re.I)
        about_other = re.search(r"\b(earlier|previous|prior|an?)\b[^.|]{0,40}\b(retracted|superseded|withdrawn)\b", st, re.I)
        if pages and own and not about_other:          # the page's OWN status (Caleb): "retracts X" no longer hides "RETRACTED"
            out.update(pages)
    return out


def build(paper, root=ROOT):
    reg = os.path.join(root, "docs", "papers", paper, "claim-register.md")
    text = open(reg).read()
    idx_path = os.path.join(root, "docs", "measurements", "README.md")
    bad_pages = retracted_pages(open(idx_path).read()) if os.path.exists(idx_path) else set()
    rows, problems, warnings = [], [], []
    for status, claim, pages, docs, derived, gap, numcell in parse_register(text):
        flags = []
        if gap and status in ("established", "bounded"):    # an explicit marker wins over any page mention (Caleb)
            flags.append("PROVENANCE GAP (marked in the register)"); problems.append(f"[{status}] {claim[:60]}: marked PROVENANCE GAP")
        for p in pages:
            if not os.path.exists(os.path.join(root, "docs", "measurements", p)):
                flags.append(f"MISSING {p}"); problems.append(f"[{status}] {claim[:60]}: cites missing {p}")
            elif p in bad_pages and status in ("established", "bounded"):
                flags.append(f"RETRACTED? {p}"); problems.append(f"[{status}] {claim[:60]}: rests on {p}, marked retracted/superseded in the index")
        for d_ in docs:
            if not os.path.exists(os.path.join(root, d_)):
                flags.append(f"MISSING {d_}"); problems.append(f"[{status}] {claim[:60]}: cites missing {d_}")
        if not pages and status in ("established", "bounded"):
            if derived:
                flags.append("derived" + (": owned by " + ", ".join(docs) if docs else " (no dated page by construction)"))
            else:
                flags.append("no measurement page cited"); problems.append(f"[{status}] {claim[:60]}: cites no measurement page"
                                                                             + (" (a [D] row may cite its docs/design or docs/writeups owner)" if derived else ""))
        # does at least one cited page CARRY the claim's number?  A WARNING, not a problem: units and forms vary (Survey).
        nums = numbers_in(numcell)
        if nums and status in ("established", "bounded") and (pages or docs):
            texts = []
            for p in pages:
                fp = os.path.join(root, "docs", "measurements", p)
                if os.path.exists(fp): texts.append(open(fp, errors="replace").read().replace(",", ""))
            for d_ in docs:
                fp = os.path.join(root, d_)
                if os.path.exists(fp): texts.append(open(fp, errors="replace").read().replace(",", ""))
            if texts and not any(n in t for n in nums for t in texts):
                flags.append(f"NUMBER NOT FOUND in cited pages ({', '.join(sorted(nums))})")
                warnings.append(f"[{status}] {claim[:60]}: none of {sorted(nums)} appears in its cited pages")
        rows.append((status, claim, pages, flags))
    return rows, problems, warnings


def render(paper, rows):
    lines = [f"# Evidence index — {paper} paper", "",
             "**GENERATED by `tools/paper_evidence.py` from `claim-register.md`; do not edit by hand.** Every claim the paper",
             "makes, its status, and the measurement pages it rests on. The pages themselves stay in `docs/measurements/`, the",
             "single home of each result with its conditions. See `docs/papers/evidence/README.md` for how the paper cites this.", ""]
    for st in ("established", "bounded", "open", "retracted"):
        sel = [r for r in rows if r[0] == st]
        if not sel: continue
        lines += [f"## {st.capitalize()} ({len(sel)})", "", "| claim | measurement pages | flags |", "|---|---|---|"]
        for _, claim, pages, flags in sel:
            pl = "<br>".join(f"[{p}](../../measurements/{p})" for p in pages) or "—"
            lines.append(f"| {claim.replace('|', chr(92) + '|')} | {pl} | {'; '.join(flags)} |")
        lines.append("")
    return "\n".join(lines) + "\n"


def _selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "docs", "measurements")); os.makedirs(os.path.join(d, "docs", "papers", "x"))
        for p in ("2026-01-01-good.md", "2026-01-02-gone.md"):
            open(os.path.join(d, "docs", "measurements", p), "w").write("x 1 2 3 4")
        os.makedirs(os.path.join(d, "docs", "design"), exist_ok=True); open(os.path.join(d, "docs", "design", "deriv.md"), "w").write("the 77 result")
        open(os.path.join(d, "docs", "measurements", "README.md"), "w").write(
            "| Date | Result | Status |\n|---|---|---|\n| 2026-01-02 | [g](2026-01-02-gone.md) | **RETRACTED** |\n"
            "| 2026-01-01 | [k](2026-01-01-good.md) | measured; **retracts** an earlier [D] |\n"
            "| 2026-01-04 | [r](2026-01-04-both.md) | **RETRACTED**; it also **retracts** another |\n")
        open(os.path.join(d, "docs", "papers", "x", "claim-register.md"), "w").write(
            "## Established\n\n| claim | number | conditions | owner |\n|---|---|---|---|\n"
            "| fine claim | 1 | c | `docs/measurements/2026-01-01-good.md` |\n"
            "| leans on a retracted page | 2 | c | `2026-01-02-gone.md` |\n"
            "| cites a ghost | 3 | c | `docs/measurements/2026-01-03-ghost.md` |\n"
            "| an escaped \\| pipe stays one cell | 4 | c | `2026-01-01-good.md` |\n"
            "| a derivation | 77 | [D] from inputs | `docs/design/deriv.md` |\n"
            "| a citation without its number | **12.5 ns** | c | `2026-01-01-good.md` |\n"
            "| struck support only | 5 | c | ~~`2026-01-01-good.md`~~ |\n"
            "| marked gap | 6 | PROVENANCE GAP: only in a tool header | `2026-01-01-good.md` |\n"
            "| derived by construction | 8 | DERIVED | — |\n"
            "\n## Retracted\n\n| claim | number | conditions | owner |\n|---|---|---|---|\n| old | 9 | c | `2026-01-02-gone.md` |\n"
            "\n## Symbols\n\n| symbol | meaning | units | owner |\n|---|---|---|---|\n| f_comb | PEROUT | Hz | `2026-01-01-good.md` |\n")
        rows, probs, warns = build("x", d)
        assert len(rows) == 10, [r[1] for r in rows]                          # Symbols under an unknown ## is NOT a claim
        assert not [r for r in rows if r[1] == "f_comb"], rows
        assert "no measurement page cited" in [r for r in rows if r[1] == "struck support only"][0][3], rows   # struck page: not support
        assert any("PROVENANCE GAP" in f for r in rows if r[1] == "marked gap" for f in r[3]), rows
        assert [r for r in rows if r[1] == "derived by construction"][0][3][0].startswith("derived"), rows
        assert "2026-01-04-both.md" in retracted_pages(open(os.path.join(d, "docs", "measurements", "README.md")).read())
        assert [r for r in rows if r[1] == "a derivation"][0][3] == ["derived: owned by docs/design/deriv.md"], rows   # [D] + design owner: OK
        assert any("NUMBER NOT FOUND" in f for r in rows if r[1].startswith("a citation") for f in r[3]), rows      # FIRES: page lacks 12.5
        assert len(warns) == 1, warns
        assert len(probs) == 4, probs                                           # ghost, retracted, struck-only, gap
        assert any("MISSING 2026-01-03-ghost.md" in f for r in rows for f in r[3]), rows                 # FIRES on a ghost
        assert any("RETRACTED? 2026-01-02-gone.md" in f for r in rows if r[0] == "established" for f in r[3]), rows
        assert not [r for r in rows if r[0] == "retracted" and r[3]], rows          # a retracted CLAIM citing it: fine
        assert [r for r in rows if r[1] == "fine claim"][0][3] == [], rows          # COMPLIANT row passes (the mirror test)
        assert [r for r in rows if r[1].startswith("an escaped")][0][3] == [], rows  # 'retracts' in a status is not 'retracted'
        md = render("x", rows); assert "| fine claim |" in md and "Retracted (1)" in md
    print("paper_evidence selftest: OK -- fires on a missing page, on an established claim resting on a retracted one, and "
          "warns on a citation without its number; passes a compliant row, a [D] row owned by a design page, an escaped pipe, "
          "and 'retracts' in a status cell")


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        _selftest(); sys.exit(0)
    if not sys.argv[1:]: sys.exit(__doc__)
    paper = sys.argv[1]; check = "--check" in sys.argv[2:]
    rows, probs, warns = build(paper)
    for p in probs: print("PROBLEM:", p, file=sys.stderr)
    for w in warns: print("WARNING:", w, file=sys.stderr)
    if check: sys.exit(1 if probs else 0)
    out = os.path.join(ROOT, "docs", "papers", paper, "evidence.md")
    open(out, "w").write(render(paper, rows))
    print(f"wrote {out}: {len(rows)} claims, {len(probs)} problem(s), {len(warns)} number warning(s)")
