"""One bounded Windows named-pipe exchange in a disposable client process."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import time

HOSTS = ("revit", "autocad", "navisworks")
PROTOCOL_VERSION = 2
CONFIRM_SECONDS = 120
EXECUTE_SECONDS = 120
# Discovery endpoint is stable. Negotiate the command version in the status reply.
PREFIX = r"\\.\pipe\ConstructionSkills.v1."


class NotSent(ValueError):
    """Opening the pinned pipe failed before a single request byte was sent."""


def verify_protocol(version):
    if version is None or (type(version) is int and version == 1):
        raise ValueError("ADDIN_OUTDATED")
    if type(version) is not int or version != PROTOCOL_VERSION:
        raise ValueError("UNSUPPORTED_PROTOCOL")


def parse_targets(items):
    pins = {}
    for spec in items:
        host, _, raw = spec.partition(":")
        if host not in HOSTS or host in pins or not re.fullmatch(r"[1-9][0-9]{0,9}", raw) or int(raw) > 0xffffffff:
            raise ValueError("EXPECTED_ONE_HOST_PID_PER_APPLICATION")
        pins[host] = int(raw)
    return pins


def targets():
    """Enumerate our own opt-in listeners. Never choose or switch the user's PID."""
    if os.name != "nt":
        return []
    names = os.listdir(r"\\.\pipe" + "\\")
    matches = (re.fullmatch(r"ConstructionSkills\.v1\.(revit|autocad|navisworks)\.([0-9]+)", n)
               for n in names)
    return sorted(m[1]+":"+m[2] for m in matches if m)


def _io(host, pid, data):
    import msvcrt
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    create = api.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    peer = api.GetNamedPipeServerProcessId
    peer.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG))
    peer.restype = wintypes.BOOL
    spec = parse_targets([host + ":" + str(pid)])
    if len(data) > 16384:
        raise ValueError("FRAME_LIMIT")
    path = PREFIX + host + "." + str(spec[host])
    # OPEN_EXISTING, SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION.
    for attempt in range(5):
        h = create(path, 0xc0000000, 0, None, 3, 0x110000, None)
        if h != wintypes.HANDLE(-1).value:
            break
        error = ctypes.get_last_error()
        if error not in (2, 231) or attempt == 4:
            raise ValueError("HOST_BUSY" if error == 231 else "HOST_UNAVAILABLE")
        # Reopen race between frames. Nothing has been written to the host yet.
        time.sleep(0.04)
    with os.fdopen(msvcrt.open_osfhandle(h, os.O_BINARY | os.O_RDWR), "r+b", buffering=0) as f:
        got = wintypes.ULONG()
        if not peer(h, ctypes.byref(got)) or got.value != pid:
            raise ValueError("WRONG_PIPE_OWNER")

        def read(n):
            answer = bytearray()
            while len(answer) < n:
                block = f.read(n - len(answer))
                if not block:
                    raise ValueError("SHORT_READ")
                answer.extend(block)
            return bytes(answer)

        if f.write(struct.pack("<I", len(data)) + data) != 4 + len(data):
            raise ValueError("SHORT_WRITE")
        size, = struct.unpack("<I", read(4))
        if not 1 <= size <= 524288:
            raise ValueError("FRAME_LIMIT")
        return read(size)


def exchange(host, pid, request):
    if os.name != "nt":
        raise ValueError("WINDOWS_DESKTOP_REQUIRED")
    raw = json.dumps(request, ensure_ascii=False, allow_nan=False, sort_keys=True).encode()
    if len(raw) > 16384:
        raise ValueError("FRAME_LIMIT")
    timeout = CONFIRM_SECONDS + EXECUTE_SECONDS + 15 if request["stage"] == "execute" else 25
    try:
        child = subprocess.run([sys.executable, "-B", "-m", "servers.native_pipe", host, str(pid)],
                               cwd=Path(__file__).resolve().parents[1], input=raw, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError("HOST_TIMEOUT") from None
    if child.returncode:
        code = child.stdout.decode("ascii", "ignore")
        if child.returncode == 1 and code in {"HOST_BUSY", "HOST_UNAVAILABLE", "WRONG_PIPE_OWNER"}:
            raise NotSent(code)
        raise ValueError(code if re.fullmatch("[A-Z_]{2,40}", code) else "BRIDGE_IO_FAILED")
    try:
        return json.loads(child.stdout)
    except (ValueError, RecursionError):
        raise ValueError("BAD_HOST_RESPONSE") from None


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(_io(sys.argv[1], int(sys.argv[2]), sys.stdin.buffer.read(16385)))
    except (ValueError, OSError) as error:
        sys.stdout.write(str(error) if type(error) is ValueError else "BRIDGE_IO_FAILED")
        sys.exit(1)
