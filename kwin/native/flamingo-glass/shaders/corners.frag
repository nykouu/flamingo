#version 140
// Flamingo's rounded corners for a window that draws its own shadow (GTK's,
// Firefox's: the shadow is in the window's picture, so KWin's own rounding,
// which cuts the whole picture, cannot be used). The frame's corners are cut
// to the radius, and what was there becomes the shadow just outside of it.
// The rest is KWin's base.frag for an offscreen window.
// SPDX-License-Identifier: GPL-2.0-or-later

#include "sdf.glsl"
#include "saturation.glsl"
#include "colormanagement.glsl"

uniform sampler2D sampler;
uniform vec4 box;          // the frame: centre, half size (device px, from its corner)
uniform vec4 cornerRadius;
uniform vec4 modulation;

in vec2 texcoord0;
in vec2 position0;

out vec4 fragColor;

void main(void)
{
    vec4 result = texture(sampler, texcoord0);

    // (how the picture's coordinates go with the window's, whichever way up;
    // out here: a derivative has no value inside a branch)
    vec2 s = (dFdx(texcoord0) + dFdy(texcoord0)) / (dFdx(position0) + dFdy(position0));
    vec2 p = position0 - box.xy;
    vec2 a = abs(p);
    float f = sdfRoundedBox(position0, box.xy, box.zw, cornerRadius);
    float cut = clamp(0.5 + f / max(fwidth(f), 0.0001), 0.0, 1.0);
    if (cut > 0.0 && a.x < box.z && a.y < box.w) {
        // out from here, away from the corner's circle, to just past the frame
        float r = cornerRadius.x;
        vec2 d = normalize(max(a - (box.zw - vec2(r)), vec2(0.001)));
        vec2 room = (box.zw - a) / max(d, vec2(0.001));
        vec2 off = sign(p) * d * (min(room.x, room.y) + 1.5);
        vec4 shadow = textureLod(sampler, texcoord0 + off * s, 0.0);
        if (result.a > shadow.a) {
            result = mix(result, shadow, cut);
        }
    }

    result = encodingToNits(result, sourceNamedTransferFunction, sourceTransferFunctionParams.x, sourceTransferFunctionParams.y);
    result.rgb = (colorimetryTransform * vec4(result.rgb, 1.0)).rgb;
    result = adjustSaturation(result);
    result *= modulation;
    result.rgb = doTonemapping(result.rgb);
    fragColor = nitsToDestinationEncoding(result);
}
