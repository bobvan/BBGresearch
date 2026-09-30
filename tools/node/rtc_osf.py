#!/usr/bin/env python3
"""Read a DS3231's oscillator-stop flag with NOTHING but the Python standard library.

WHY: OSF (status register 0x0F, bit 7) is the only direct evidence that an RTC's cell
carried the oscillator through a power loss. It latches to 1 whenever the oscillator
stops -- which needs BOTH VCC and VBAT gone -- and is cleared only by a write. So
after a genuine mains-off, OSF == 0 proves the cell held.

The usual ways to read it both fail on a de-bloated image:
  * `i2cget` needs i2c-tools, often absent;
  * `hwclock` needs util-linux's hwclock, also often absent;
  * and once `rtc-ds1307` binds the chip, plain I2C access is refused as EBUSY.

Two independent methods here, neither needing a package:

  METHOD A (exact, needs /dev/i2c-N): read register 0x0F over I2C_SLAVE_FORCE, which
  is how you address a device a kernel driver has claimed. Read-only single byte.

  METHOD B (proxy, needs only /dev/rtcN): issue RTC_RD_TIME. At DRIVER PROBE the
  ds1307 driver refuses to report a time while OSF is set and returns EINVAL. This
  needs no I2C access at all and is the only method available where /dev/i2c-N was
  never created.

⚠⚠ **METHOD B IS A BOOT-TIME PROXY ONLY. ON A LONG-UP HOST A CLEAN B RESULT PROVES
NOTHING** (ntp agent, measured on dns4 2026-09-30, and it is why this tool prints
uptime). An earlier version of this docstring said "EINVAL <=> OSF set" flatly, with no
slot for the conditions -- and it is FALSE at runtime. Mechanism: the kernel's periodic
RTC sync and shutdown writes keep rewriting valid time into the chip, and the driver's
RUNTIME read path does a range/validity check, NOT an OSF check. So on a host up for
weeks, RTC_RD_TIME reads those rewritten registers and succeeds **while the OSF latch is
still set from before**. Measured on dns4, up since Aug-14: method A read 0x8A (OSF=1)
while method B returned the correct current time and would have reported OSF clear.

  **On a host with meaningful uptime, method A (direct register) is the ONLY ground
  truth.** B is trustworthy only at/near boot, or on a freshly re-probed driver.

⚠ And B is one-directional even at boot: do not read a FAILED read as "cell dead"
without checking errno is EINVAL specifically -- EACCES (not root) and ENODEV look
nothing like a flat battery but would fail just as hard.

VALIDATED ON TWO HOSTS WITH OPPOSITE ANSWERS (2026-09-30), and note WHICH BRANCH each
exercised -- on NewHat alone this tool would still be half-untested:
  * NewHat (Caleb): method A read 0x08 across three genuine power-offs -- OSF CLEAR every
    time. **So the OSF==1 branch NEVER RAN here.** A tool whose failure branch has never
    executed is not a tested tool ("ask which branch has never run").
  * dns4 (the homelab's ntp agent) supplied that branch, and it fired correctly: method A
    read **0x8A, OSF SET**, on a host up 6 weeks where method B returned the correct
    current time and would have reported it CLEAR. That disagreement is what forced the
    boot-time-proxy correction to method B above.
  * Then, after clearing OSF (0x8A -> 0x0A) and a >3 min genuine power-off, dns4 re-read
    **0x0A, bit7 = 0** -- the cell holds. So the SET->CLEAR transition is confirmed end to
    end on real hardware, not reasoned.

⚠ THE ORDERING IS LOAD-BEARING (the ntp agent's point, and what made dns4 answerable):
**CLEAR OSF FIRST, then the power-off, then re-read.** OSF is a LATCH -- on a chip never
cleared since fitting it reads 1 from that day forward, so a post-cycle read on an uncleared
chip cannot distinguish "the cell just failed" from "this bit has been set for six weeks".
It returns 1 either way and looks like a verdict. dns4 sat in exactly that state and read as
a dead cell while the cell was fine.
"""
import ctypes, errno, fcntl, os, struct, sys

I2C_SLAVE_FORCE = 0x0706
RTC_RD_TIME = 0x80247009  # _IOR('p', 0x09, struct rtc_time) on 64-bit Linux
DS3231_STATUS = 0x0F


