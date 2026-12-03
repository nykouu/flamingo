#!/usr/bin/env python3
"""Flamingo's clipboard history (Quick Settings › Clipboard;
logic/clipboard.luau). wl-paste --watch tells it each text that is copied;
the last 30 are kept in ~/.cache/flamingo/clipboard/history.json (on this
machine only), unless the history is off. A copy a password manager marks
as secret (x-kde-passwordManagerHint) is never kept.

  clipboard.py watch     a JSON line now and after each copy: {on, n, items}
  clipboard.py copy N    copies item N (0 the newest) again
  clipboard.py clear     empties the history
  clipboard.py on|off    keeps copies, or stops (and empties the history)
  clipboard.py seen      (wl-paste runs this with what was copied)
"""
import json, os, re, shutil, subprocess, sys

DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "clipboard")
HIST = os.path.join(DIR, "history.json")
OFF = os.path.join(DIR, "off")
KEEP = 30
SHOW = 8

def load():
    try:
        h = json.load(open(HIST))
        return [t for t in h if isinstance(t, str)]
    except Exception:
        return []

def save(h):
    os.makedirs(DIR, exist_ok=True)
    tmp = HIST + ".tmp"
    with open(tmp, "w") as f:
        json.dump(h[:KEEP], f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, HIST)

def preview(t):
    t = re.sub(r"\s+", " ", t).strip()
    return t[:80] + ("…" if len(t) > 80 else "")

def state():
    h = load()
    on = not os.path.exists(OFF)
    return json.dumps({"on": on, "n": min(len(h), SHOW), "items": [preview(t) for t in h[:SHOW]]})

def seen():
    data = sys.stdin.buffer.read(1 << 20)
    if os.path.exists(OFF):
        return
    try:
        types = subprocess.run(["wl-paste", "--list-types"], capture_output=True, text=True, timeout=2).stdout
    except Exception:
        types = ""
    if "x-kde-passwordManagerHint" in types:
        return
    t = data.decode("utf-8", "replace")
    if not t.strip():
        return
    h = [x for x in load() if x != t]
    h.insert(0, t)
    save(h)
    print(state(), flush=True)

def main(a):
    cmd = a[0] if a else "watch"
    if cmd == "watch":
        print(state(), flush=True)
        if not shutil.which("wl-paste"):
            sys.exit("missing: wl-clipboard")
        os.execvp("wl-paste", ["wl-paste", "--type", "text", "--watch", sys.executable, os.path.abspath(__file__), "seen"])
    elif cmd == "seen":
        seen()
    elif cmd == "copy":
        h = load()
        k = int(a[1]) if len(a) > 1 else 0
        if 0 <= k < len(h):
            p = subprocess.Popen(["wl-copy"], stdin=subprocess.PIPE, start_new_session=True)
            p.communicate(h[k].encode())
    elif cmd == "clear":
        save([])
        print(state())
    elif cmd in ("on", "off"):
        os.makedirs(DIR, exist_ok=True)
        if cmd == "off":
            open(OFF, "w").close()
            save([])
        elif os.path.exists(OFF):
            os.remove(OFF)
        print(state())
    else:
        sys.exit("unknown: " + cmd)

if __name__ == "__main__":
    main(sys.argv[1:])
