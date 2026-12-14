// A mirror panel (GLSL MATs /project1/room/mirror_<zone>_mat). Drawn additively over the dark room;
// what the mirror reflects is drawn by the lines' own reflections (src/strand.vert), so the glass
// here is only the light on it:
//   glass    a faint tint, a sheen that slides slowly across, brighter at a grazing look
//   frame    a thin bright edge in the mirror's colour, brighter while the instrument aims here
//   ladder   a rung for every note of the key, at the height the note sounds (src/mirrors.py);
//            the key's tonic rungs reach across the whole glass
//   stairs   the steps a note takes here: from the rung it arrives on, one step per scale degree,
//            to the rung the room sings it back on. A light keeps climbing them while it sounds.
//   flash    when the room's copy is heard, the glass lights up and a ring runs out from the rung.
uniform vec4 uSize;      // x = half width, y = half height, z = seconds, w = key (0..11)
uniform vec4 uState;     // x = aim (0..1), y = flash (0..1), z = 0 major / 1 minor, w = steps (signed)
uniform vec4 uRung;      // x = from note, y = to note, z = strength (0..1), w = chord now (bit k = pitch class k)
uniform vec4 uTint;      // rgb = the mirror's colour
uniform vec4 uCam;       // xyz = camera position

in Vertex {
    vec3 worldPos;
    vec3 worldNorm;
    vec2 uv;
} iVert;

layout(location = 0) out vec4 oFragColor[TD_NUM_COLOR_BUFFERS];

const float CENTRE_PITCH = 69.0;   // as src/mirrors.py
const float RUNG = 0.085;

int scaleAt(int k, bool minor)
{
    // k = 0..7 (7 = the octave)
    int major[8] = int[8](0, 2, 4, 5, 7, 9, 11, 12);
    int minr[8] = int[8](0, 2, 3, 5, 7, 8, 10, 12);
    return minor ? minr[k] : major[k];
}

// The scale degree a whole note sits on (or just below), counted from C4's octave, and its
// chromatic offset from that degree.
ivec2 degreeOf(float note, int key, bool minor)
{
    int rel = int(round(note)) - 60 - key;
    int oct = int(floor(float(rel) / 12.0));
    int pc = rel - 12 * oct;
    int below = 0;
    for (int k = 0; k < 7; k++)
        if (scaleAt(k, minor) <= pc) below = k;
    return ivec2(oct * 7 + below, pc - scaleAt(below, minor));
}

float pitchOf(int degree, int key, bool minor)
{
    int oct = int(floor(float(degree) / 7.0));
    int k = degree - oct * 7;
    return float(60 + key + 12 * oct + scaleAt(k, minor));
}

float yOf(float pitch) { return (pitch - CENTRE_PITCH) * RUNG; }

// 1 on a horizontal band of half thickness w around y0 between x0 and x1, soft by a pixel.
float bar(vec2 p, float y0, float w, float x0, float x1)
{
    vec2 aa = max(fwidth(p), vec2(1e-4)) * 1.2;
    float inY = 1.0 - smoothstep(w, w + aa.y, abs(p.y - y0));
    float inX = smoothstep(x0 - aa.x, x0 + aa.x, p.x) * (1.0 - smoothstep(x1 - aa.x, x1 + aa.x, p.x));
    return inY * inX;
}

float vbar(vec2 p, float x0, float w, float y0, float y1)
{
    return bar(vec2(p.y, p.x), x0, w, min(y0, y1), max(y0, y1));
}

