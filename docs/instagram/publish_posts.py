"""Post the 34 Almas feed posts in order (01 ... 34, welcome last), resumable.
   publish_posts.py fb          -> Facebook Page photo posts (caption_fb, clickable link), 25 s apart
   publish_posts.py ig [N]      -> Instagram feed posts (caption_ig), at most N this run (default: what the quota allows)
Done posts are kept in posts-done.json, so a re-run skips them."""
import json, os, subprocess, sys, time
from pathlib import Path

POSTS = Path("C:/Users/Elamr/Music/APPS/Android Apps/Almas/docs/instagram/posts")
WORK = Path(os.environ["LOCALAPPDATA"]) / "Temp" / "tt" / "ig"
WORK.mkdir(parents=True, exist_ok=True)
DONE = WORK / "posts-done.json"
PAGE = "1378518105352280"
IG = "17841477424722777"
TOKEN = open(Path(os.environ["USERPROFILE"]) / "keys" / "almas-meta-manager.txt", encoding="utf-8").read().strip()
KEYS = Path("C:/Users/Elamr/keys/zawajmubarak")
HURL = json.loads((KEYS / "server.json").read_text(encoding="utf-8"))["url"]
HKEY = json.loads((KEYS / "admin.json").read_text(encoding="utf-8"))["key"]
G = "https://graph.facebook.com/v24.0/"


def curl(args, tries=4):
    r = None
    for i in range(tries):
        r = subprocess.run(["curl", "-s", "-S", "--max-time", "240"] + args, capture_output=True)
        if r.returncode == 0 and r.stdout.strip():
            return json.loads(r.stdout.decode("utf-8", "replace"))
        time.sleep(5 * (i + 1))
    raise RuntimeError("curl failed: " + r.stderr.decode()[:200])


def text_file(name, text):
    p = WORK / (sys.argv[1] + "-" + name)
    p.write_bytes(text.encode("utf-8"))
    return str(p)


def handoff(jpg):
    for i in range(6):
        out = curl(["-X", "PUT", HURL + "/admin/handoff/" + jpg.name, "-H", "Authorization: Bearer " + HKEY,
                    "-H", "Content-Type: image/jpeg", "--data-binary", "@" + str(jpg)])
        if "path" in out:
            return HURL + out["path"]
        print("  hand-off refused, retry:", str(out)[:120], flush=True)
        time.sleep(10 * (i + 1))
    raise RuntimeError("hand-off kept failing")


def page_token():
    return curl(["-H", "Authorization: Bearer " + TOKEN, G + PAGE + "?fields=access_token"])["access_token"]


def post_fb(p, tok):
    cap = text_file("cap.txt", p["caption_fb"])
    out = curl(["-X", "POST", "-H", "Authorization: Bearer " + tok, "-F", "source=@" + str(POSTS / p["file"]) + ";type=image/jpeg",
                "-F", "message=<" + cap, "-F", "published=true", G + PAGE + "/photos"])
    return out.get("post_id") or out.get("id"), out


def post_ig(p):
    url = handoff(POSTS / p["file"])
    cap = text_file("cap.txt", p["caption_ig"])
    c = curl(["-X", "POST", "-H", "Authorization: Bearer " + TOKEN, "--data-urlencode", "image_url=" + url,
              "--data-urlencode", "caption@" + cap, G + IG + "/media"])
    if "id" not in c:
        return None, c
    for _ in range(40):
        st = curl(["-H", "Authorization: Bearer " + TOKEN, G + c["id"] + "?fields=status_code"])
        if st.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"):
            break
        time.sleep(3)
    if st.get("status_code") != "FINISHED":
        return None, st
    out = curl(["-X", "POST", "-H", "Authorization: Bearer " + TOKEN, "--data-urlencode", "creation_id=" + c["id"], G + IG + "/media_publish"])
    return out.get("id"), out


def main():
    where = sys.argv[1]
    global DONE
    DONE = WORK / f"posts-done-{where}.json"   # one file per channel, so both can run at once
    done = {where: json.loads(DONE.read_text())} if DONE.exists() else {where: {}}
    posts = json.loads((POSTS / "posts.json").read_text(encoding="utf-8"))
    left = int(sys.argv[2]) if len(sys.argv) > 2 else 999
    if where == "ig":
        q = curl(["-H", "Authorization: Bearer " + TOKEN, G + IG + "/content_publishing_limit?fields=quota_usage,config"])["data"][0]
        left = min(left, q["config"]["quota_total"] - q["quota_usage"])
        print("instagram quota left:", left, flush=True)
    tok = page_token() if where == "fb" else None
    for p in posts:
        if p["file"] in done[where]:
            continue
        if left <= 0:
            break
        pid, out = post_fb(p, tok) if where == "fb" else post_ig(p)
        if not pid:
            print("STOP:", p["file"], json.dumps(out, ensure_ascii=False)[:300], flush=True)
            sys.exit(1)
        done[where][p["file"]] = pid
        DONE.write_text(json.dumps(done[where], indent=1))
        left -= 1
        print(where, "posted", len(done[where]), p["file"], flush=True)
        time.sleep(25 if where == "fb" else 5)
    print(where, "DONE", len(done[where]), "of", len(posts), flush=True)


if __name__ == "__main__":
    main()
