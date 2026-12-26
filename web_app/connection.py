"""The way to the ESP32: the USB cable, or Wi-Fi through the hotspot of the phone.

chip.py talks in the same way over both. find_connection() chooses: USB when the cable is in, otherwise Wi-Fi.
"""
import errno
import fcntl
import glob
import hashlib
import hmac
import ipaddress
import json
import os
import re
import select
import socket
import struct
import subprocess
import termios
import time
from pathlib import Path

WIFI_SETTINGS = Path(__file__).resolve().parent.parent / "smart_bin_program" / "wifi_settings.h"  # the chip has the same
WIFI_PORT = 5005         # the same as in laptop_link.h
LONGEST_SEARCH = 1.5     # seconds that the chip gets to open its door
LONGEST_GREETING = 2     # seconds that it then gets to say who it is
GREETING = b"Smart bin program"


class ChipProblem(Exception):
    """Something the person can read and act on."""


# ---------- the USB cable ----------
class UsbConnection:
    name = "USB"
    lost = "The USB cable was unplugged, or the connection was disturbed"

    def __init__(self, path):
        try:
            self.port = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        except FileNotFoundError:
            raise ChipProblem("The ESP32 is not plugged in")
        except PermissionError:
            raise ChipProblem("No permission for the USB port. Your user needs to be in the group uucp or dialout")
        except OSError:
            raise ChipProblem("Another program is using the ESP32. Close it first")
        fcntl.ioctl(self.port, termios.TIOCEXCL)  # no other program can disturb the conversation
        settings = termios.tcgetattr(self.port)
        settings[0] = settings[1] = settings[3] = 0
        settings[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        settings[4] = settings[5] = termios.B921600
        termios.tcsetattr(self.port, termios.TCSANOW, settings)

    def begin(self):
        """Restart the ESP32, so that we always begin from a known state with nothing moving."""
        self._reset_line(True)
        time.sleep(0.15)
        termios.tcflush(self.port, termios.TCIFLUSH)
        self._reset_line(False)

    def _reset_line(self, on):
        value = struct.unpack("I", fcntl.ioctl(self.port, termios.TIOCMGET, b"\0" * 4))[0] & ~termios.TIOCM_DTR
        value = value | termios.TIOCM_RTS if on else value & ~termios.TIOCM_RTS
        fcntl.ioctl(self.port, termios.TIOCMSET, struct.pack("I", value))

    def close(self):
        try:
            fcntl.ioctl(self.port, termios.TIOCNXCL)
        except OSError:
            pass  # the cable is out
        os.close(self.port)


# ---------- Wi-Fi ----------
class WifiConnection:
    name = "Wi-Fi"
    lost = "The Wi-Fi connection to the ESP32 was lost"

    def __init__(self, found):
        self.socket = found
        self.port = found.fileno()

    def begin(self):
        """Nothing to do: the chip stops all movement by itself when a laptop comes in."""

    def close(self):
        self.socket.close()


def search(places):
    """Knock at all places at the same time. Returns the open connection to the first one that is our chip, or None."""
    knocking = {}
    try:
        for place in places:
            knock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            knock.setblocking(False)
            knock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            if knock.connect_ex(place) in (0, errno.EINPROGRESS):
                knocking[knock] = place
            else:
                knock.close()
        ends = time.monotonic() + LONGEST_SEARCH
        while knocking and (left := ends - time.monotonic()) > 0:
            for knock in select.select([], list(knocking), [], left)[1]:
                del knocking[knock]
                if knock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) == 0 and _greets(knock):
                    return knock
                knock.close()
    finally:
        for knock in knocking:
            knock.close()
    return None


def _greets(knock):
    ends = time.monotonic() + LONGEST_GREETING
    while (left := ends - time.monotonic()) > 0 and select.select([knock], [], [], left)[0]:
        try:
            said = knock.recv(len(GREETING), socket.MSG_PEEK)  # only look, chip.py reads it
        except OSError:
            return False
        if not said or not GREETING.startswith(said):
            return False
        if said == GREETING:
            return True
        time.sleep(0.02)
    return False


def _setting(name):
    """The hotspot's name or our key, as the chip has them. The password is not needed here, so it is never read."""
    try:
        found = re.search(rf'^const char {name}\[\] = R"\((.*)\)";', WIFI_SETTINGS.read_text(encoding="utf-8"), re.MULTILINE)
    except OSError:
        return ""
    return found[1] if found else ""


def proof(question):
    """Shows that we know the key, without sending the key."""
    return hmac.new(_setting("LAPTOP_KEY").encode(), question.encode(), hashlib.sha256).hexdigest()


def _ask_system(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _hotspot_cards(hotspot):
    """The Wi-Fi cards of this laptop that are on the hotspot. We never search on another network."""
    lines = _ask_system("nmcli", "-t", "-e", "no", "-f", "ACTIVE,DEVICE,SSID", "device", "wifi", "list", "--rescan", "no").splitlines()
    return {parts[1] for parts in (line.split(":", 2) for line in lines) if parts[0] == "yes" and parts[2] == hotspot}


def _places_on(cards):
    """Every address on the hotspot, except our own. A phone gives out few addresses, so this is quick."""
    places = []
    for card in json.loads(_ask_system("ip", "-j", "-4", "address") or "[]"):
        for address in card.get("addr_info", []) if card.get("ifname") in cards else []:
            network = ipaddress.ip_network(f"{address['local']}/{max(address['prefixlen'], 24)}", strict=False)
            places += [(str(host), WIFI_PORT) for host in network.hosts() if str(host) != address["local"]]
    return places


# ---------- choosing ----------
def find_connection():
    usb, wifi = os.environ.get("SMART_BIN_USB"), os.environ.get("SMART_BIN_WIFI")
    if wifi:  # an address, or address:port
        address, _, port = wifi.partition(":")
        return _over_wifi([(address, int(port or WIFI_PORT))], f"The ESP32 does not answer at {wifi}")
    usb = usb or next(iter(glob.glob("/dev/serial/by-id/*CP210*")), "/dev/ttyUSB0")
    hotspot = _setting("WIFI_NAME")
    if os.path.exists(usb) or not hotspot or not _setting("LAPTOP_KEY"):
        return UsbConnection(usb)
    cards = _hotspot_cards(hotspot)
    if not cards:
        raise ChipProblem(f"The USB cable is not in, and this laptop is not on the hotspot {hotspot}. Connect it to {hotspot}")
    return _over_wifi(_places_on(cards), f"The ESP32 is not on the hotspot {hotspot} yet. Are its batteries in? "
                                         "Keep the hotspot page open on the phone")


def _over_wifi(places, when_missing):
    found = search(places)
    if not found:
        raise ChipProblem(when_missing)
    return WifiConnection(found)
