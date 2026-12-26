#!/usr/bin/env python3
"""fancurve.py - view/set/restore fan curve on Acer ALG AL15G-53 (BIOS WMBB 0x0D read, 0x0E write).
Run with sudo. Only the two middle curve points of each fan can be changed.

  sudo python3 fancurve.py                       (menu)
  sudo python3 fancurve.py show
  sudo python3 fancurve.py restore               (stock curve)
  sudo python3 fancurve.py preset medium|strong|max90|stock
  sudo python3 fancurve.py set 70 78 90 100      (temp2 duty2% temp3 duty3%, both fans)
  sudo python3 fancurve.py set 70 78 90 100 70 78 90 100   (fan1 then fan2)
"""
import os, re, subprocess, sys

CALL = "/proc/acpi/call"
# (temp2, duty2, temp3, duty3) with duty as raw 0-255, one tuple per fan
PRESETS = {
    "stock":  ((60, 127, 80, 168), (60, 147, 80, 168)),
    "medium": ((55, 190, 75, 235), (55, 190, 75, 235)),
    "strong": ((50, 200, 70, 255), (50, 200, 70, 255)),
    "max90":  ((70, 200, 90, 255), (70, 200, 90, 255)),
}


def need_root():
    if os.geteuid() != 0:
        sys.exit("Run with sudo.")


def acall(s):
    if not os.path.exists(CALL):
        subprocess.run(["modprobe", "acpi_call"])
    if not os.path.exists(CALL):
        sys.exit("acpi_call missing: sudo apt install acpi-call-dkms && sudo modprobe acpi_call")
    with open(CALL, "w") as f:
        f.write(s)
    with open(CALL) as f:
        return f.read().strip("\x00\n ")


def read_table():
    out = acall(r"\_SB.WMI.WMBB 0x0 0xD 0x0")
    b = [int(x, 16) for x in re.findall(r"0x([0-9a-fA-F]{2})", out)]
    if len(b) < 0x20:
        sys.exit("Unexpected read result: " + out[:80])
    return b[0x10:0x18], b[0x18:0x20]


def show(label="Current fan table:"):
    f1, f2 = read_table()
    print(label)
    for n, f in (("Fan 1", f1), ("Fan 2", f2)):
        print(f"  {n}: " + "   ".join(f"{f[i]}C->{round(f[i + 1] * 100 / 255)}%" for i in range(0, 8, 2)))
    return f1, f2


def pct(x):
    return round(int(x) * 255 / 100)


def check(p):
    t2, d2, t3, d3 = p
    if not (46 <= t2 < t3 <= 98):
        sys.exit("Temps must satisfy 46 <= temp2 < temp3 <= 98")
    if not (71 <= d2 <= d3 <= 255):
        sys.exit("Duty must satisfy 28% <= duty2 <= duty3 <= 100%")


def write(p1, p2):
    check(p1); check(p2)
    hexs = "0000" + "".join(f"{v:02x}" for v in p1 + p2) + "00" * 22
    assert len(hexs) == 64
    r = acall(r"\_SB.WMI.WMBB 0x0 0xE b" + hexs)
    if r != "0x14":
        print("Warning: unexpected return value:", r)
    f1, f2 = show("Now stored in BIOS:")
    if tuple(f1[2:6]) == tuple(p1) and tuple(f2[2:6]) == tuple(p2):
        print("Verified: values match what you asked for.")
    else:
        print("WARNING: read-back differs from what was written.")


def menu():
    show()
    print("\n1) stock  2) medium  3) strong  4) max90  5) custom  q) quit")
    c = input("> ").strip()
    names = {"1": "stock", "2": "medium", "3": "strong", "4": "max90"}
    if c in names:
        write(*PRESETS[names[c]])
    elif c == "5":
        v = input("temp2 duty2% temp3 duty3%  (example: 70 78 90 100): ").split()
        if len(v) != 4:
            sys.exit("Need 4 numbers.")
        p = (int(v[0]), pct(v[1]), int(v[2]), pct(v[3]))
        write(p, p)


def main():
    need_root()
    a = sys.argv[1:]
    if not a:
        return menu()
    if a[0] == "show":
        show()
    elif a[0] in ("restore", "stock"):
        write(*PRESETS["stock"])
    elif a[0] == "preset" and len(a) == 2 and a[1] in PRESETS:
        write(*PRESETS[a[1]])
    elif a[0] == "set" and len(a) in (5, 9):
        v = a[1:]
        p1 = (int(v[0]), pct(v[1]), int(v[2]), pct(v[3]))
        p2 = (int(v[4]), pct(v[5]), int(v[6]), pct(v[7])) if len(v) == 8 else p1
        write(p1, p2)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
