#version 140
// Flamingo's glass on screen: the last upsample of the dual Kawase blur
// (KWin's onscreen_rounded.frag), cut to the window's rounded box, then
// Flamingo's Window Effect over it (mainline's parts/wm/geometry.plm wm.fx_*):
//   tint        the style's window colour laid over the blur (Glass Tint)
//   refraction  Liquid Glass: near the edge, what is behind is drawn from
//               further in, as a thick lens bends it (Glass Curvature)
//   dispersion  Liquid Glass: red and blue bent a little apart
//   highlight   a rim of light, brightest on the top edge (a fixed light
//               above the screen, as mainline's wm.fx_shx / wm.fx_shy)
// SPDX-License-Identifier: GPL-2.0-or-later

#include "sdf.glsl"

uniform sampler2D texUnit;
uniform mat4 colorMatrix;
uniform float offset;
uniform vec2 halfpixel;
uniform vec4 box;          // the window's box: centre, half size (device px)
uniform vec4 cornerRadius;
uniform float opacity;
uniform vec4 tint;         // rgb, and how much of it
uniform vec2 texSize;      // the blurred picture's size (device px)
uniform float refraction;  // how far the edge bends (device px; 0: none)
uniform float band;        // how far in from the edge it bends (device px)
uniform float dispersion;  // 0 to 1
uniform float highlight;   // 0 to 1
uniform float scale;       // device px per logical px

in vec2 uv;
in vec2 vertex;

out vec4 fragColor;

vec4 blurAt(vec2 p)
{
    vec4 sum = texture(texUnit, p + vec2(-halfpixel.x * 2.0, 0.0) * offset);
    sum += texture(texUnit, p + vec2(-halfpixel.x, halfpixel.y) * offset) * 2.0;
    sum += texture(texUnit, p + vec2(0.0, halfpixel.y * 2.0) * offset);
    sum += texture(texUnit, p + vec2(halfpixel.x, halfpixel.y) * offset) * 2.0;
    sum += texture(texUnit, p + vec2(halfpixel.x * 2.0, 0.0) * offset);
    sum += texture(texUnit, p + vec2(halfpixel.x, -halfpixel.y) * offset) * 2.0;
    sum += texture(texUnit, p + vec2(0.0, -halfpixel.y * 2.0) * offset);
    sum += texture(texUnit, p + vec2(-halfpixel.x, -halfpixel.y) * offset) * 2.0;
    return sum / 12.0;
}

float sdf(vec2 p)
{
    return sdfRoundedBox(p, box.xy, box.zw, cornerRadius);
}

void main(void)
{
    float f = sdf(vertex);
    // the way out of the box here (y downwards, as the vertices are)
    vec2 g = vec2(sdf(vertex + vec2(1.0, 0.0)) - sdf(vertex - vec2(1.0, 0.0)),
                  sdf(vertex + vec2(0.0, 1.0)) - sdf(vertex - vec2(0.0, 1.0)));
    vec2 n = length(g) > 0.0001 ? normalize(g) : vec2(0.0);

    // 0 deep inside, 1 on the edge
    float t = band > 0.0 ? clamp(1.0 + f / band, 0.0, 1.0) : 0.0;
    vec3 rgb;
    if (refraction > 0.0 && t > 0.0) {
        // (a lens's edge: the bend grows quickly towards the rim)
        float bend = refraction * t * t * t;
        vec2 d = -n * bend / texSize;
        float spread = dispersion * 0.18;
        rgb = vec3(blurAt(uv + d * (1.0 + spread)).r,
                   blurAt(uv + d).g,
                   blurAt(uv + d * (1.0 - spread)).b);
    } else {
        rgb = blurAt(uv).rgb;
    }
    rgb = (vec4(rgb, 1.0) * colorMatrix).rgb;
    rgb = mix(rgb, tint.rgb, tint.a);

    if (highlight > 0.0) {
        // the rim: two device pixels at the edge, the top brightest; and a
        // soft sheen inside the bending band
        float rim = smoothstep(-2.0 * scale, 0.0, f);
        float light = 0.35 + 0.65 * max(0.0, -n.y);
        rgb += vec3(highlight * (rim * 0.30 * light + t * t * t * t * 0.06));
    }

    float df = fwidth(f);
    float inside = 1.0 - clamp(0.5 + f / df, 0.0, 1.0);
    fragColor = vec4(clamp(rgb, 0.0, 1.0), 1.0) * opacity * inside;
}
