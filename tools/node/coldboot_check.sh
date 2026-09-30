#!/usr/bin/env bash
# coldboot_check.sh -- run FIRST THING after a complete power-off of NewHat.
# Read-only except where noted. Establishes NOTHING; it only reports, so it can
# be run before bbg-startup and its answers are about the boot, not about us.
# Caleb, 2026-09-30.
set -u
say() { printf '%s\n' "$*"; }
hr()  { say "-----------------------------------------------------------------"; }

say "=== NewHat cold-boot check  $(date -u '+%Y-%m-%dT%H:%M:%SZ') ==="
say "uptime: $(uptime -p)   booted: $(uptime -s)"
hr

say "1. WHICH RESTORE PATH WON  (the whole point of the test)"
say "   kernel's own words:"
sudo dmesg 2>/dev/null | grep -iE 'rpi-rtc|rtc0|hctosys|System clock' | sed 's/^/     /'
say "   systemd-timesync fallback file (a no-RTC boot restores to THIS):"
sudo stat -c '     mtime=%y  size=%s' /var/lib/systemd/timesync/clock 2>/dev/null || say "     absent"
say "   VERDICT: if dmesg shows a 2026-09-30-or-later date  -> the RTC HELD (cell works)"
say "            if it shows 1970                           -> RTC lost it (cell dead/absent)"
say "            if the clock later reads 2026-09-14        -> the stale fallback won"
hr

say "2. RTC vs system, and the coin cell"
say "   RTC : $(sudo hwclock -r --utc 2>&1)"
say "   sys : $(date -u '+%Y-%m-%d %H:%M:%S.%6N')"
say "   BATT_V (coin cell, 0.000 V = absent, flat, or not charging):"
sudo vcgencmd pmic_read_adc 2>/dev/null | grep -i batt | sed 's/^/     /'
say "   trickle charge configured:"
TC=$(grep -i 'rtc_bbat' /boot/firmware/config.txt 2>/dev/null)
if [ -n "$TC" ]; then printf '     %s\n' "$TC"
else say "     NOT SET -- charging is OFF (Pi 5 default). A rechargeable cell will never charge."; fi
hr

say "3. NTS -- the gate bbg-startup will apply"
timedatectl 2>/dev/null | grep -iE 'synchron|system clock' | sed 's/^/   /'
say "   peers (reach 0 / .STEP. = dead; we need >=2 alive for a cross-check):"
ntpq -pn 2>/dev/null | sed 's/^/   /'
hr

say "4. GNSS -- the second half of the cross-check"
P=$(ls /dev/serial/by-id/*u-blox* 2>/dev/null | head -1)
GSTATE="absent"
if [ -n "${P:-}" ]; then
  HOLDER=$(sudo fuser "$(readlink -f "$P")" 2>/dev/null | tr -s ' ')
  if [ -n "${HOLDER// /}" ]; then GSTATE="held"; else GSTATE="free"; fi
fi
case "$GSTATE" in
  absent)
    say "   ⚠ NO u-blox on /dev/serial/by-id -- the GNSS cross-check CANNOT run."
    say "     bbg-startup will refuse to step. That is correct behaviour, not a bug." ;;
  held)
    say "   port: $P"
    say "   PORT IS HELD (pids:$HOLDER) -- a second reader gets readiness-but-no-data and raises,"
    say "   so this check does NOT open it. On a fresh boot nothing holds it and the live read runs."
    say "   Servo's own view (its accEst IS the gate's input), last 3 lines of tm2servo-conv.log:"
    tail -3 ~/tm2servo-conv.log 2>/dev/null | sed 's/^/     /'
    A=$(grep -oE 'accEst=[0-9]+' ~/tm2servo-conv.log 2>/dev/null | tail -1)
    [ -n "$A" ] && say "     last $A ns  (gate is accEst <= ${TM2_ACC_MAX_NS:-1000} ns)" \
                || say "     (no accEst token in that log -- squelch decisions are inline; read the tail above)" ;;
  free)
    say "   port: $P  (free -- reading it live)"
    sudo timeout 20 python3 - "$P" <<'PY_INNER' 2>&1 | sed 's/^/     /'
import sys, time, struct
try:
    import serial
    s = serial.Serial(sys.argv[1], 38400, timeout=1)
except Exception as e:
    print("open failed:", e); raise SystemExit(0)
buf = b''; seen = {}; t0 = time.time()
while time.time() - t0 < 15 and len(seen) < 2:
    try: buf += s.read(4096)
    except Exception as e: print("read failed:", e); break
    while True:
        i = buf.find(b'\xb5\x62')
        if i < 0 or len(buf) < i + 6: break
        cls, idv = buf[i+2], buf[i+3]
        ln = struct.unpack('<H', buf[i+4:i+6])[0]
        if len(buf) < i + 6 + ln + 2: break
        pay = buf[i+6:i+6+ln]; buf = buf[i+6+ln+2:]
        if (cls, idv) == (0x01, 0x07) and ln >= 92:
            seen['NAV-PVT'] = "fixType=%d flags=0x%02x numSV=%d hAcc=%.1fm tAcc=%dns" % (
                pay[20], pay[21], pay[23],
                struct.unpack('<I', pay[40:44])[0]/1000.0,
                struct.unpack('<I', pay[12:16])[0])
        if (cls, idv) == (0x0d, 0x03) and ln >= 28:
            seen['TIM-TM2'] = "flags=0x%02x accEst=%dns  (accEst is the gate, NOT the flags)" % (
                pay[1], struct.unpack('<I', pay[24:28])[0])
for k, v in sorted(seen.items()): print("%s: %s" % (k, v))
if not seen: print("no UBX in 15 s -- receiver silent, wrong baud, or NMEA-only")
PY_INNER
    ;;
esac
hr

say "5. PHC, pins, servo -- expected ALL ZERO/NONE on a fresh boot (RULE 2: nothing survives)"
for p in /sys/class/ptp/ptp0/pins/*; do say "   $(basename "$p") = $(cat "$p")"; done
sudo python3 -c "
import ctypes, os
lib = ctypes.CDLL('libc.so.6', use_errno=True)
class TS(ctypes.Structure): _fields_ = [('s', ctypes.c_long), ('ns', ctypes.c_long)]
fd = os.open('/dev/ptp0', os.O_RDONLY); clkid = ((~fd) << 3) | 3
a = TS(); b = TS()
lib.clock_gettime(clkid, ctypes.byref(a)); lib.clock_gettime(0, ctypes.byref(b))
d = (a.s - b.s) + (a.ns - b.ns) / 1e9
print('   PHC - REALTIME = %+.6f s   (want +37; a fresh boot seeds from REALTIME so ~0 is correct here)' % d)
" 2>&1 | sed 's/^//'
say "   servo/supervisor (count the PROCESS LINES, not pgrep -c -- sudo+child inflate it):"
ps -eo pid,ppid,etime,cmd | grep -E 'tm2servo|servosup' | grep -v grep | sed 's/^/     /' || say "     none (correct before startup)"
hr

say "6. Dongles -- did they come back without a replug?"
lsusb 2>/dev/null | grep -iE 'realtek|rtl|nooelec' | sed 's/^/   /' || say "   no RTL devices on the bus"
say "   locks:"
python3 ~/tools/radiolock.py --status 2>/dev/null | sed 's/^/   /' || say "   (radiolock --status unavailable)"
hr
say "=== end.  Next step: run bbg-startup and watch its NTS gate + GNSS cross-check ==="