def osf_via_i2c(bus=1, addr=0x68, reg=DS3231_STATUS):
    """METHOD A -> (value, None) or (None, reason)."""
    path = f"/dev/i2c-{bus}"
    if not os.path.exists(path):
        return None, f"{path} does not exist (I2C not enabled, or no i2c-dev module)"
    try:
        fd = os.open(path, os.O_RDWR)
    except OSError as e:
        return None, f"open {path}: {e.strerror}"
    try:
        # FORCE, because rtc-ds1307 has claimed this address; a plain I2C_SLAVE gives EBUSY
        fcntl.ioctl(fd, I2C_SLAVE_FORCE, addr)
        os.write(fd, bytes([reg]))
        return os.read(fd, 1)[0], None
    except OSError as e:
        return None, f"i2c read: {e.strerror}"
    finally:
        os.close(fd)


def osf_via_rtc_ioctl(dev="/dev/rtc0"):
    """METHOD B -> (True=OSF clear, None) / (False=OSF set, None) / (None, reason)."""
    if not os.path.exists(dev):
        return None, f"{dev} does not exist"
    try:
        fd = os.open(dev, os.O_RDONLY)
    except OSError as e:
        return None, f"open {dev}: {e.strerror} (need root?)"
    try:
        buf = bytearray(struct.calcsize("9i"))
        fcntl.ioctl(fd, RTC_RD_TIME, buf)
        t = struct.unpack("9i", bytes(buf))
        return True, ("read OK: %04d-%02d-%02d %02d:%02d:%02d UTC"
                      % (t[5] + 1900, t[4] + 1, t[3], t[2], t[1], t[0]))
    except OSError as e:
        if e.errno == errno.EINVAL:
            return False, "RTC_RD_TIME -> EINVAL: the driver refuses the time, i.e. OSF IS SET"
        return None, f"RTC_RD_TIME -> {e.strerror} (errno {e.errno}) -- NOT an OSF verdict"
    finally:
        os.close(fd)


def main():
    bus = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    up = None
    try:
        up = float(open("/proc/uptime").read().split()[0])
    except OSError:
        pass
    print(f"DS3231 oscillator-stop flag, stdlib only (bus {bus})")
    if up is not None:
        warn = "  <- long uptime: METHOD B IS NOT AUTHORITATIVE HERE" if up > 3600 else ""
        print(f"  host uptime: {up:.0f} s ({up/3600:.2f} h){warn}")

    val, err = osf_via_i2c(bus=bus)
    if err:
        print(f"  A (i2c reg 0x0F) : unavailable -- {err}")
    else:
        osf = (val >> 7) & 1
        print(f"  A (i2c reg 0x0F) : 0x{val:02X}  OSF={osf}  -> "
              + ("oscillator ran continuously since last set (CELL HELD)" if not osf
                 else "OSCILLATOR STOPPED since last set (cell did not hold, or never written)"))

    ok, note = osf_via_rtc_ioctl()
    if ok is None:
        print(f"  B (RTC_RD_TIME)  : inconclusive -- {note}")
    elif ok:
        print(f"  B (RTC_RD_TIME)  : {note}  -> implies OSF CLEAR")
    else:
        print(f"  B (RTC_RD_TIME)  : {note}")

    if err is None and ok is not None:
        agree = (((val >> 7) & 1) == 0) == ok
        if agree:
            print("  methods AGREE")
        else:
            print("  methods DISAGREE.")
            print("  -> TRUST METHOD A. B's premise (driver refuses the time while OSF is set)")
            print("     holds at DRIVER PROBE, not at runtime: the kernel's periodic RTC sync")
            print("     rewrites valid time into the chip, and the runtime read path checks")
            print("     RANGE, not OSF. So B can read fine with the OSF latch still set.")
            if up is not None and up > 3600:
                print(f"     This host has been up {up/3600:.1f} h, which is exactly that case.")
    print("\n  Reminder: OSF==0 only means something across a GENUINE mains-off. A warm")
    print("  reboot never removes RTC power, so it cannot distinguish a holding cell")
    print("  from a batteryless RTC.")


if __name__ == "__main__":
    main()
