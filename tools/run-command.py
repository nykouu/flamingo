#!/usr/bin/env python3
"""The Alt+F2 dialog's work (gnome-shell js/ui/runDialog.js).

  run-command.py run TEXT [terminal]   runs it; prints "ok" or "error MESSAGE"
  run-command.py complete TEXT         prints the completed text (or nothing)
  run-command.py history               prints the history, oldest first
  run-command.py remember TEXT         adds TEXT to the history

The history is ~/.local/share/flamingo/command-history (GNOME keeps it in
org.gnome.shell command-history; the same 512 entries at most, no repeats
back to back). Running: the text is split as a shell would
(GLib.shell_parse_argv), ~ expanded, and started on its own; if that fails,
the text is tried as a file or folder (relative to home) and opened with its
default app; if that fails too, the spawn error is shown. With `terminal`
(Ctrl+Enter) it runs inside the terminal Flamingo uses."""
import os, sys, shlex, shutil, subprocess

HOME = os.path.expanduser("~")
HIST = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local/share")), "flamingo", "command-history")
MAX = 512

def history():
    try:
        with open(HIST) as f:
            return [l.rstrip("\n") for l in f if l.strip()]
    except OSError:
        return []

def remember(t):
    t = t.strip()
    if not t:
        return
    h = history()
    if h and h[-1] == t:
        return
    h.append(t)
    os.makedirs(os.path.dirname(HIST), exist_ok=True)
    with open(HIST, "w") as f:
        f.write("\n".join(h[-MAX:]) + "\n")

def terminal():
    """The default terminal (Settings › Apps › Default Apps: tools/terminal.py)."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location("flamingo_terminal", os.path.join(os.path.dirname(os.path.abspath(__file__)), "terminal.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m.cmd()
    except Exception:
        for t in (os.environ.get("TERMINAL"), "kgx", "ptyxis", "gnome-terminal", "kitty", "alacritty", "foot", "wezterm", "konsole", "xfce4-terminal", "xterm"):
            if t and shutil.which(t):
                return t
    return None

def spawn(argv):
    subprocess.Popen(argv, cwd=HOME, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)

def run(text, in_term):
    text = text.strip()
    if not text:
        return "ok"
    try:
        argv = [os.path.expanduser(a) for a in shlex.split(text)]
    except ValueError as e:
        return "error " + str(e)
    if in_term:
        t = terminal()
        if t:
            argv = shlex.split(t) + ["-e"] + argv
    try:
        spawn(argv)
        return "ok"
    except OSError as e:
        err = f"Failed to execute child process “{argv[0]}” ({e.strerror})"
    # not a program: a file or a folder (runDialog.js _run)
    path = os.path.expanduser(text)
    if not os.path.isabs(path):
        path = os.path.join(HOME, path)
    if os.path.exists(path):
        try:
            spawn(["gio", "open", path] if shutil.which("gio") else ["xdg-open", path])
            return "ok"
        except OSError as e:
            return "error " + str(e)
    return "error " + err

def common(names):
    if not names:
        return ""
    a, b = min(names), max(names)
    i = 0
    while i < len(a) and i < len(b) and a[i] == b[i]:
        i += 1
    return a[:i]

def complete(text):
    # runDialog.js: the last word; with a "/" in it, files; otherwise the
    # programs in PATH (its _getCommandCompletion), then files in home
    head, sep, word = text.rpartition(" ")
    pre = head + sep
    if "/" in word or word.startswith("~"):
        full = os.path.expanduser(word)
        d, base = os.path.split(full)
        try:
            names = [n for n in os.listdir(d or ".") if n.startswith(base)]
        except OSError:
            return ""
        c = common(names)
        if not c:
            return ""
        out = word[: len(word) - len(base)] + c
        if len(names) == 1 and os.path.isdir(os.path.join(d, c)):
            out += "/"
        return pre + out
    if not word:
        return ""
    names = set()
    for d in os.environ.get("PATH", "").split(":"):
        try:
            for n in os.listdir(d):
                if n.startswith(word) and os.access(os.path.join(d, n), os.X_OK):
                    names.add(n)
        except OSError:
            pass
    if not names:
        try:
            names = {n for n in os.listdir(HOME) if n.startswith(word)}
        except OSError:
            pass
    c = common(list(names))
    return pre + c if len(c) > len(word) else ""

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(1)
    if a[0] == "run":
        print(run(a[1] if len(a) > 1 else "", len(a) > 2 and a[2] == "terminal"))
    elif a[0] == "complete":
        print(complete(a[1] if len(a) > 1 else ""))
    elif a[0] == "history":
        print("\n".join(history()))
    elif a[0] == "remember":
        remember(a[1] if len(a) > 1 else "")
