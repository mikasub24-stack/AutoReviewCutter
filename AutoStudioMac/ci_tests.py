"""CI: chay tung module test trong tien trinh rieng, co han gio; tien trinh treo thi in nhung dong cuoi de biet test nao treo."""
import os, subprocess, sys, tempfile, time

LIMIT = int(os.environ.get("CI_TEST_LIMIT", "420"))


def main(mods):
    bad = []
    for m in mods:
        t0 = time.time()
        log = tempfile.NamedTemporaryFile("w+b", suffix=".log", delete=False)
        p = subprocess.Popen([sys.executable, "-X", "faulthandler", "-u", "-m", "unittest", "-v", m], stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        try:
            code = p.wait(timeout=LIMIT)
            state = "exit %d" % code
        except subprocess.TimeoutExpired:
            code, state = -1, "TIMEOUT sau %d giay" % LIMIT
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            else:
                p.kill()
            p.wait()
        log.close()
        text = open(log.name, "rb").read().decode("utf8", "replace")
        print("=== %s: %s (%.0f s)" % (m, state, time.time() - t0), flush=True)
        print("\n".join(text.splitlines()[-30:] if code else text.splitlines()[-4:]), flush=True)
        if code:
            bad.append(m)
    if bad:
        print("LOI/TREO: " + ", ".join(bad), flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
