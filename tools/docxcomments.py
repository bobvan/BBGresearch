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

def _text_walk(body):
    """Walk the body in document order, returning (plain_text, marks, changes).

    marks: {comment_id: [start_offset, end_offset]}.  changes: list of dicts in document order.
    Deleted text (w:delText) IS included in the running text, because a comment anchored to a span the
    reviewer also deleted must still resolve -- dropping it would silently move every later anchor."""
    buf = []; n = 0; marks = {}; changes = []
    ins_depth = del_depth = 0
    ins_author = del_author = None
    for el in body.iter():
        tag = el.tag
        if tag == W + "commentRangeStart":
            marks.setdefault(el.get(W + "id"), [None, None])[0] = n
        elif tag == W + "commentRangeEnd":
            marks.setdefault(el.get(W + "id"), [None, None])[1] = n
        elif tag == W + "ins":
            ins_depth += 1; ins_author = el.get(W + "author")
        elif tag == W + "del":
            del_depth += 1; del_author = el.get(W + "author")
        elif tag in (W + "t", W + "delText"):
            s = el.text or ""
            if s:
                kind = "ins" if tag == W + "t" and ins_depth else ("del" if tag == W + "delText" else None)
                if kind:
                    changes.append({"kind": kind, "author": ins_author if kind == "ins" else del_author,
                                    "text": s, "at": n})
                buf.append(s); n += len(s)
        elif tag == W + "p":
            buf.append("\n"); n += 1
    return "".join(buf), marks, changes

def parse(path):
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        doc = ET.fromstring(z.read("word/document.xml"))
        body = doc.find(W + "body")
        if body is None: body = doc
        text, marks, changes = _text_walk(body)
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
    return {"text": text, "comments": comments, "changes": changes}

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
    print("selftest OK: 2 comments with anchors recovered (one spanning two runs, one on DELETED text), "
          "1 insertion and 1 deletion with authors, and a comment-free docx parses clean")

def main():
    if "--selftest" in sys.argv: selftest(); return
    ap = argparse.ArgumentParser(); ap.add_argument("docx"); ap.add_argument("--context", type=int, default=90)
    a = ap.parse_args(); report(parse(a.docx), a.context)

if __name__ == "__main__":
    main()
