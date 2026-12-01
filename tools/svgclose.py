"""Close every subpath of an SVG path, the way SVG's fill closes them implicitly,
without moving anything: a relative moveto that followed an unclosed subpath is
rewritten as an absolute one (closing changes the current point), and empty
trailing subpaths ("m0 0") are dropped."""
import re
NUM = r'[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?'
ARGS = dict(M=2, L=2, H=1, V=1, C=6, S=4, Q=4, T=2, A=7, Z=0)

def tokens(d):
    for m in re.finditer(r'([MmLlHhVvCcSsQqTtAaZz])|(' + NUM + ')', d):
        yield m.group(1) or float(m.group(2))

def fmt(v):
    s = ('%.6f' % v).rstrip('0').rstrip('.')
    return s if s not in ('-0', '') else '0'

def close_subpaths(d):
    toks = list(tokens(d))
    i = 0
    cx = cy = sx = sy = 0.0
    out = []           # list of (cmd, [args]) in original form, may be rewritten
    subs = []          # subpaths: list of command lists
    cur = None
    closed = True
    while i < len(toks):
        c = toks[i]; i += 1
        U = c.upper(); rel = c.islower(); n = ARGS[U]
        if U == 'Z':
            cur.append(('z', [])); cx, cy = sx, sy; closed = True
            continue
        first = True
        while True:
            args = toks[i:i + n] if n else []
            if n and (len(args) < n or any(isinstance(a, str) for a in args)):
                break
            i += n
            if U == 'M' and first:
                x, y = args
                if rel: x += cx; y += cy
                cur = [('M', [x, y])]; subs.append(cur); closed = False
                cx, cy = sx, sy = x, y
                first = False
                cmd_rel = 'l' if rel else 'L'
                continue
            cmd = c if U != 'M' else cmd_rel
            # advance the current point
            if U in ('M', 'L', 'T'):
                x, y = args[0], args[1]
                cx, cy = (cx + x, cy + y) if rel else (x, y)
            elif U == 'H':
                cx = cx + args[0] if rel else args[0]
            elif U == 'V':
                cy = cy + args[0] if rel else args[0]
            elif U in ('C', 'S', 'Q'):
                x, y = args[-2], args[-1]
                cx, cy = (cx + x, cy + y) if rel else (x, y)
            elif U == 'A':
                x, y = args[5], args[6]
                cx, cy = (cx + x, cy + y) if rel else (x, y)
            cur.append((cmd, args))
            if not n:
                break
        # numbers exhausted for this command
    parts = []
    for sp in subs:
        if len(sp) <= 1:
            continue                      # an empty subpath, like the trailing m0 0
        s = ''.join(c + ' '.join(fmt(a) for a in args) + ' ' for c, args in sp).strip()
        if sp[-1][0] != 'z':
            s += 'z'
        parts.append(s)
    return ''.join(parts)

if __name__ == '__main__':
    import sys
    print(close_subpaths(sys.argv[1]))
