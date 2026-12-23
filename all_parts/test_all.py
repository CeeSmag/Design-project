#!/usr/bin/env python3
"""Test the smart bin from the laptop, over USB.

  python3 test_all.py                    every part, one after another, then a report
  python3 test_all.py distance camera    only the named parts
  python3 test_all.py together           everything running at the same time

Parts: distance camera bars photo metal servos motor together
The servos and the motor only move with the batteries in.
"""
import fcntl, os, select, struct, sys, termios, time, zlib

PORT = "/dev/ttyUSB0"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pictures")
LETTER = {"distance": b"d", "camera": b"c", "bars": b"b", "photo": b"p", "servos": b"v", "motor": b"y",
          "metal": b"m", "together": b"l"}
ALL = ["distance", "camera", "bars", "photo", "metal", "servos", "motor", "together"]


def png(path, w, h, rgb, scale=4):
    rows = b""
    for y in range(h):
        line = b"".join(rgb[(y * w + x) * 3:(y * w + x) * 3 + 3] * scale for x in range(w))
        rows += (b"\0" + line) * scale
    def part(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w * scale, h * scale, 8, 2, 0, 0, 0))
                + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))


class Link:
    def __init__(self):
        try:
            self.fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        except FileNotFoundError:
            sys.exit("The ESP32 is not plugged in.")
        except PermissionError:
            sys.exit("No permission for the USB port yet. Log out and in again, then retry.")
        a = termios.tcgetattr(self.fd)
        a[0] = a[1] = a[3] = 0
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        a[4] = a[5] = termios.B115200
        termios.tcsetattr(self.fd, termios.TCSANOW, a)
        self.buf = b""

    def fill(self, end):
        left = end - time.time()
        if left <= 0:
            sys.exit("The ESP32 stopped answering.")
        if select.select([self.fd], [], [], left)[0]:
            self.buf += os.read(self.fd, 4096)

    def line(self, seconds):
        end = time.time() + seconds
        while b"\n" not in self.buf:
            self.fill(end)
        l, self.buf = self.buf.split(b"\n", 1)
        return l.decode("ascii", "replace").strip()

    def take(self, n, seconds):
        end = time.time() + seconds
        while len(self.buf) < n:
            self.fill(end)
        d, self.buf = self.buf[:n], self.buf[n:]
        return d

    def reset(self):
        """Restart the ESP32 with the RTS line, so we always start from a known state."""
        def lines(dtr, rts):
            v = struct.unpack("I", fcntl.ioctl(self.fd, termios.TIOCMGET, b"\0" * 4))[0]
            for on, bit in ((dtr, termios.TIOCM_DTR), (rts, termios.TIOCM_RTS)):
                v = v | bit if on else v & ~bit
            fcntl.ioctl(self.fd, termios.TIOCMSET, struct.pack("I", v))
        lines(False, True)
        time.sleep(0.15)
        termios.tcflush(self.fd, termios.TCIFLUSH)
        lines(False, False)


def save(link, l):
    """Receive one picture and save it as a PNG."""
    _, name, w, h, n, crc = l.split()
    w, h, n = int(w), int(h), int(n)
    data = link.take(n, 15)
    if zlib.crc32(data) != int(crc, 16):
        print("  the picture was damaged on its way over USB")
        return
    rgb = bytearray()
    for i in range(0, w * h * 2, 2):  # two bytes per dot: 5 bits red, 6 green, 5 blue
        v = data[i] << 8 | data[i + 1]
        rgb += bytes(((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, name + time.strftime("_%Y%m%d_%H%M%S.png"))
    png(path, w, h, bytes(rgb))
    print("  saved", path)


def run(link, name):
    """Run one test and return its result line."""
    print("\n==", name)
    os.write(link.fd, LETTER[name])
    result = "no result"
    while True:
        l = link.line(60)
        if l.startswith("PICTURE"):
            save(link, l)
        elif l.startswith("RESULT"):
            result = l.split(" ", 2)[2]
        elif l == "READY":
            return result
        elif l:
            print(" ", l, flush=True)


def main():
    names = sys.argv[1:] or ALL
    for n in names:
        if n not in LETTER:
            sys.exit(__doc__)
    link = Link()
    link.reset()
    while (l := link.line(30)) != "READY":
        if l.startswith("WIRE"):
            print(" ", l, flush=True)
    report = [(n, run(link, n)) for n in names]
    print("\nREPORT")
    for n, r in report:
        print(f"  {n:9} {r}")


main()
