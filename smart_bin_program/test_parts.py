#!/usr/bin/env python3
"""Test the smart bin from the laptop, over USB. The ESP32 needs smart_bin_program on it.

  python3 test_parts.py distance camera bars photo    only the named parts
  python3 test_parts.py                               every part, one after another
  python3 test_parts.py servo2                        only servo 2, to see which one it is (also servo1, servo3)
  python3 test_parts.py focus                         live camera view, to turn the lens sharp

Parts: distance camera bars photo metal servos motor together
The servos and the motor only move with the batteries in. Pictures are saved in the folder "pictures".
"""
import fcntl, http.server, os, select, struct, sys, termios, time, zlib

PORT = "/dev/ttyUSB0"
PICTURE_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pictures")
PARTS = ["distance", "camera", "bars", "photo", "metal", "servos", "motor", "together"]
SINGLE_SERVOS = {"servo1": 1, "servo2": 2, "servo3": 3}
FOCUS_PORT = 8765


class Esp32:
    def __init__(self):
        try:
            self.port = os.open(PORT, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        except FileNotFoundError:
            sys.exit("The ESP32 is not plugged in.")
        except PermissionError:
            sys.exit("No permission for the USB port. Your user needs to be in the group uucp.")
        except OSError:
            sys.exit("Another program is using the ESP32. Stop the web app first (Ctrl+C where it runs).")
        fcntl.ioctl(self.port, termios.TIOCEXCL)  # the web app cannot disturb the test
        settings = termios.tcgetattr(self.port)
        settings[0] = settings[1] = settings[3] = 0
        settings[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        settings[4] = settings[5] = termios.B921600
        termios.tcsetattr(self.port, termios.TCSANOW, settings)
        self.received = b""

    def receive(self, deadline):
        left = deadline - time.time()
        if left <= 0:
            sys.exit("The ESP32 stopped answering. Is smart_bin_program on it?")
        if select.select([self.port], [], [], left)[0]:
            self.received += os.read(self.port, 65536)

    def read_line(self, seconds=60):
        deadline = time.time() + seconds
        while b"\n" not in self.received:
            self.receive(deadline)
        line, self.received = self.received.split(b"\n", 1)
        return line.decode("ascii", "replace").strip()

    def read_bytes(self, count, seconds=15):
        deadline = time.time() + seconds
        while len(self.received) < count:
            self.receive(deadline)
        data, self.received = self.received[:count], self.received[count:]
        return data

    def send(self, word):
        os.write(self.port, word.encode() + b"\n")

    def restart(self):
        """Restart the ESP32 with the RTS line, so we always start from a known state."""
        def set_lines(dtr, rts):
            value = struct.unpack("I", fcntl.ioctl(self.port, termios.TIOCMGET, b"\0" * 4))[0]
            for on, bit in ((dtr, termios.TIOCM_DTR), (rts, termios.TIOCM_RTS)):
                value = value | bit if on else value & ~bit
            fcntl.ioctl(self.port, termios.TIOCMSET, struct.pack("I", value))
        set_lines(False, True)
        time.sleep(0.15)
        termios.tcflush(self.port, termios.TCIFLUSH)
        set_lines(False, False)
        while (line := self.read_line(30)) != "READY":
            if line.startswith("WIRE"):
                print(" ", line, flush=True)

    def read_picture(self, header):
        """Return width, height and the picture as red, green, blue bytes. None if it was damaged."""
        _, _, width, height, count, checksum = header.split()
        data = self.read_bytes(int(count))
        if zlib.crc32(data) != int(checksum, 16):
            return None
        colours = bytearray()
        for i in range(0, len(data), 2):  # two bytes per dot: 5 bits red, 6 green, 5 blue
            dot = data[i] << 8 | data[i + 1]
            colours += bytes(((dot >> 11) * 255 // 31, (dot >> 5 & 63) * 255 // 63, (dot & 31) * 255 // 31))
        return int(width), int(height), bytes(colours)


def make_png(width, height, colours):
    rows = b"".join(b"\0" + colours[y * width * 3:(y + 1) * width * 3] for y in range(height))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    size = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", size) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def test_part(esp32, part):
    """Run one test and return its result line."""
    print("\n==", part)
    esp32.send(part)
    result = "no result"
    while (line := esp32.read_line()) != "READY":
        if line.startswith("PICTURE"):
            picture = esp32.read_picture(line)
            if picture is None:
                print("  the picture was damaged on its way over USB")
                continue
            os.makedirs(PICTURE_FOLDER, exist_ok=True)
            path = os.path.join(PICTURE_FOLDER, part + time.strftime("_%Y%m%d_%H%M%S.png"))
            with open(path, "wb") as file:
                file.write(make_png(*picture))
            print("  saved", path)
        elif line.startswith("RESULT"):
            result = line.split(" ", 2)[2]
        elif line:
            print(" ", line, flush=True)
    return result


def test_single_servo(esp32, number):
    """Move one servo with the words the web app uses, then switch its signal off."""
    print(f"\n== servo{number}\n  LOOK only servo {number} should turn left, right, then to the middle", flush=True)
    try:
        for position in ("left", "right", "middle"):
            esp32.send(f"servo {number} {position}")
            while (line := esp32.read_line()) != "READY":
                if line.endswith("Smart bin program"):
                    sys.exit("The ESP32 restarted by itself while the servo moved. Check the power.")
            time.sleep(0.9)
    finally:
        esp32.send("!")  # also after Ctrl+C, because a servo holds its position until it is stopped
    return f"LOOK did only servo {number} move?"


# ---------- focus ----------
FOCUS_PAGE = """<!doctype html><meta charset="utf-8"><title>Camera focus</title>
<style>body{font:18px system-ui;margin:24px;max-width:680px;background:#fff;color:#16202a}
img{width:100%;background:#ddd;aspect-ratio:4/3}
#bar{height:22px;background:#e4e8ec}#fill{height:100%;width:0;background:#0b6b50}b{font-size:30px}</style>
<h1>Turn the lens until the number is highest</h1><img id="view" alt="Live camera view">
<p>Sharpness <b id="now">-</b> &nbsp; best so far <b id="best">-</b> <button onclick="best=0">Reset best</button></p>
<div id="bar"><div id="fill"></div></div><p id="message"></p>
<script>let best=0;const $=id=>document.getElementById(id);
async function next(){try{const r=await fetch('photo.png?'+Date.now());if(!r.ok)throw await r.text();
const s=+r.headers.get('X-Sharpness');best=Math.max(best,s);const old=$('view').src;
$('view').src=URL.createObjectURL(await r.blob());if(old)URL.revokeObjectURL(old);
$('now').textContent=s.toFixed(1);$('best').textContent=best.toFixed(1);$('fill').style.width=100*s/best+'%';$('message').textContent='';
}catch(e){$('message').textContent='No photo: '+e;await new Promise(d=>setTimeout(d,1000))}next()}next()</script>"""


def sharpness(width, height, colours):
    """How strongly neighbouring dots differ, in percent of the brightness. Higher is sharper."""
    green = colours[1::3]
    steps = sum(abs(green[i] - green[i + 2]) for y in range(height) for i in range(y * width + 4, (y + 1) * width - 6))
    return 100 * steps / max(1, sum(green))


def show_focus(esp32):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            headers = {"Content-Type": "text/html; charset=utf-8"}
            status, body = 200, FOCUS_PAGE.encode()
            if self.path.startswith("/photo.png"):
                picture, problem = None, "the picture was damaged on its way over USB"
                esp32.send("photo")
                while (line := esp32.read_line()) != "READY":
                    if line.startswith("PICTURE"):
                        picture = esp32.read_picture(line)
                    elif " FAIL " in line:
                        problem = line.split(" FAIL ")[1]
                if picture:
                    body = make_png(*picture)
                    headers = {"Content-Type": "image/png", "X-Sharpness": f"{sharpness(*picture):.2f}"}
                else:
                    status, body, headers = 503, problem.encode(), {"Content-Type": "text/plain"}
            elif self.path != "/":
                status, body = 404, b""
            self.send_response(status)
            for name, value in headers.items():
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_):
            pass

    print(f"\nOpen http://localhost:{FOCUS_PORT} and turn the lens. Press Ctrl+C here to stop.", flush=True)
    try:
        http.server.HTTPServer(("127.0.0.1", FOCUS_PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print()


def main():
    names = sys.argv[1:] or PARTS
    if any(name not in [*PARTS, *SINGLE_SERVOS, "focus"] for name in names):
        sys.exit(__doc__)
    esp32 = Esp32()
    esp32.restart()
    if "focus" in names:
        return show_focus(esp32)
    report = [(name, test_single_servo(esp32, SINGLE_SERVOS[name]) if name in SINGLE_SERVOS else test_part(esp32, name))
              for name in names]
    print("\nREPORT")
    for name, result in report:
        print(f"  {name:9} {result}")


if __name__ == "__main__":
    main()