void main()
{
    TDCheckDiscard();
    vec2 hs = uSize.xy;
    vec2 p = (iVert.uv - 0.5) * 2.0 * hs;        // metres from the panel's centre
    float t = uSize.z;
    int key = int(uSize.w + 0.5);
    bool minor = uState.z > 0.5;
    float aim = uState.x;
    float flash = uState.y;
    vec3 tint = uTint.rgb;

    vec3 n = normalize(iVert.worldNorm);
    vec3 v = normalize(uCam.xyz - iVert.worldPos);
    float graze = pow(1.0 - abs(dot(n, v)), 3.0);

    // Glass.
    float sheen = exp(-pow(fract((p.x * 0.6 + p.y * 0.35) * 0.25 - t * 0.04) - 0.5, 2.0) / 0.004);
    vec3 c = tint * (0.02 + 0.05 * aim) + vec3(0.7, 0.8, 1.0) * (0.035 * sheen + 0.12 * graze) * (0.6 + 0.8 * aim);
    c += tint * flash * 0.06;

    // Frame.
    vec2 edge = hs - abs(p);
    float e = min(edge.x, edge.y);
    float aaE = max(fwidth(e), 1e-4);
    float frame = 1.0 - smoothstep(0.025, 0.025 + aaE * 1.5, e);
    float corner = step(edge.x, 0.25) * step(edge.y, 0.25) * (1.0 - smoothstep(0.05, 0.05 + aaE * 1.5, e));
    c += tint * (frame * (0.45 + 1.4 * aim + 1.5 * flash) + corner * (0.6 + aim));

    // Ladder: a rung for every note of the key within the glass.
    float margin = 0.18;
    float pitchHere = CENTRE_PITCH + p.y / RUNG;
    ivec2 dg = degreeOf(pitchHere, key, minor);
    float rungs = 0.0, chordRungs = 0.0;
    int chordMask = int(uRung.w + 0.5);
    for (int k = -1; k <= 1; k++) {
        int d = dg.x + k;
        float y0 = yOf(pitchOf(d, key, minor));
        bool tonic = (d - int(floor(float(d) / 7.0)) * 7) == 0;
        // Ticks in from both edges, like the rungs of a ladder seen between its rails; the
        // tonic's rung runs across, faintly, so the octaves read.
        // The chord sounding now: its notes' rungs are longer, thicker and in the mirror's colour.
        int pc = int(mod(pitchOf(d, key, minor), 12.0) + 0.5) % 12;
        bool inChord = ((chordMask >> pc) & 1) == 1;
        float tick = inChord ? 0.6 : (tonic ? 0.42 : 0.26);
        float th = inChord ? 0.011 : 0.006;
        float r1 = bar(p, y0, th, -hs.x + 0.05, -hs.x + 0.05 + tick) + bar(p, y0, th, hs.x - 0.05 - tick, hs.x - 0.05);
        float across = tonic ? 0.35 * bar(p, y0, 0.004, -hs.x + 0.05, hs.x - 0.05) : 0.0;
        rungs = max(rungs, max(r1, across) * (tonic ? 1.0 : 0.7));
        chordRungs = max(chordRungs, inChord ? r1 : 0.0);
    }
    rungs *= step(abs(p.y), hs.y - 0.08);
    chordRungs *= step(abs(p.y), hs.y - 0.08);
    c += mix(vec3(0.75, 0.8, 0.9), tint, 0.5) * rungs * (0.3 + 0.6 * aim);
    c += tint * chordRungs * (0.35 + 0.5 * aim);

    // Stairs: the steps a note takes here.
    float strength = uRung.z;
    if (strength > 0.01) {
        ivec2 from = degreeOf(uRung.x, key, minor);
        ivec2 to = degreeOf(uRung.y, key, minor);
        int steps = to.x - from.x;
        int count = abs(steps);
        int sgn = steps >= 0 ? 1 : -1;
        float width = 2.0 * (hs.x - margin);
        float seg = width / float(count + 1);
        float x0 = -hs.x + margin;
        // A light climbs the steps over and over while it sounds.
        float climb = fract(t * 0.8) * float(count + 1);
        float stairs = 0.0, fill = 0.0, glow = 0.0;
        for (int i = 0; i <= count && i < 8; i++) {
            float y = yOf(pitchOf(from.x + sgn * i, key, minor) + float(from.y));
            float xa = x0 + seg * float(i), xb = xa + seg;
            float lit = 0.55 + 0.45 * smoothstep(1.0, 0.0, abs(climb - (float(i) + 0.5)));
            stairs = max(stairs, bar(p, y, 0.03, xa, xb) * lit);
            if (i < count) {
                float yn = yOf(pitchOf(from.x + sgn * (i + 1), key, minor) + float(from.y));
                stairs = max(stairs, vbar(p, xb, 0.022, y, yn) * lit);
            }
            // The stair's body: a faint fill under each tread.
            float lowY = yOf(min(uRung.x, uRung.y)) - 0.25;
            fill = max(fill, step(xa, p.x) * step(p.x, xb) * step(lowY, p.y) * step(p.y, y) * 0.07 * (1.0 - smoothstep(lowY, y, p.y) * 0.0));
            // The end rungs: where it arrives, and where it leaves.
            if (i == 0 || i == count)
                glow = max(glow, bar(p, y, 0.03, -hs.x + 0.06, hs.x - 0.06) * (i == count ? 1.0 : 0.6));
        }
        c += tint * strength * (stairs * 2.2 + fill + glow * 0.8) + vec3(1.0) * strength * stairs * 0.35;
        // A ring from where the note touches the glass.
        float r = length(p - vec2(0.0, yOf(uRung.x)));
        float ring = exp(-pow((r - (1.0 - flash) * 1.4) / 0.06, 2.0)) * flash;
        c += tint * ring * 1.2;
    }

    vec4 color = vec4(c, 1.0);
    TDAlphaTest(color.a);
    oFragColor[0] = TDOutputSwizzle(color);
    for (int i = 1; i < TD_NUM_COLOR_BUFFERS; i++)
        oFragColor[i] = vec4(0.0);
}
