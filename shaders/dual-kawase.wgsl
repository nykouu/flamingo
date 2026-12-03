// Flamingo's frosting for glass (Settings › Appearance › Theme › Blur, Liquid
// Glass): the dual Kawase blur (Marius Bjørge, "Bandwidth-Efficient
// Rendering", SIGGRAPH 2015). session.plm runs it as
//   down 0.5 repeat 4, up 2 repeat 4, grade 1
// s.a.x is the sampling offset (in half pixels of the picture before), s.a.y
// how much of the sharp backdrop the last pass lets through, for a blur that
// is subtly see-through rather than a flat smear.

// down: the middle four times, its four diagonal neighbours once each
fn down(s: Blur) -> vec4<f32> {
    let hp = 0.5 / s.source * s.a.x;
    var c = prev(s, s.uv) * 4.0;
    c += prev(s, s.uv - hp);
    c += prev(s, s.uv + hp);
    c += prev(s, s.uv + vec2<f32>(hp.x, -hp.y));
    c += prev(s, s.uv - vec2<f32>(hp.x, -hp.y));
    return c / 8.0;
}

// up: a ring of eight, the diagonals counted twice
fn up(s: Blur) -> vec4<f32> {
    let hp = 0.5 / s.source * s.a.x;
    var c = prev(s, s.uv + vec2<f32>(-hp.x * 2.0, 0.0));
    c += prev(s, s.uv + vec2<f32>(-hp.x, hp.y)) * 2.0;
    c += prev(s, s.uv + vec2<f32>(0.0, hp.y * 2.0));
    c += prev(s, s.uv + vec2<f32>(hp.x, hp.y)) * 2.0;
    c += prev(s, s.uv + vec2<f32>(hp.x * 2.0, 0.0));
    c += prev(s, s.uv + vec2<f32>(hp.x, -hp.y)) * 2.0;
    c += prev(s, s.uv + vec2<f32>(0.0, -hp.y * 2.0));
    c += prev(s, s.uv + vec2<f32>(-hp.x, -hp.y)) * 2.0;
    return c / 12.0;
}

// grade: a little of what is behind, sharp, through the blur
fn grade(s: Blur) -> vec4<f32> {
    return mix(prev(s, s.uv), input(s, s.uv), s.a.y);
}
