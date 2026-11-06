#!/usr/bin/env python3
"""csvtail -- the last n rows of a growing CSV log, reading only its header line and its tail, so memory is bounded by n
whatever the file's size.  Shared by bbgad@exchange (obs backfill) and bbgad@signet (eps warm start).  2026-11-06: both
daemons used to parse the WHOLE log (tens of MB) to keep a few hundred rows; bbgad@exchange held ~820 MB on NewHat's 2 GB
Pi and stalled bbgld.  Tested by bbgad_exchange.py --selftest and csvtail.py --selftest."""
import csv, os, sys

TAIL_BYTES_PER_ROW = 4096      # generous: an obs row is ~300 B; the read grows until n rows are found or the file is exhausted


def tail_rows(path, n):
    """(header, last n rows as dicts, byte offset of the end of the last complete line), reading only the file's HEAD
    LINE and its TAIL.  2026-11-06 (MEASURED on NewHat): the old backfill read the WHOLE log (44 MB) and parsed every row
    into a dict, and both stayed referenced for the life of the connection -- ~520 MB per bbgad@exchange within two
    minutes of a start, 820 MB after ten hours of ~12-minute reconnects, which drove NewHat into zram thrash and stalled
    bbgld's EXTINT path (14 LOCKED->HOLDOVER drops overnight).  Memory is now bounded by n, whatever the file's size."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        header_line = f.readline()
        if not header_line.endswith(b"\n"):
            # empty, or the header line is still being written (e.g. just after a rotation): behave exactly as the old
            # parse did -- no header, nothing sent, offset 0 -- so the tailing loop takes the first COMPLETE line as the
            # header.  A partial header here would key every row wrong for the whole connection, silently (Caleb, 11-06).
            return None, [], 0
        hdr_end = f.tell()
        if n <= 0:
            # obs_backfill 0 = send nothing (the old code's rows[-0:] sent EVERYTHING -- a deliberate change); just find
            # the end of the last complete line, scanning back in blocks so a long partial tail cannot land us mid-line
            pos = size
            while pos > hdr_end:
                st = max(hdr_end, pos - 65536); f.seek(st); blk = f.read(pos - st); k = blk.rfind(b"\n")
                if k >= 0: break
                pos = st
            header = next(csv.reader([header_line.decode(errors="replace").strip()]))
            return header, [], (st + k + 1) if pos > hdr_end else hdr_end
        want = max(n, 1) * TAIL_BYTES_PER_ROW
        while True:
            start = max(hdr_end, size - want)
            f.seek(start); chunk = f.read(size - start)
            end = chunk.rfind(b"\n") + 1
            body = chunk[:end]
            if start > hdr_end:                       # mid-file: drop the partial first line
                body = body[body.find(b"\n") + 1:]
            lines = body.decode(errors="replace").splitlines()
            if len(lines) >= n or start == hdr_end: break
            want *= 4
    header = next(csv.reader([header_line.decode(errors="replace").strip()]))
    rows = [dict(zip(header, r)) for r in csv.reader(lines[-n:] if n > 0 else []) if r]
    return header, rows, start + end


if __name__ == "__main__" and "--selftest" in sys.argv:
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "o.csv")
        open(p, "w").write("slot,channel,eps_ppb\n" + "".join(f"{i},{19 if i % 3 == 0 else 24},{i * 0.1:.1f}\n" for i in range(5000)))
        h, rows, off = tail_rows(p, 45)
        full = list(csv.DictReader(open(p)))[-45:]
        assert h == ["slot", "channel", "eps_ppb"] and rows == full and off == os.path.getsize(p), (len(rows), off)
    print("csvtail selftest OK -- 45-row tail == list(csv.DictReader(...))[-45:]")
