#!/usr/bin/env python3
"""Extract comment bubbles AND tracked changes from a .docx, each with the text it is attached to.

Why this exists: a Google Doc review arrives as tracked changes plus comment bubbles, and the only export that
keeps BOTH is Microsoft Word (.docx) — PDF drops the bubbles, and plain text or Markdown drops everything. A
.docx is a zip of XML, so this needs nothing but the standard library.

What it recovers:
  * comments        word/comments.xml: id, author, date, text
  * their ANCHORS   word/document.xml: the span between w:commentRangeStart/End for that id -- a comment
                    without the text it points at is a third as useful, and anchors are the fiddly part
  * tracked changes w:ins (insertions) and w:del (w:delText, deletions), with author and surrounding context

Usage: docxcomments.py FILE.docx [--context 90]  |  --selftest
"""
import argparse, re, sys, zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

def _walk(el, st, ins=None, dele=None):
    """Recursive, because revision markup is NESTED and a flat ElementTree iter() gives no end-element event.

    ⚠ An earlier version tracked w:ins / w:del with counters over `body.iter()` and never decremented them, so
    every run after the first insertion was attributed to that insertion: it reported 318 'changes' on a
    32-comment review and left 'original' at 138 words against 1,789. The selftest passed anyway, because it
    asserted the expected changes were PRESENT and never that unedited text was ABSENT from the change list --
    a safeguard that exists and passes is not evidence. Carry the attribution DOWN the tree instead.
    """
    for ch in el:
        tag = ch.tag
        if tag == W + "commentRangeStart":
            st["marks"].setdefault(ch.get(W + "id"), [None, None])[0] = st["n"]
        elif tag == W + "commentRangeEnd":
            st["marks"].setdefault(ch.get(W + "id"), [None, None])[1] = st["n"]
        elif tag == W + "ins":
            _walk(ch, st, ins=ch.get(W + "author") or "?", dele=dele)
        elif tag == W + "del":
            _walk(ch, st, ins=ins, dele=ch.get(W + "author") or "?")
        elif tag in (W + "t", W + "delText"):
            txt = ch.text or ""
            if not txt:
                continue
            deleted = tag == W + "delText"
            if deleted and dele:
                st["changes"].append({"kind": "del", "author": dele, "text": txt, "at": st["n"]})
            elif not deleted and ins:
                st["changes"].append({"kind": "ins", "author": ins, "text": txt, "at": st["n"]})
            # the anchor basis keeps BOTH sides; the resolved texts each drop one
            st["buf"].append(txt); st["n"] += len(txt)
            if not deleted and not ins: st["orig"].append(txt); st["acc"].append(txt)
            elif deleted: st["orig"].append(txt)
            else: st["acc"].append(txt)
        else:
            if tag == W + "p":
                st["buf"].append("\n"); st["n"] += 1; st["orig"].append("\n"); st["acc"].append("\n")
            _walk(ch, st, ins=ins, dele=dele)

def _text_walk(body):
    st = {"buf": [], "orig": [], "acc": [], "n": 0, "marks": {}, "changes": []}
    _walk(body, st)
    return "".join(st["buf"]), st["marks"], st["changes"], "".join(st["orig"]), "".join(st["acc"])

def parse(path):
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        doc = ET.fromstring(z.read("word/document.xml"))
        body = doc.find(W + "body")
        if body is None: body = doc
        text, marks, changes, original, accepted = _text_walk(body)
        comments = []
        if "word/comments.xml" in names:
            croot = ET.fromstring(z.read("word/comments.xml"))
            for c in croot.iter(W + "comment"):
                cid = c.get(W + "id")
                ctext = "".join(t.text or "" for t in c.iter(W + "t")).strip()
                a, b = marks.get(cid, [None, None])
                anchor = text[a:b] if (a is not None and b is not None and b >= a) else None
                comments.append({"id": cid, "author": c.get(W + "author"), "date": c.get(W + "date"),
                                 "text": ctext, "anchor": (anchor or "").strip() or None, "at": a})
    comments.sort(key=lambda c: (c["at"] is None, c["at"] if c["at"] is not None else 0))
    return {"text": text, "original": original, "accepted": accepted,
            "comments": comments, "changes": changes}

def report(d, context=90):
    t = d["text"]
    print(f"{len(d['comments'])} comments, {len(d['changes'])} tracked changes, {len(t.split())} words of text\n")
    print("=" * 78 + "\nCOMMENTS, in document order\n" + "=" * 78)
    for c in d["comments"]:
        where = f"char {c['at']}" if c["at"] is not None else "unanchored"
        print(f"\n[{c['id']}] {c['author'] or '?'}  {c['date'] or ''}  ({where})")
        if c["anchor"]: print(f"  ON: “{re.sub(r'\\s+', ' ', c['anchor'])[:300]}”")
        print(f"  SAYS: {re.sub(r'\\s+', ' ', c['text'])}")
    print("\n" + "=" * 78 + "\nTRACKED CHANGES, in document order\n" + "=" * 78)
    for ch in d["changes"]:
        lo = max(0, ch["at"] - context); hi = min(len(t), ch["at"] + len(ch["text"]) + context)
        ctx = re.sub(r"\s+", " ", t[lo:hi])
        sign = "+" if ch["kind"] == "ins" else "-"
        print(f"\n{sign} [{ch['author'] or '?'}] {re.sub(r'\\s+',' ',ch['text'])!r}\n    …{ctx}…")

