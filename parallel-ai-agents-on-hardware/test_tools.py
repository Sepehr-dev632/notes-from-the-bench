"""Tests for onewriter.py and logclock.py. Run: python -m unittest -v test_tools"""
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WRITER = os.environ.get("ONEWRITER") or os.path.join(HERE, "onewriter.py")
CLOCK = os.path.join(HERE, "logclock.py")
PY = sys.executable
# A "document" write that breaks if two processes do it at once: read, wait, write back.
ADD_ONE = "import sys,time;p=sys.argv[1];n=int(open(p).read());time.sleep(.02);open(p,'w').write(str(n+1))"


# Writes its name every 5 ms for 4 s, and starts a grandchild that does the same.
NOISY = """import subprocess,sys,time
if len(sys.argv)<4: subprocess.Popen([sys.executable,'-c',sys.argv[2],sys.argv[1],sys.argv[2],'grandchild'])
end=time.time()+4
while time.time()<end:
    with open(sys.argv[1],'a') as f: f.write('A')
    time.sleep(.005)
"""
QUIET = "import sys,time\nfor _ in range(100):\n    open(sys.argv[1],'a').write('B'); time.sleep(.01)"


class OneWriter(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.lock = os.path.join(self.dir.name, "doc.lock")
        self.doc = os.path.join(self.dir.name, "doc")
        self.put(self.doc, "0")

    def tearDown(self):
        self.dir.cleanup()

    def put(self, path, text):
        with open(path, "w") as f:
            f.write(text)

    def get(self, path):
        with open(path) as f:
            return f.read()

    def args(self, *options, owner="a", code="pass"):
        return [PY, WRITER, "run", "--lock", self.lock, "--owner", owner, *options, "--", PY, "-c", code, self.doc]

    def run_it(self, *options, **kw):
        return subprocess.run(self.args(*options, **kw), capture_output=True, text=True).returncode

    def tool(self, *args):
        return subprocess.run([PY, WRITER, *args], capture_output=True, text=True).returncode

    def test_no_update_is_lost(self):
        jobs = [subprocess.Popen(self.args("--wait", "60", owner=f"w{i}", code=ADD_ONE), stderr=subprocess.DEVNULL)
                for i in range(20)]
        self.assertEqual([j.wait() for j in jobs], [0] * 20)
        self.assertEqual(self.get(self.doc), "20")

    def test_busy_then_free_after_a_crash(self):
        first = subprocess.Popen(self.args(code="import time;time.sleep(30)"), stderr=subprocess.DEVNULL)
        time.sleep(1)
        self.assertEqual(self.run_it("--wait", "0"), 75)
        first.kill()                                    # the holder dies without cleaning up
        first.wait()
        self.assertEqual(self.run_it("--wait", "2"), 0)

    def test_killed_holder_never_lets_two_writers_in(self):
        for n in range(8):
            doc = os.path.join(self.dir.name, f"doc{n}")
            first = subprocess.Popen(self.args(code=NOISY)[:-1] + [doc, NOISY], stderr=subprocess.DEVNULL)
            while not os.path.exists(doc) or os.path.getsize(doc) < 40:
                time.sleep(0.01)
            second = subprocess.Popen(self.args("--wait", "20", owner="b", code=QUIET)[:-1] + [doc],
                                      stderr=subprocess.DEVNULL)       # already waiting for the lock
            time.sleep(0.4)
            first.kill()
            self.assertEqual(second.wait(), 0)
            time.sleep(0.3)
            text = self.get(doc)
            self.assertIn("B" * 100, text)
            self.assertNotIn("BA", text, f"round {n}: the first command wrote after the second began")

    def test_background_process_ends_before_the_lock(self):
        doc = os.path.join(self.dir.name, "bg")
        command = self.args("--timeout", "1", code=NOISY)[:-1] + [doc, NOISY]
        self.assertEqual(subprocess.run(command, stderr=subprocess.DEVNULL).returncode, 124)
        size = os.path.getsize(doc)
        time.sleep(0.5)
        self.assertEqual(os.path.getsize(doc), size)

    def test_output_of_the_command_is_passed_on(self):
        r = subprocess.run(self.args(code="print('hello')"), capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "hello")

    def test_hold_and_owner(self):
        self.assertEqual(self.tool("hold", "--lock", self.lock, "--owner", "human"), 0)
        self.assertEqual(self.run_it(code=ADD_ONE), 76)
        self.assertEqual(self.tool("free", "--lock", self.lock, "--owner", "hum"), 76)
        self.assertEqual(self.tool("free", "--lock", self.lock, "--owner", "human"), 0)
        self.assertEqual(self.run_it(code=ADD_ONE), 0)
        self.assertEqual(self.get(self.doc), "1")

    def test_seal_is_checked_and_used_up(self):
        batch = os.path.join(self.dir.name, "batch.json")
        self.put(batch, "{}")
        self.assertEqual(self.run_it("--sealed", batch), 78)
        self.tool("seal", batch)
        self.assertEqual(self.run_it("--sealed", batch), 0)
        self.assertEqual(self.run_it("--sealed", batch), 78)
        self.tool("seal", batch)
        self.put(batch, "{ }")
        self.assertEqual(self.run_it("--sealed", batch), 78)

    def test_check_timeout_exit_code_and_log(self):
        self.assertEqual(self.run_it("--check", "exit 3", code=ADD_ONE), 77)
        self.assertEqual(self.get(self.doc), "0")
        begun = time.monotonic()
        self.assertEqual(self.run_it("--timeout", "1", code="import time;time.sleep(30)"), 124)
        self.assertLess(time.monotonic() - begun, 10)
        self.assertEqual(self.run_it(code="raise SystemExit(5)"), 5)
        batch = os.path.join(self.dir.name, "batch")
        open(batch, "w").close()
        subprocess.run([PY, WRITER, "seal", batch])
        self.assertEqual(self.run_it("--sealed", batch, "--check", "exit 3", code=ADD_ONE), 77)
        self.assertEqual(self.run_it("--sealed", batch, "--check", f"echo x> {batch}", code=ADD_ONE), 78)
        missing = [PY, WRITER, "run", "--lock", self.lock, "--owner", "a", "--", "no-such-program"]
        self.assertEqual(subprocess.run(missing, capture_output=True).returncode, 127)
        log = self.get(self.lock + ".log")
        for word in ("CHECK FAILED, nothing done", "TIMEOUT, result unknown", "exit=5"):
            self.assertIn(word, log)


class LogClock(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.log = os.path.join(self.dir.name, "log.md")
        self.git("init")

    def git(self, *args, when="2026-01-10T08:00:00 +0330"):
        env = dict(os.environ, GIT_COMMITTER_DATE=when, GIT_AUTHOR_DATE=when)
        subprocess.run(["git", "-C", self.dir.name, "-c", "user.name=t", "-c", "user.email=t",
                        "-c", "core.autocrlf=false", *args], check=True, capture_output=True, env=env)

    def commit(self, text, when):
        with open(self.log, "a", newline="") as f:
            f.write(text)
        self.git("add", "log.md")
        self.git("commit", "-m", "x", when=when)

    def clock(self, *args):
        r = subprocess.run([PY, CLOCK, self.log, *args], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_times_from_the_future_are_found(self):
        self.commit("# Day 1\n", "2026-01-10T21:30:00 +0330")
        self.commit("## Routing (21:50-22:10)\ntext 23:59\n## Audit (05:10-05:50:09)\n## Ratio 1:10, 10:99\n",
                    "2026-01-10T22:16:00 +0330")
        code, out = self.clock()
        self.assertEqual(code, 1)
        self.assertIn("2 headings with a time, 1 written after their own commit, worst 454 min", out)
        self.assertIn("line    4  written 05:50  committed 01-10 22:16", out)
        self.assertEqual(self.clock("--limit", "600")[0], 0)

    def test_correct_log_committed_the_next_day_passes(self):
        self.commit("# Log\n", "2026-01-10T08:00:00 +0330")
        self.commit("## Work 17:00\n## Work 23:40\n", "2026-01-11T09:00:00 +0330")
        self.commit("## Work 08:20\n", "2026-01-12T21:00:00 +0330")
        code, out = self.clock()
        self.assertEqual(code, 0, out)
        self.assertIn("3 headings with a time, 0 written after", out)
        self.commit("## Work 17:00\n", "2026-01-12T21:30:00 +0330")       # late entry, not the future
        self.assertEqual(self.clock()[0], 0)
        self.commit("## Work 23:00\n", "2026-01-12T21:40:00 +0330")       # really from the future
        self.assertEqual(self.clock()[0], 1)

    def test_first_commit_untracked_and_crlf(self):
        self.commit("## Work 17:00\n", "2026-01-11T09:00:00 +0330")
        code, out = self.clock()
        self.assertEqual(code, 0)
        self.assertIn("1 cannot be judged", out)
        with open(self.log, "w", newline="") as f:
            f.write("## Work 17:00\r\n")
        self.assertIn("1 headings with a time", self.clock()[1])
        self.log = os.path.join(self.dir.name, "other.md")
        code, out = self.clock()
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", out)


if __name__ == "__main__":
    unittest.main()
