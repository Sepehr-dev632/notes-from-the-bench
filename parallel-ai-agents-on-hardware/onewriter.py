#!/usr/bin/env python3
"""onewriter - run a command that writes to a shared document, one writer at a time.

    onewriter.py run  --lock board.lock --owner pcb-1 [options] -- <command> [args]
    onewriter.py hold --lock board.lock --owner human --why "routing by hand"
    onewriter.py free --lock board.lock --owner human
    onewriter.py seal batch.json          # the last line of your validator
    onewriter.py status --lock board.lock

`run` takes an operating-system lock, so there is no "stale lock" rule to get wrong. The command
inherits it: the lock is free only when this process AND the command are gone. If this process is
killed, Windows ends the command too; on Linux / macOS the command finishes and keeps the lock.
On Windows, programs that the command leaves in the background are stopped at the end. Order:
  --check CMD      refuse unless CMD exits 0 (is the right document in front? did anybody
                   edit the board since my last dump?)
  --sealed FILE    refuse unless FILE was sealed after validation and has not changed since;
                   the seal is used up, so a second run needs a new validation
  --timeout SEC    kill the command (or the check) after SEC real seconds
Start, end, exit code and duration go to <lock>.log with the time of the machine.

`hold` is for a person or a long pause: it stays until the same owner frees it. It exits with 75
if a command is still running: the hold is set, but wait until that command ends.
Exit codes: 75 busy, 76 held, 77 check failed, 78 not sealed, 124 timeout, else the command's.
Standard library only, Windows / Linux / macOS, one machine. MIT license.
"""
import argparse
import ctypes
import hashlib
import json
import os
import signal
import subprocess
import sys
import time

if os.name == "nt":
    from ctypes import wintypes as w
    kernel32, ntdll = ctypes.WinDLL("kernel32", use_last_error=True), ctypes.WinDLL("ntdll")
    for name, result, *arguments in (
            ("CreateFileW", w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE),
            ("CreateJobObjectW", w.HANDLE, w.LPVOID, w.LPCWSTR),
            ("SetInformationJobObject", w.BOOL, w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD),
            ("QueryInformationJobObject", w.BOOL, w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, w.LPVOID),
            ("AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE),
            ("TerminateJobObject", w.BOOL, w.HANDLE, w.UINT), ("CloseHandle", w.BOOL, w.HANDLE)):
        getattr(kernel32, name).restype, getattr(kernel32, name).argtypes = result, arguments
    ntdll.NtResumeProcess.argtypes = (w.HANDLE,)

    class SecurityAttributes(ctypes.Structure):
        _fields_ = [("nLength", w.DWORD), ("lpSecurityDescriptor", w.LPVOID), ("bInheritHandle", w.BOOL)]

    class JobLimits(ctypes.Structure):      # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [("Times", ctypes.c_int64 * 2), ("LimitFlags", w.DWORD), ("WorkingSet", ctypes.c_size_t * 2),
                    ("ActiveLimit", w.DWORD), ("Affinity", ctypes.c_size_t), ("Classes", w.DWORD * 2),
                    ("Io", ctypes.c_uint64 * 6), ("Memory", ctypes.c_size_t * 4)]

    class JobUsage(ctypes.Structure):       # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
        _fields_ = [("Times", ctypes.c_int64 * 4), ("PageFaults", w.DWORD), ("Total", w.DWORD),
                    ("ActiveProcesses", w.DWORD), ("Terminated", w.DWORD)]
else:
    import fcntl

BUSY, HELD, CHECK, SEAL, TIMEOUT = 75, 76, 77, 78, 124


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


class Lock:
    """Exclusive lock that the command inherits: it is free only when holder AND command are gone.

    Windows: <lock>.busy is open without sharing. Linux / macOS: flock() on it.
    """
    def __init__(self, path):
        self.path, self.busy, self.handle = path, path + ".busy", None

    def _try(self):
        if os.name == "nt":
            security = SecurityAttributes(ctypes.sizeof(SecurityAttributes), None, True)
            handle = kernel32.CreateFileW(self.busy, 0x80000000, 0, ctypes.byref(security), 4, 0x80, None)
            if handle == ctypes.c_void_p(-1).value:
                error = ctypes.get_last_error()
                if error in (5, 32):                # access denied while closing, sharing violation
                    return False
                raise ctypes.WinError(error)
            self.handle = handle
            return True
        handle = os.open(self.busy, os.O_RDWR | os.O_CREAT, 0o666)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(handle)
            return False
        self.handle = handle
        return True

    def take(self, wait):
        end = time.monotonic() + wait
        while not self._try():
            if time.monotonic() >= end:
                return False
            time.sleep(0.1)
        return True

    def note(self, text):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(text)

    def drop(self):
        if self.handle is not None:
            kernel32.CloseHandle(self.handle) if os.name == "nt" else os.close(self.handle)
            self.handle = None


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def seal(path):
    with open(path + ".sealed", "w", encoding="utf-8") as f:
        json.dump({"sha256": digest(path), "time": now()}, f)


def unseal(path):
    """True if the seal matches. The seal is removed either way."""
    try:
        with open(path + ".sealed", encoding="utf-8") as f:
            stamp = json.load(f)
        os.remove(path + ".sealed")
        return stamp["sha256"] == digest(path)
    except (OSError, ValueError, KeyError):
        return False


