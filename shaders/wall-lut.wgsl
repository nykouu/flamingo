// Adapt to Theme Colors on a video wallpaper (parts/background/background.plm):
// the theme's colour lookup table, the one tools/wall-adapt.py makes with
// lutgen for pictures and that mpv applied to videos, applied here to every
// frame of the `video` service's picture.
//
// A scene's shader can load no file, so the table is drawn inside the group,
// as a strip along the bottom edge (tools/wall-adapt.py strip): a 12 × 12 × 12
// table (red fastest, then green, then blue, as a .cube), each entry a cell of
// 2 × 2 logical pixels, ROW entries a row, STRIP_H pixels tall in all. The
// shader reads the table there with `inside`, and where the strip is it shows
// the row of the picture just above it instead.
//
// s.a.x: how much of the theme's colours (0: the picture as it is);
// s.a.y: the card's corner radius; s.a.z: the strip's left edge on the surface;
// s.b: the card on the surface (x, y, w, h).
// The strip lies along the card's last STRIP_H rows, from s.a.z (the card's
// left edge kept on the surface: an entry off the surface reads nothing), and
// is not clipped: the card's own clip is on the picture only, and the shader
// rounds the strip's rows to the card itself and shows nothing of the strip
// beyond the card.
// (The group's box is padded by a margin the surface's edges cut, so the
// strip is found from the surface: `s.origin`, the box's corner on the
// surface, is in the prelude though the reference does not list it.)

const N: i32 = 12;          // entries along each side of the table
const ROW: i32 = 480;       // entries in a row of the strip (960 logical pixels)
const CELL: f32 = 2.0;      // logical pixels a side of an entry
const STRIP_H: f32 = 8.0;   // the strip's height: ceil(N³ / ROW) rows of CELL

fn entry(s: Shader, i: i32) -> vec3<f32> {
    let row = i / ROW;
    let col = i - row * ROW;
    let at = vec2<f32>(s.a.z, s.b.y + s.b.w - STRIP_H) + vec2<f32>((f32(col) + 0.5) * CELL, (f32(row) + 0.5) * CELL);
    return inside(s, at - s.origin).rgb;
}

fn lookup(s: Shader, c: vec3<f32>) -> vec3<f32> {
    let p = clamp(c, vec3<f32>(0.0), vec3<f32>(1.0)) * f32(N - 1);
    let lo = vec3<i32>(min(floor(p), vec3<f32>(f32(N - 2))));
    let t = p - vec3<f32>(lo);
    let base = lo.x + lo.y * N + lo.z * N * N;
    let c000 = entry(s, base);
    let c100 = entry(s, base + 1);
    let c010 = entry(s, base + N);
    let c110 = entry(s, base + N + 1);
    let c001 = entry(s, base + N * N);
    let c101 = entry(s, base + N * N + 1);
    let c011 = entry(s, base + N * N + N);
    let c111 = entry(s, base + N * N + N + 1);
    let x00 = mix(c000, c100, t.x);
    let x10 = mix(c010, c110, t.x);
    let x01 = mix(c001, c101, t.x);
    let x11 = mix(c011, c111, t.x);
    return mix(mix(x00, x10, t.y), mix(x01, x11, t.y), t.z);
}

// how much of a point is inside the card (its rounded corners), as the clip does
fn card(s: Shader, p: vec2<f32>) -> f32 {
    let half = s.b.zw * 0.5;
    let r = min(s.a.y, min(half.x, half.y));
    let q = abs(p - s.b.xy - half) - half + vec2<f32>(r);
    let d = length(max(q, vec2<f32>(0.0))) + min(max(q.x, q.y), 0.0) - r;
    return clamp(0.5 - d, 0.0, 1.0);
}

fn shade(s: Shader) -> vec4<f32> {
    let p = s.origin + s.pos;
    let top = s.b.y + s.b.w - STRIP_H;
    // the strip: the picture's row just above it, cut to the card; and
    // nothing where the strip runs past the card
    if (p.y >= top && p.y < top + STRIP_H && p.x >= s.a.z && p.x < s.a.z + f32(ROW) * CELL) {
        let c = inside(s, vec2<f32>(p.x, top - 0.5) - s.origin);
        let k = card(s, p);
        if (s.a.x <= 0.0) { return vec4<f32>(c.rgb, c.a * k); }
        return vec4<f32>(mix(c.rgb, lookup(s, c.rgb), s.a.x), c.a * k);
    }
    let c = inside(s, s.pos);
    if (s.a.x <= 0.0) {
        return c;
    }
    return vec4<f32>(mix(c.rgb, lookup(s, c.rgb), s.a.x), c.a);
}
