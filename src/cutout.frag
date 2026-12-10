// Cuts the player out of the room using a photo of the empty room (Background/plate.png).
//
// The room has a white screen behind the player. Where the photo shows that screen, a camera
// pixel belongs to the player when it looks different from the photo. Everywhere else (shelves,
// the room past the screen's edges) is always background: a dark sleeve in front of a dark
// shelf cannot be told apart, so it is not tried.
//
// input 0 = camera, input 1 = background photo
// uKey   x = threshold, y = softness, z = 1 when a photo exists,
//        w = how much darker than the photo still counts as background (the screen's shadows)
// uGain  rgb = live camera brightness / photo brightness (from src/background.py)
// Output is premultiplied: rgb = camera * alpha, a = alpha.
uniform vec4 uKey;
uniform vec4 uGain;

out vec4 fragColor;

// How different the camera colour is from the background colour here, 0..1.
float differs(vec3 c, vec3 bg) {
    float lum = max(dot(c, vec3(1.0 / 3.0)), 1e-3);
    float blum = max(dot(bg, vec3(1.0 / 3.0)), 1e-3);
    float hue = length(c / lum - bg / blum) * smoothstep(0.06, 0.2, min(lum, blum));
    float darker = (blum - lum) / blum;
    float brighter = (lum - blum) / max(blum, 0.1);
    float score = max(hue * 1.2, max((darker - uKey.w) * 1.6, (brighter - 0.3) * 0.8));
    return clamp((score - uKey.x) / uKey.y, 0.0, 1.0);
}

float playerAt(vec2 uv) {
    vec3 c = texture(sTD2DInputs[0], uv).rgb;
    vec3 bg = texture(sTD2DInputs[1], uv).rgb * uGain.rgb;
    // Is this part of the photo the white screen? (bright and nearly colourless)
    float hi = max(max(bg.r, bg.g), bg.b);
    float sat = (hi - min(min(bg.r, bg.g), bg.b)) / max(hi, 1e-3);
    float screen = smoothstep(0.4, 0.55, hi) * (1.0 - smoothstep(0.18, 0.3, sat));
    return differs(c, bg) * screen;
}

void main()
{
    vec2 uv = vUV.st;
    vec3 c = texture(sTD2DInputs[0], uv).rgb;
    if (uKey.z < 0.5) {   // no photo yet: show the whole camera picture
        fragColor = TDOutputSwizzle(vec4(c, 1.0));
        return;
    }
    // Average five samples two pixels apart, which removes single-pixel speckle.
    vec2 px = uTDOutputInfo.res.xy * 2.0;
    float a = (playerAt(uv) * 2.0 + playerAt(uv + vec2(px.x, 0.0)) + playerAt(uv - vec2(px.x, 0.0))
             + playerAt(uv + vec2(0.0, px.y)) + playerAt(uv - vec2(0.0, px.y))) / 6.0;
    a = smoothstep(0.15, 0.85, a);
    fragColor = TDOutputSwizzle(vec4(c * a, a));
}
