#!/usr/bin/env python3
"""Count non-ASCII characters in a file destined for the ION text-only abstract field. Must print 0."""
import sys, unicodedata
t=open(sys.argv[1], encoding="utf-8").read()
bad={c for c in t if ord(c)>126}
for c in sorted(bad): print(repr(c), unicodedata.name(c, "?"), t.count(c))
print(len(bad))
