"""Talks to the ESP32 over the USB cable.

One thread does all the talking, because the cable carries one conversation at a time. Everything else
uses the functions of the class Chip. To use Wi-Fi instead of USB later, only this file has to change.
"""
import array
import fcntl
import glob
import io
import os
import select
import struct
import sys
import termios
import threading
import time
import zlib

from PIL import Image

PAUSE_BETWEEN_STATUS = 0.3  # seconds, when nobody watches the live view
LONGEST_LIVE = 1.5          # seconds of live view, then a short pause for the distance
# The limits for the moving parts. The chip has its own copy of the angle and the time in moving_parts.h, and never goes past them.
FARTHEST_ANGLE = 45       # degrees to each side of the middle
LONGEST_MOTOR_RUN = 20.0  # seconds. The chip says in its status how long it really allows
OLD_MOTOR_RUN = 3.0       # seconds, for a program on the chip that does not say it
SLOWEST_MOTOR = 30        # percent. Much slower, the motor may only hum


class ChipProblem(Exception):
    """Something the person can read and act on."""


class CameraProblem(ChipProblem):
    """One photo went wrong, but the connection is fine."""


class Request:
    def __init__(self, words, moves):
        self.words, self.moves = words, moves
        self.finished = threading.Event()
        self.answer = self.problem = None


def usb_port():
    chosen = os.environ.get("SMART_BIN_USB")
    return chosen or next(iter(glob.glob("/dev/serial/by-id/*CP210*")), "/dev/ttyUSB0")


