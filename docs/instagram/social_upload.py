"""Send the carousels to the Almas back office and load its posting queue (7 a day, 09:00 to 23:00 Morocco time).

    python docs/instagram/social_upload.py            pictures missing on the server, in posting order; each post joins
                                                      the queue only once all its pictures are there
    python docs/instagram/social_upload.py --on       ... then switch the clock on (the first post goes out at the next slot)
    python docs/instagram/social_upload.py --status   what is queued, posted and failed

Reads docs/instagram/carousels/queue.json (made by make_carousels.py), the admin key from %USERPROFILE%/keys/almas-admin.txt
and the server address from cloud/.cloud.json. Every call is curl (this 4G link), the key rides in a header file, never
on the command line. Safe to run again: pictures already on the server are skipped, queue entries are updated in place.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
CAR = HERE / "carousels"
BASE = json.loads((ROOT / "cloud" / ".cloud.json").read_text(encoding="utf-8"))["url"]
KEY = (Path(os.environ["USERPROFILE"]) / "keys" / "almas-admin.txt").read_text(encoding="utf-8").strip()


def say(m):
    print(str(m).encode("ascii", "backslashreplace").decode(), flush=True)


fd, HDR = tempfile.mkstemp(suffix=".txt")
os.close(fd)
Path(HDR).write_text(f"Authorization: Bearer {KEY}", encoding="ascii")


def curl(args, tries=6):
    last = ""
    for i in range(tries):
        r = subprocess.run(["curl", "-sS", "--max-time", "300", "-H", f"@{HDR}"] + args, capture_output=True)
        out = r.stdout.decode("utf-8", "replace")
        if r.returncode == 0 and out.strip().startswith("{"):
            return json.loads(out)
        last = (r.stderr.decode("utf-8", "replace") or out)[:200]
        time.sleep(5 * (i + 1))
    raise SystemExit("failed after %d tries: %s" % (tries, last))


def post(path, body):
    fd2, f = tempfile.mkstemp(suffix=".json")
    os.close(fd2)
    Path(f).write_bytes(json.dumps(body, ensure_ascii=False).encode("utf-8"))
    try:
        return curl(["-X", "POST", "-H", "Content-Type: application/json", "--data-binary", f"@{f}", BASE + path])
    finally:
        os.unlink(f)


def main():
    try:
        st = curl([BASE + "/admin/api/social"])
        if "--status" in sys.argv:
            say(json.dumps({k: st[k] for k in ("on", "queued", "done", "left", "skipped", "next", "last_slot", "slots", "errors")}, indent=1))
            return
        have = set(st.get("images", []))
        queue = json.loads((CAR / "queue.json").read_text(encoding="utf-8"))
        say("%d posts, %d pictures already on the server" % (len(queue), len(have)))
        sent, ready, t0 = 0, [], time.time()
        for n, it in enumerate(queue, 1):
            for name in it["slides"] + ([it["story"]] if it.get("story") else []):
                if name in have:
                    continue
                r = curl(["-X", "PUT", "-H", "Content-Type: image/jpeg", "--data-binary", f"@{CAR / name}",
                          BASE + "/admin/api/social/img/" + name])
                if not r.get("ok"):
                    raise SystemExit("picture refused %s: %s" % (name, r))
                have.add(name)
                sent += 1
            ready.append(it)
            if len(ready) >= 7 or n == len(queue):
                r = post("/admin/api/social/queue", {"items": ready})
                say("queue +%d (post %d of %d, %d pictures sent, %d min)" % (r.get("loaded", 0), n, len(queue), sent, (time.time() - t0) // 60))
                ready = []
                if n <= 7:  # the first day is in: arm the clock now, the rest keeps uploading ahead of it
                    say("clock: %s" % post("/admin/api/social/start", {}))
                    if "--on" in sys.argv:
                        r = post("/admin/api/social/on", {"on": True})
                        say("posting ON: %d queued, next %s, slots %s" % (r["queued"], r["next"], ", ".join(r["slots"])))
        say("done: %d pictures sent" % sent)
    finally:
        os.unlink(HDR)


if __name__ == "__main__":
    main()
