#!/usr/bin/env python3
"""Get a picture from the ESP32 camera over USB and save it as a PNG.

  python3 get_picture.py          one photo
  python3 get_picture.py bars     the camera's own colour bar test
"""
import os, select, struct, sys, termios, time, zlib

PORT = "/dev/ttyUSB0"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pictures")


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
        self.fd = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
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
        import fcntl
        def lines(dtr, rts):
            v = struct.unpack("I", fcntl.ioctl(self.fd, termios.TIOCMGET, b"\0" * 4))[0]
            for on, bit in ((dtr, termios.TIOCM_DTR), (rts, termios.TIOCM_RTS)):
                v = v | bit if on else v & ~bit
            fcntl.ioctl(self.fd, termios.TIOCMSET, struct.pack("I", v))
        lines(False, True)
        time.sleep(0.15)
        termios.tcflush(self.fd, termios.TCIFLUSH)
        lines(False, False)


def main():
    bars = "bars" in sys.argv[1:]
    link = Link()
    link.reset()
    show = False
    while True:
        l = link.line(15)
        if "Stage 2" in l:  # skip the start-up noise before this line
            show, l = True, l[l.index("Stage 2"):]
        if show and l:
            print(l)
        if l == "READY":
            break
    os.write(link.fd, b"b" if bars else b"p")
    while True:
        l = link.line(40)
        if l.startswith("PICTURE"):
            break
        if l:
            print(l)
        if l.startswith("ERROR"):
            sys.exit(1)
    _, w, h, n, crc = l.split()
    w, h, n = int(w), int(h), int(n)
    data = link.take(n, 15)
    if zlib.crc32(data) != int(crc, 16):
        sys.exit("The picture was damaged on its way over USB. Try again.")
    rgb = bytearray()
    for i in range(0, w * h * 2, 2):  # two bytes per dot: 5 bits red, 6 green, 5 blue
        v = data[i] << 8 | data[i + 1]
        r, g, b = v >> 11, v >> 5 & 63, v & 31
        rgb += bytes((r * 255 // 31, g * 255 // 63, b * 255 // 31))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, ("bars" if bars else "photo") + time.strftime("_%Y%m%d_%H%M%S.png"))
    png(path, w, h, bytes(rgb))
    print("saved", path)


main()