class Job:
    """Windows job object: every process in it ends when the holder ends, even if it is killed."""
    def __init__(self):
        self.handle = kernel32.CreateJobObjectW(None, None)
        limits = JobLimits()
        limits.LimitFlags = 0x2000                      # KILL_ON_JOB_CLOSE
        if not self.handle or not kernel32.SetInformationJobObject(
                self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())

    def start(self, command, lock):
        """Start suspended, put into the job, then let it run: no moment outside the job."""
        info = subprocess.STARTUPINFO(lpAttributeList={"handle_list": [lock.handle]})
        child = subprocess.Popen(command, shell=isinstance(command, str), startupinfo=info, creationflags=0x4)
        if not kernel32.AssignProcessToJobObject(self.handle, int(child._handle)):
            error = ctypes.get_last_error()
            child.kill()
            raise ctypes.WinError(error)
        ntdll.NtResumeProcess(int(child._handle))
        return child

    def end(self):
        """Stop whatever the command left behind and wait until it is gone."""
        kernel32.TerminateJobObject(self.handle, 1)
        usage = JobUsage()
        while kernel32.QueryInformationJobObject(self.handle, 1, ctypes.byref(usage),
                                                 ctypes.sizeof(usage), None) and usage.ActiveProcesses:
            time.sleep(0.01)
        kernel32.CloseHandle(self.handle)


def execute(command, timeout, lock):
    job = Job() if os.name == "nt" else None
    if job:
        child = job.start(command, lock)
    else:
        child = subprocess.Popen(command, shell=isinstance(command, str), start_new_session=True,
                                 pass_fds=(lock.handle,))
    try:
        return child.wait(timeout), False
    except subprocess.TimeoutExpired:
        if not job:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
        return TIMEOUT, True
    finally:
        if job:
            job.end()


def run(a):
    hold = a.lock + ".hold"
    log = open(a.lock + ".log", "a", encoding="utf-8")

    def tell(text, code):
        line = f"{now()} [{a.owner}] {text}"
        print(line, file=sys.stderr)
        log.write(line + "\n")
        log.flush()
        return code

    lock = Lock(a.lock)
    if not lock.take(a.wait):
        return tell(f"BUSY, nothing done: {read(a.lock)}", BUSY)
    try:
        if os.path.exists(hold):
            return tell(f"HELD, nothing done: {read(hold)}", HELD)
        before = read(a.lock)
        if before and not before.startswith("free "):
            tell(f"WARNING, the last writer did not finish, check the document: {before}", 0)
            time.sleep(1)                   # its last child processes are being stopped right now
        lock.note(f"{now()} [{a.owner}] {' '.join(a.command)}")
        if a.check and execute(a.check, a.timeout, lock)[0]:
            return tell(f"CHECK FAILED, nothing done: {a.check}", CHECK)
        for path in a.sealed:               # after the check, so that nothing can change it in between
            if not unseal(path):
                return tell(f"NOT SEALED, nothing done: {path}", SEAL)
        started = time.monotonic()
        tell(f"start {' '.join(a.command)}", 0)
        try:
            code, timed_out = execute(a.command, a.timeout, lock)
        except OSError as error:            # for npm and other .cmd files: cmd /c npm ...
            return tell(f"CANNOT START, nothing done: {error}", 127)
        word = "TIMEOUT, result unknown" if timed_out else "end"
        return tell(f"{word} exit={code} after {time.monotonic() - started:.1f} s", code)
    finally:
        lock.note(f"free since {now()}, last [{a.owner}]")
        lock.drop()
        log.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    for mode in ("run", "hold", "free", "status"):
        p = sub.add_parser(mode)
        p.add_argument("--lock", required=True)
        if mode != "status":
            p.add_argument("--owner", required=True, help="a name that is unique per chat, not per role")
        if mode == "hold":
            p.add_argument("--why", default="")
        if mode == "run":
            p.add_argument("--wait", type=float, default=300, help="seconds to wait for the lock (300)")
            p.add_argument("--timeout", type=float, default=None)
            p.add_argument("--sealed", action="append", default=[], metavar="FILE")
            p.add_argument("--check", metavar="CMD")
            p.add_argument("command", nargs=argparse.REMAINDER)
    sub.add_parser("seal").add_argument("file")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    if a.mode == "seal":
        seal(a.file)
        return 0
    if a.mode == "run":
        a.command = a.command[1:] if a.command[:1] == ["--"] else a.command
        if not a.command:
            ap.error("nothing to run")
        return run(a)
    hold = a.lock + ".hold"
    if a.mode == "status":
        lock = Lock(a.lock)
        print("in use:", "no" if lock.take(0) else "YES")
        lock.drop()
        print("lock:", read(a.lock) or "never used")
        print("hold:", read(hold) or "none")
        return 0
    if a.mode == "hold":
        try:
            with open(hold, "x", encoding="utf-8") as f:
                f.write(f"[{a.owner}] since {now()} {a.why}")
        except FileExistsError:
            print("already held:", read(hold), file=sys.stderr)
            return HELD
        lock = Lock(a.lock)
        quiet = lock.take(0)
        lock.drop()
        print("held" if quiet else "held; a command is still running, wait until it ends")
        return 0 if quiet else BUSY
    if not read(hold).startswith(f"[{a.owner}] "):
        print("not yours:", read(hold) or "no hold", file=sys.stderr)
        return HELD
    os.remove(hold)
    return 0


if __name__ == "__main__":
    sys.exit(main())
