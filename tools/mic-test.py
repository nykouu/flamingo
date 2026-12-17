#!/usr/bin/env python3
"""Flamingo Settings › Sound › Input › Test Microphone: the input device in
use, heard live through the output in use.

  mic-test.py     lines on its output: "on" once it is heard, then "l 0.42"
                  (how loud it is now, 0 to 1, 20 a second); "fail …" when it
                  cannot. Any line on its input, or its input closed (Settings
                  has gone), ends it.

parec into paplay (PulseAudio's or PipeWire's, as the rest of Sound uses),
10 ms at a time: what the output cannot take at once is dropped, so that the
delay stays short however long it is on. Nothing is kept or written to disk.
"""
import array, ctypes, fcntl, math, os, select, signal, subprocess, sys

RATE, STEP, METER = 48000, 0.01, 5         # (a level every METER steps)
F_SETPIPE_SZ = 1031
RAW = ["--raw", "--format=s16le", "--rate=%d" % RATE, "--channels=1", "--client-name=Flamingo",
       "--stream-name=Microphone Test", "--latency-msec=20"]


def tied():
    # (it ends when this program does, however that ends)
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)


def say(*a):
    try:
        print(*a, flush=True)
    except BrokenPipeError:
        os._exit(0)


def loud(chunk):
    """How loud, as a meter shows it: -60 dB is 0, full scale 1."""
    a = array.array("h", chunk[:len(chunk) // 2 * 2])
    if not a:
        return 0.0
    peak = max(abs(min(a)), abs(max(a))) / 32768
    return 0.0 if peak < 0.001 else min(1.0, 1 + math.log10(peak) / 3)


def monitor(rec, play):
    n = int(RATE * STEP) * 2
    heard, on, odd = bytearray(), False, b""
    src, out = rec.stdout.fileno(), play.stdin.fileno()
    os.set_blocking(out, False)
    try:
        # (a page: 43 ms, the most that waits between the two)
        fcntl.fcntl(out, F_SETPIPE_SZ, 4096)
    except OSError:
        pass
    while True:
        ready = select.select([src, sys.stdin], [], [], 3)[0]
        if sys.stdin in ready:
            return None
        if not ready:
            return "no sound comes from the microphone"
        chunk = os.read(src, n)
        if not chunk:
            return "the microphone could not be read"
        # (whole samples only: half of one would shift all that follow)
        chunk = odd + chunk
        cut = len(chunk) // 2 * 2
        chunk, odd = chunk[:cut], chunk[cut:]
        if not chunk:
            continue
        try:
            # (up to a page, a pipe takes all of it or nothing)
            os.write(out, chunk)
        except BlockingIOError:
            pass
        except BrokenPipeError:
            return "the output could not be played to"
        if not on:
            on = True
            say("on")
        heard += chunk
        if len(heard) >= n * METER:
            say("l", "%.3f" % loud(bytes(heard)))
            heard.clear()


def main():
    started = []
    try:
        rec = subprocess.Popen(["parec"] + RAW, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, preexec_fn=tied)
        started.append(rec)
        play = subprocess.Popen(["paplay"] + RAW, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, preexec_fn=tied)
        started.append(play)
        failed = monitor(rec, play)
    except OSError:
        failed = "parec or paplay is not installed"
    finally:
        for p in started:
            p.kill()
    if failed:
        say("fail", failed)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