def _synth(path):
    """Build a .docx with: a comment spanning two runs, a comment on deleted text, an insertion and a deletion."""
    d = (f'<w:document xmlns:w="{W[1:-1]}"><w:body>'
         '<w:p><w:r><w:t>The UHF 8VSB pilot is </w:t></w:r>'
         '<w:commentRangeStart w:id="1"/><w:r><w:t>the most stable </w:t></w:r>'
         '<w:r><w:t>observable measured</w:t></w:r><w:commentRangeEnd w:id="1"/>'
         '<w:r><w:commentReference w:id="1"/></w:r><w:r><w:t> at 1 s.</w:t></w:r></w:p>'
         '<w:p><w:ins w:id="7" w:author="KBS"><w:r><w:t>Please state the baseline. </w:t></w:r></w:ins>'
         '<w:commentRangeStart w:id="2"/><w:del w:id="8" w:author="KBS">'
         '<w:r><w:delText>a million times finer</w:delText></w:r></w:del>'
         '<w:commentRangeEnd w:id="2"/><w:r><w:commentReference w:id="2"/></w:r>'
         '<w:r><w:t> than the literature.</w:t></w:r></w:p>'
         '</w:body></w:document>')
    c = (f'<w:comments xmlns:w="{W[1:-1]}">'
         '<w:comment w:id="1" w:author="KBS" w:date="2026-10-01T10:00:00Z"><w:p><w:r>'
         '<w:t>Stability, not accuracy. Say against what reference.</w:t></w:r></w:p></w:comment>'
         '<w:comment w:id="2" w:author="KBS" w:date="2026-10-01T10:05:00Z"><w:p><w:r>'
         '<w:t>Not equivalent metrics.</w:t></w:r></w:p></w:comment></w:comments>')
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", d); z.writestr("word/comments.xml", c)

def selftest():
    import tempfile, os
    p = tempfile.mktemp(suffix=".docx"); _synth(p)
    d = parse(p); os.unlink(p)
    cs = {c["id"]: c for c in d["comments"]}
    assert len(cs) == 2, d["comments"]
    # the hard part: an anchor that SPANS TWO RUNS must come back whole
    assert cs["1"]["anchor"] == "the most stable observable measured", repr(cs["1"]["anchor"])
    assert cs["1"]["author"] == "KBS" and "Stability, not accuracy" in cs["1"]["text"]
    # and an anchor on text the reviewer DELETED must still resolve -- the case that breaks if delText
    # is skipped, because every later offset then shifts
    assert cs["2"]["anchor"] == "a million times finer", repr(cs["2"]["anchor"])
    kinds = [(c["kind"], c["text"].strip()) for c in d["changes"]]
    assert ("ins", "Please state the baseline.") in kinds and ("del", "a million times finer") in kinds, kinds
    assert all(c["author"] == "KBS" for c in d["changes"])
    # a docx with NO comments part must not raise
    p2 = tempfile.mktemp(suffix=".docx")
    with zipfile.ZipFile(p2, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{W[1:-1]}"><w:body><w:p><w:r><w:t>hi</w:t></w:r></w:p></w:body></w:document>')
    d2 = parse(p2); os.unlink(p2)
    assert d2["comments"] == [] and d2["changes"] == [] and "hi" in d2["text"]
    # the resolved-text modes must be each other's complement over the revision markup
    p3 = tempfile.mktemp(suffix=".docx"); _synth(p3); d3 = parse(p3); os.unlink(p3)
    assert "Please state the baseline." in d3["accepted"] and "Please state the baseline." not in d3["original"]
    assert "a million times finer" in d3["original"] and "a million times finer" not in d3["accepted"]
    assert "the most stable observable measured" in d3["accepted"] and "the most stable observable measured" in d3["original"]
    # THE CASE THE COUNTER BUG PASSED: text after an insertion must NOT be attributed to it
    texts = [c["text"] for c in d3["changes"]]
    assert len(d3["changes"]) == 2, d3["changes"]
    assert not any("than the literature" in t for t in texts), ("trailing text attributed to an edit", texts)
    assert not any("UHF 8VSB pilot" in t for t in texts), texts
    # and both resolved texts must retain the unedited bulk, not collapse to the edited fragments
    for k in ("original", "accepted"):
        assert "The UHF 8VSB pilot is" in d3[k] and "than the literature." in d3[k], (k, d3[k])
    print("selftest OK: 2 comments with anchors recovered (one spanning two runs, one on DELETED text), "
          "1 insertion and 1 deletion with authors, a comment-free docx parses clean, and the original/accepted "
          "texts are complements over the revision markup")

def main():
    if "--selftest" in sys.argv: selftest(); return
    ap = argparse.ArgumentParser(); ap.add_argument("docx"); ap.add_argument("--context", type=int, default=90)
    ap.add_argument("--accepted", action="store_true", help="print the text with the reviewer's changes applied")
    ap.add_argument("--original", action="store_true", help="print the text as the reviewer received it")
    a = ap.parse_args(); d = parse(a.docx)
    if a.accepted: sys.stdout.write(d["accepted"]); return
    if a.original: sys.stdout.write(d["original"]); return
    report(d, a.context)

if __name__ == "__main__":
    main()