class Chip:
    def __init__(self):
        self.port = None
        self.received = b""
        self.waiting = []                      # requests that the chip has not received yet
        self.lock = threading.Condition()      # guards everything below, and writing to the port
        self.connected = False
        self.problem = "Connecting"
        self.status = {}
        self.stops_sent = 0
        self.live_number = 0                   # goes up with every live photo
        self.live_photo = None
        self.watched_until = 0
        self.motor_ends = 0                    # when the motor should have stopped by itself
        self.listeners = []                    # functions to call after each new status

    def start(self):
        threading.Thread(target=self._run, name="chip", daemon=True).start()

    # ---------- for the web server ----------
    def state(self):
        with self.lock:
            return {"connected": self.connected, "problem": self.problem, **self.status}

    def take_photo(self):
        """A photo without compression, as a PIL image."""
        return self._ask("photo", 40)

    def turn_servo(self, servo, angle, cancelled=None):
        """Below 0 is left, 0 the middle, above 0 right. None switches the servo off.

        cancelled is an Event. Once it is set, the chip does not get this movement any more."""
        self._ask(f"servo {servo} {'off' if angle is None else angle}", 10, moves=True, cancelled=cancelled)

    def run_motor(self, direction, speed, seconds, cancelled=None):
        """Returns when the motor has started. The chip switches it off after the time."""
        longest = self.state().get("longest", LONGEST_MOTOR_RUN)
        if seconds > longest:
            raise ChipProblem(f"The program on the chip lets the motor run for {longest:g} seconds at most")
        self._ask(f"motor {direction} {round(speed)} {round(seconds * 1000)}", 10, moves=True, cancelled=cancelled)
        with self.lock:
            self.motor_ends = time.time() + seconds

    def stop(self):
        """Stop all movement now, ahead of everything else, and wait until the chip confirms it."""
        with self.lock:
            for request in [r for r in self.waiting if r.moves]:
                self.waiting.remove(request)
                self._finish(request, problem="Stopped")
            if not self.connected:
                raise ChipProblem(self.problem)
            self._write(b"!")
            self.stops_sent += 1
            wanted = self.stops_sent
            if not self.lock.wait_for(lambda: not self.connected or self.status.get("stops", 0) >= wanted, 5) or not self.connected:
                raise ChipProblem("The ESP32 did not confirm the stop. Take the batteries out if something still moves.")

    def next_live_photo(self, after, seconds=8):
        """Wait for a live photo newer than number `after`. Returns its number and the photo."""
        deadline = time.time() + seconds
        with self.lock:
            while self.live_number <= after or self.live_photo is None:
                self.watched_until = time.time() + 2
                self.lock.notify_all()
                if not self.connected:
                    raise ChipProblem(self.problem)
                if time.time() > deadline:
                    raise ChipProblem("The camera sends no photos. Check its wires.")
                self.lock.wait(0.5)
            self.watched_until = time.time() + 2
            return self.live_number, self.live_photo

    def _ask(self, words, seconds, moves=False, cancelled=None):
        request = Request(words, moves)
        with self.lock:  # stop() holds it too, so a movement comes completely before a stop, or not at all
            if cancelled and cancelled.is_set():
                raise ChipProblem("Stopped")
            if not self.connected:
                raise ChipProblem(self.problem)
            self.waiting.append(request)
            self.lock.notify_all()
        if not request.finished.wait(seconds):
            with self.lock:
                if request in self.waiting:
                    self.waiting.remove(request)
            raise ChipProblem("The ESP32 took too long to answer")
        if request.problem:
            raise ChipProblem(request.problem)
        return request.answer

    @staticmethod
    def _finish(request, answer=None, problem=None):
        request.answer, request.problem = answer, problem
        request.finished.set()

    # ---------- the thread that owns the cable ----------
    def _run(self):
        while True:
            try:
                self._open()
                self._restart()
                while True:
                    self._one_round()
            except (ChipProblem, OSError, ValueError) as error:
                text = str(error) if isinstance(error, ChipProblem) else "The USB cable was unplugged, or the connection was disturbed"
                if not isinstance(error, (ChipProblem, OSError)):
                    print("Unexpected answer from the ESP32:", error, file=sys.stderr)
                self._disconnected(text)
                time.sleep(2)

    def _disconnected(self, text):
        with self.lock:
            self.connected, self.problem, self.status, self.live_photo = False, text, {}, None
            for request in self.waiting:
                self._finish(request, problem=text)
            self.waiting.clear()
            if self.port is not None:
                try:
                    fcntl.ioctl(self.port, termios.TIOCNXCL)
                except OSError:
                    pass  # the cable is out
                os.close(self.port)
                self.port = None
            self.lock.notify_all()
        self._tell_listeners()

    def _open(self):
        try:
            port = os.open(usb_port(), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        except FileNotFoundError:
            raise ChipProblem("The ESP32 is not plugged in")
        except PermissionError:
            raise ChipProblem("No permission for the USB port. Your user needs to be in the group uucp or dialout")
        except OSError:
            raise ChipProblem("Another program is using the ESP32. Close it first")
        self.port, self.received = port, b""
        fcntl.ioctl(port, termios.TIOCEXCL)  # no other program can disturb the conversation
        settings = termios.tcgetattr(port)
        settings[0] = settings[1] = settings[3] = 0
        settings[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        settings[4] = settings[5] = termios.B921600
        termios.tcsetattr(port, termios.TCSANOW, settings)

    def _reset_line(self, on):
        value = struct.unpack("I", fcntl.ioctl(self.port, termios.TIOCMGET, b"\0" * 4))[0] & ~termios.TIOCM_DTR
        value = value | termios.TIOCM_RTS if on else value & ~termios.TIOCM_RTS
        fcntl.ioctl(self.port, termios.TIOCMSET, struct.pack("I", value))

    def _restart(self):
        """Restart the ESP32, so that we always begin from a known state with nothing moving."""
        self._reset_line(True)
        time.sleep(0.15)
        termios.tcflush(self.port, termios.TCIFLUSH)
        self._reset_line(False)
        ours = False
        try:
            while (line := self._line(15, starting=True)) != "READY":
                ours = ours or line.endswith("Smart bin program")
        except ChipProblem:
            ours = False
        if not ours:
            raise ChipProblem("The ESP32 does not run smart_bin_program. See README.md in that folder")
        with self.lock:
            self.stops_sent = 0
        self._read_status(ask=True)
        with self.lock:
            self.connected, self.problem = True, ""
            self.lock.notify_all()
        self._tell_listeners()

    def _one_round(self):
        with self.lock:
            if not self.waiting and time.time() > self.watched_until:
                self.lock.wait(PAUSE_BETWEEN_STATUS)
            watched = time.time() < self.watched_until
            request = self.waiting.pop(0) if self.waiting else None
            if request:
                self._write(request.words.encode() + b"\n")  # inside the lock, so that a stop cannot come before it
        if request:
            self._serve(request)
        elif watched:
            self._show_live()
        else:
            self._read_status(ask=True)

    def _serve(self, request):
        answer = problem = None
        try:
            try:
                answer = self._read_answer()
            except CameraProblem as error:
                problem = str(error)
            self._read_status(ask=True)  # so that the page shows the result of a movement at once
        except (ChipProblem, OSError, ValueError) as error:
            problem = str(error) if isinstance(error, ChipProblem) else "The connection to the ESP32 was lost"
            raise
        finally:
            self._finish(request, answer, problem)

    def _read_answer(self):
        """Read until READY. Returns the photo if there was one."""
        photo = problem = None
        while (line := self._line(20)) != "READY":
            if line.startswith("PICTURE"):
                _, _, width, height, count, checksum = line.split()
                data = self._bytes(int(count))
                if zlib.crc32(data) == int(checksum, 16):
                    photo = self._colours(data, int(width), int(height))
                else:
                    problem = "The photo was damaged on its way over USB. Try again"
            elif " FAIL" in line:
                problem = "Camera: " + line.split(" FAIL", 1)[1].strip()
        if problem:
            raise CameraProblem(problem)
        return photo

    @staticmethod
    def _colours(data, width, height):
        dots = array.array("H", data)  # two bytes per dot, high byte first: 5 bits red, 6 green, 5 blue
        if sys.byteorder == "little":
            dots.byteswap()
        return Image.frombytes("RGB", (width, height), dots.tobytes(), "raw", "BGR;16")

    def _read_status(self, ask=False):
        if ask:
            self._send("status")
        while (line := self._line(5)) != "READY":
            if line.startswith("STATUS "):
                values = dict(pair.split("=", 1) for pair in line.split()[1:])
                if "speed" not in values:
                    raise ChipProblem("The ESP32 has an older program. Load smart_bin_program onto it again, see README.md in that folder")
                with self.lock:
                    self.status = {
                        "distance": float(values["distance"]), "motor": values["motor"], "speed": int(values["speed"]),
                        "servos": [None if values[f"servo{n}"] == "off" else int(values[f"servo{n}"]) for n in (1, 2, 3)], "camera": values["camera"] == "1",
                        "stops": int(values["stops"]), "memory": int(values["memory"]),
                        "longest": int(values["longest"]) / 1000 if "longest" in values else OLD_MOTOR_RUN}
                    self.lock.notify_all()
        self._tell_listeners()

    def _show_live(self):
        """The chip sends photos until it gets its next word, which is `status` here."""
        self._send("live")
        ends = time.time() + LONGEST_LIVE
        strips, asked = {}, False
        while (line := self._line(15)) != "READY":
            if line.startswith("STRIP "):
                _, number, count, checksum = line.split()
                data = self._bytes(int(count))
                if number == "0":
                    strips = {}
                if zlib.crc32(data) == int(checksum, 16):
                    strips[int(number)] = data
            elif line == "LIVE OK" and sorted(strips) == [0, 1, 2, 3, 4]:
                self._new_live_photo([strips[n] for n in range(5)])
            with self.lock:
                stopping = self.stops_sent > self.status.get("stops", 0)  # the status confirms a stop
                motor_ended = self.status.get("motor", "stopped") != "stopped" and time.time() > self.motor_ends
                enough = self.waiting or stopping or motor_ended or time.time() > ends or time.time() > self.watched_until
            if enough and not asked:
                self._send("status")
                asked = True
        if not asked:  # the live view ended by itself, so the camera does not work
            self._send("status")
        self._read_status()

    def _new_live_photo(self, strips):
        parts = [Image.open(io.BytesIO(strip)) for strip in strips]
        photo = Image.new("RGB", (parts[0].width, sum(part.height for part in parts)))
        top = 0
        for part in parts:
            photo.paste(part, (0, top))
            top += part.height
        with self.lock:
            self.live_number += 1
            self.live_photo = photo
            self.lock.notify_all()

    def _tell_listeners(self):
        for listener in self.listeners:
            listener()

    # ---------- bytes ----------
    def _send(self, words):
        with self.lock:
            self._write(words.encode() + b"\n")

    def _write(self, data):
        while data:
            if not select.select([], [self.port], [], 2)[1]:
                raise ChipProblem("The ESP32 stopped listening")
            data = data[os.write(self.port, data):]

    def _receive(self, deadline):
        if not select.select([self.port], [], [], max(0, deadline - time.time()))[0]:
            raise ChipProblem("The ESP32 stopped answering")
        data = os.read(self.port, 65536)
        if not data:
            raise OSError("USB cable unplugged")
        self.received += data

    def _line(self, seconds, starting=False):
        deadline = time.time() + seconds
        while b"\n" not in self.received:
            self._receive(deadline)
        line, self.received = self.received.split(b"\n", 1)
        line = line.decode("ascii", "replace").strip()
        if line.endswith("Smart bin program") and not starting:
            raise ChipProblem("The ESP32 restarted by itself. If a servo or the motor was moving, check the power")
        return line

    def _bytes(self, count):
        deadline = time.time() + 15
        while len(self.received) < count:
            self._receive(deadline)
        data, self.received = self.received[:count], self.received[count:]
        return data
