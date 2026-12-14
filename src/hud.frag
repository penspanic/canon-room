// The HUD's shapes (GLSL TOP /project1/room/hud_shapes); its words are Text TOPs (src/hud.py).
//   slots   the progression, one rounded box per chord along the top left; the one playing is
//           filled; under them the bar's four beats
//   aim     a pill at the bottom in the colour of the mirror the instrument points at
// Pixels on the 1280 x 720 picture, measured from the top left (as src/hud.py).
uniform vec4 uSlots;    // x = count, y = playing (-1 none), z = beat in bar 0..3, w = phase in the beat
uniform vec4 uGeom;     // x = left, y = top, z = slot width, w = slot height
uniform vec4 uGap;      // x = gap between slots, y = the aim pill's width
uniform vec4 uAim;      // rgb = colour, a = how surely it points there (0 = at the camera)

out vec4 fragColor;

float box(vec2 p, vec2 c, vec2 h, float r)
{
    vec2 q = abs(p - c) - h + r;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}

void main()
{
    vec2 res = uTDOutputInfo.res.zw;
    vec2 p = vec2(vUV.s * res.x, (1.0 - vUV.t) * res.y);
    vec4 col = vec4(0.0);

    int n = int(uSlots.x + 0.5);
    int cur = int(floor(uSlots.y + 0.5));
    for (int i = 0; i < 8; i++) {
        if (i >= n) break;
        vec2 c = vec2(uGeom.x + float(i) * (uGeom.z + uGap.x) + uGeom.z * 0.5, uGeom.y + uGeom.w * 0.5);
        float d = box(p, c, vec2(uGeom.z, uGeom.w) * 0.5, 7.0);
        float edge = 1.0 - smoothstep(0.0, 1.2, abs(d) - 0.6);
        float inside = 1.0 - smoothstep(-0.5, 0.5, d);
        bool on = i == cur;
        vec4 s = vec4(vec3(1.0), (on ? 0.85 : 0.28) * edge + (on ? 0.16 : 0.04) * inside);
        col = max(col, vec4(s.rgb * s.a, s.a));
    }

    // The bar's four beats, a row under the slots: the one sounding now bright and fading through
    // the beat, the ones gone dim. Beat 1 orange, the rest blue, as the floor's pads.
    if (n > 0) {
        int beat = int(uSlots.z + 0.5);
        for (int b = 0; b < 4; b++) {
            // one under each of the first four slots, as wide as a slot
            vec2 c = vec2(uGeom.x + float(b) * (uGeom.z + uGap.x) + uGeom.z * 0.5, uGeom.y + uGeom.w + 14.0);
            float d = box(p, c, vec2(uGeom.z * 0.5 - 4.0, 3.0), 3.0);
            float a = 1.0 - smoothstep(-0.6, 0.6, d);
            float lit = b == beat ? 1.0 - 0.55 * uSlots.w : (b < beat ? 0.35 : 0.12);
            vec3 tone = b == 0 ? vec3(1.0, 0.7, 0.35) : vec3(0.55, 0.85, 1.0);
            col = max(col, vec4(tone * a * lit, a * lit));
        }
    }

    // The aim pill, bottom centre.
    vec2 pc = vec2(res.x * 0.5, res.y - 40.0);
    float d = box(p, pc, vec2(uGap.y * 0.5, 18.0), 18.0);
    float edge = 1.0 - smoothstep(0.0, 1.2, abs(d) - 0.6);
    float inside = 1.0 - smoothstep(-0.5, 0.5, d);
    vec3 tint = mix(vec3(0.7), uAim.rgb, step(0.01, uAim.a));
    float a = edge * (0.35 + 0.55 * uAim.a) + inside * (0.10 + 0.18 * uAim.a);
    col = max(col, vec4(tint * a, a));

    fragColor = TDOutputSwizzle(col);
}
