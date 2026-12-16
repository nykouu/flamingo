#!/usr/bin/env python3
"""Flamingo Settings › Sound › Input › Test Microphone: records the input
device in use and plays it back.

  mic-test.py     lines on its output: "rec", then "l 0.42" (how loud it is now,
                  0 to 1, 20 a second), "play" when it plays what it recorded,
                  "done"; "fail …" when it cannot. A line on its input (or
                  MAX s) ends the recording; "quit", or its input closed, all.

parec and paplay (PulseAudio's or PipeWire's, as the rest of Sound uses). The
recording stays in memory: nothing is written to disk.
"""
import array, ctypes, math, os, select, signal, subprocess, sys, time

RATE, MAX, STEP = 48000, 10, 0.05
RAW = ["--raw", "--format=s16le", "--rate=%d" % RATE, "--channels=1", "--client-name=Flamingo"]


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


def asked():
    """What was said on our input, without waiting: None nothing, "" closed."""
    if select.select([sys.stdin], [], [], 0)[0]:
        return sys.stdin.readline()
    return None


def main():
    try:
        rec = subprocess.Popen(["parec", "--latency-msec=50", "--stream-name=Microphone Test"] + RAW,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, preexec_fn=tied)
    except OSError:
        say("fail", "parec is not installed")
        return 1
    n, sound, t0 = int(RATE * STEP) * 2, bytearray(), time.monotonic()
    say("rec")
    while time.monotonic() - t0 < MAX:
        line = asked()
        if line is not None:
            if line.strip() == "quit" or line == "":
                rec.kill()
                return 0
            break
        if not select.select([rec.stdout], [], [], 2)[0]:
            rec.kill()
            say("fail", "no sound comes from the microphone")
            return 1
        chunk = rec.stdout.read(n)
        if not chunk:
            say("fail", "the microphone could not be read")
            return 1
        sound += chunk
        say("l", "%.3f" % loud(chunk))
    rec.kill()
    say("play")
    play = subprocess.Popen(["paplay", "--stream-name=Microphone Test"] + RAW, stdin=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, preexec_fn=tied)
    try:
        for i in range(0, len(sound), n):
            line = asked()
            if line is not None:
                play.kill()
                return 0
            play.stdin.write(sound[i:i + n])
            play.stdin.flush()
            say("l", "%.3f" % loud(sound[i:i + n]))
            time.sleep(STEP * 0.96)
        play.stdin.close()
        play.wait(5)
    except (BrokenPipeError, subprocess.TimeoutExpired):
        play.kill()
    say("done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
