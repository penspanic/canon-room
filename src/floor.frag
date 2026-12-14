// The floor counts the beat, so the player can keep counting with the click off.
// Used by the GLSL MAT floor_mat (vertex shader src/room.vert). The floor lies at y = 0.
//
// Four pads in a row across the floor are the four beats of the bar, read left to right; the
// player stands in the wider gap between the second and the third.
// The pad of the beat now flashes and fades through the beat; the first beat of the bar is warm
// and brighter, the others cool. Pads already played in this bar stay faintly lit, and the next
// pad's outline brightens as its beat comes near. On every beat a ring also runs out across the
// whole floor from the player's feet, stronger on the first beat.
//
// With uMirrorP.w = 1 this is the floor seen in one mirror (src/room.vert reflects it): kept only
// where it is seen through the panel, and dimmer.
//
// uLook         x = base brightness, z = alpha, w = light reach
// uCam          xyz = camera position, w = seconds
// uTempo        x = 0..1 through the beat, y = 1 on the bar's first beat, z = on, w = beat in bar (0..3)
// uLightPos[i]  xyz = a light from the sound, w = strength;  uLightCol[i] rgb = its colour
uniform vec4 uLightPos[16];
uniform vec4 uLightCol[16];
uniform vec4 uLook;
uniform vec4 uCam;
uniform vec4 uTempo;
uniform vec4 uMirrorP;   // xyz = mirror centre, w = 1 for a reflection
uniform vec4 uMirrorN;
uniform vec4 uMirrorU;   // xyz = up, w = half height
uniform vec4 uMirrorR;   // xyz = right, w = half width

in Vertex {
    vec3 worldPos;
    vec3 worldNorm;
    vec3 srcPos;
} iVert;

layout(location = 0) out vec4 oFragColor[TD_NUM_COLOR_BUFFERS];

const vec3 GRID = vec3(0.45, 0.5, 0.62);
const vec3 FIRST = vec3(1.0, 0.62, 0.25);     // the bar's first beat
const vec3 OTHER = vec3(0.35, 0.75, 1.0);     // beats 2, 3, 4
const float PAD_W = 1.9;                      // pad width (x), metres
const float PAD_GAP = 0.3;
const float MID_GAP = 1.0;                    // the player's place, between beats 2 and 3
const float PAD_Z0 = -5.0;                    // pads run from well behind the player to just in front
const float PAD_Z1 = 0.9;

float lineAt(float x, float width) {
    float d = abs(fract(x + 0.5) - 0.5);
    float w = min(max(fwidth(x), 1e-4) * width, 0.25);
    return 1.0 - smoothstep(0.0, w, d);
}

// 1 inside the rectangle lo..hi (xz), softened by about a pixel.
float box(vec2 p, vec2 lo, vec2 hi) {
    vec2 aa = max(fwidth(p), vec2(1e-4)) * 1.5;
    vec2 a = smoothstep(lo - aa, lo + aa, p) * (1.0 - smoothstep(hi - aa, hi + aa, p));
    return a.x * a.y;
}

void main()
{
    TDCheckDiscard();
    float dim = 1.0;
    if (uMirrorP.w > 0.5) {
        vec3 N = normalize(uMirrorN.xyz);
        vec3 d = iVert.worldPos - uCam.xyz;
        float den = dot(d, N);
        if (abs(den) < 1e-5) discard;
        float tt = dot(uMirrorP.xyz - uCam.xyz, N) / den;
        if (tt <= 0.0 || tt >= 1.0) discard;
        vec3 h = uCam.xyz + d * tt - uMirrorP.xyz;
        float x = abs(dot(h, uMirrorR.xyz)) - uMirrorR.w;
        float y = abs(dot(h, uMirrorU.xyz)) - uMirrorU.w;
        if (x > 0.0 || y > 0.0) discard;
        dim = 0.45 * smoothstep(0.0, 0.12, -max(x, y));
    }
    vec3 p = iVert.srcPos;
    vec2 q = p.xz;
    float on = uTempo.z;
    float phase = uTempo.x;
    int now = int(uTempo.w + 0.5);

    float far = length(p - uCam.xyz);
    float depth = 0.45 + 0.75 * exp(-max(far - 4.0, 0.0) * 0.15);

    // The grid, as before, and the light the sound throws on it.
    float grid = max(lineAt(q.x / 0.5, 1.2), lineAt(q.y / 0.5, 1.2));
    vec3 lit = vec3(0.0);
    for (int i = 0; i < 16; i++) {
        float s = uLightPos[i].w;
        if (s <= 0.0) continue;
        float dist = length(uLightPos[i].xyz - p);
        lit += uLightCol[i].rgb * s / (1.0 + dist * dist / (uLook.w * uLook.w));
    }
    vec3 c = (GRID * uLook.x * depth + lit) * grid;

    // A ring from the player's feet on every beat.
    float r = length(q);
    float strong = uTempo.y > 0.5 ? 1.0 : 0.55;
    float radius = phase * 7.0;
    float ring = exp(-pow((r - radius) / 0.18, 2.0)) * exp(-phase * 2.5) * strong * on;
    c += (now == 0 ? FIRST : OTHER) * ring * (0.35 + 0.65 * grid) * 1.4;

    // The four pads.
    for (int k = 0; k < 4; k++) {
        float side = k < 2 ? -1.0 : 1.0;
        float j = k < 2 ? float(1 - k) : float(k - 2);           // 0 = next to the player
        float inner = 0.5 * MID_GAP + j * (PAD_W + PAD_GAP);
        float lo = side < 0.0 ? -inner - PAD_W : inner;
        vec2 a = vec2(lo, PAD_Z0), b = vec2(lo + PAD_W, PAD_Z1);
        float inside = box(q, a, b);
        if (inside <= 0.0) continue;
        float edge = inside - box(q, a + 0.06, b - 0.06);
        vec3 col = k == 0 ? FIRST : OTHER;
        float level = 0.06;                                    // an unplayed pad: outline only
        float fill = 0.0;
        if (on > 0.5) {
            if (k == now) {
                fill = 0.25 + 1.6 * exp(-phase * 3.0) * (k == 0 ? 1.4 : 1.0);
                level = 1.0;
            } else if (k < now) {
                fill = 0.12;                                   // already played in this bar
                level = 0.5;
            } else if (k == (now + 1) % 4 || (now == 3 && k == 0)) {
                level = 0.1 + 0.9 * smoothstep(0.5, 1.0, phase);   // coming next
            }
        }
        c += col * (edge * (0.35 + 1.2 * level) + (inside - edge) * fill) * depth;
    }

    if (uMirrorP.w > 0.5)
        c *= vec3(0.85, 0.92, 1.05);
    vec4 color = vec4(c * dim, uLook.z);
    TDAlphaTest(color.a);
    oFragColor[0] = TDOutputSwizzle(color);
    for (int i = 1; i < TD_NUM_COLOR_BUFFERS; i++)
        oFragColor[i] = vec4(0.0);
}
