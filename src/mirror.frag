// A mirror panel (GLSL MATs /project1/room/mirror_<zone>_mat). Drawn additively over the dark room;
// what the mirror reflects is drawn by the lines' own reflections (src/strand.vert), so the glass
// here is only the light on it:
//   glass    a faint tint, a sheen that slides slowly across, brighter at a grazing look
//   frame    a thin bright edge in the mirror's colour, brighter while the instrument aims here
//   staff    a line across the glass for every note of the key, at the height the note sounds
//            (src/mirrors.py): hairlines, the tonic a little brighter, and the notes of the chord
//            sounding now bright, thicker and in the mirror's colour, so the chord reads as lines
//   marks    where a note lands (a small ring on its line) and the line the room sings it back on
//            (a bright dash), joined by a faint dotted path: the interval, as lines apart
//   flash    when the room's copy is heard, the glass lights up and a ring runs out from the mark.
uniform vec4 uSize;      // x = half width, y = half height, z = seconds, w = key (0..11)
uniform vec4 uState;     // x = aim (0..1), y = flash (0..1), z = 0 major / 1 minor, w = steps (signed)
uniform vec4 uRung;      // x = note landing, y = note sung back, z = strength (0..1), w = chord now (bit k = pitch class k)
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

    // Glass: dark, so what it reflects (the floor, the lines: drawn separately) carries it; a
    // slow sheen and a little light at a grazing look say it is glass.
    float sheen = exp(-pow(fract((p.x * 0.6 + p.y * 0.35) * 0.25 - t * 0.04) - 0.5, 2.0) / 0.004);
    vec3 c = tint * (0.012 + 0.03 * aim) + vec3(0.7, 0.8, 1.0) * (0.03 * sheen + 0.08 * graze) * (0.6 + 0.8 * aim);
    c += tint * flash * 0.05;

    // Frame: one thin edge.
    vec2 edge = hs - abs(p);
    float e = min(edge.x, edge.y);
    float aaE = max(fwidth(e), 1e-4);
    float frame = 1.0 - smoothstep(0.012, 0.012 + aaE * 1.5, e);
    c += tint * frame * (0.5 + 1.3 * aim + 1.5 * flash);

    // Staff: a line across for every note of the key.
    float inset = 0.1;
    float pitchHere = CENTRE_PITCH + p.y / RUNG;
    ivec2 dg = degreeOf(pitchHere, key, minor);
    int chordMask = int(uRung.w + 0.5);
    float hair = 0.0, chordLine = 0.0;
    for (int k = -1; k <= 1; k++) {
        int d = dg.x + k;
        float y0 = yOf(pitchOf(d, key, minor));
        bool tonic = (d - int(floor(float(d) / 7.0)) * 7) == 0;
        int pc = int(mod(pitchOf(d, key, minor), 12.0) + 0.5) % 12;
        bool inChord = ((chordMask >> pc) & 1) == 1;
        float across = bar(p, y0, inChord ? 0.0055 : 0.0028, -hs.x + inset, hs.x - inset);
        if (inChord)
            chordLine = max(chordLine, across);
        else
            hair = max(hair, across * (tonic ? 0.5 : 0.22));
    }
    // fading toward the top and bottom of the glass, so the lines read as a staff, not blinds
    float inside = step(abs(p.y), hs.y - 0.06) * (1.0 - 0.75 * smoothstep(0.35, 1.0, abs(p.y) / hs.y));
    c += vec3(0.75, 0.82, 0.95) * hair * inside * (0.3 + 0.3 * aim);
    c += tint * chordLine * inside * (0.32 + 0.4 * aim);

    // Marks: where the note lands and the line it is sung back on.
    float strength = uRung.z;
    if (strength > 0.01) {
        float yf = clamp(yOf(uRung.x), -hs.y + 0.12, hs.y - 0.12);
        float yt = clamp(yOf(uRung.y), -hs.y + 0.12, hs.y - 0.12);
        // the landing: a small ring on its line
        float rf = length(p - vec2(0.0, yf));
        float aa = max(fwidth(rf), 1e-4);
        float ring = 1.0 - smoothstep(0.012, 0.012 + aa * 1.5, abs(rf - 0.07));
        // the line it leaves on: a bright dash across the middle of the glass
        float dash = bar(p, yt, 0.022, -0.55, 0.55);
        // the way between: dots
        float lo = min(yf, yt), hi = max(yf, yt);
        float dots = 0.0;
        if (p.y > lo + 0.08 && p.y < hi - 0.03) {
            float cell = fract((p.y - t * 0.25) / 0.06) - 0.5;
            dots = (1.0 - smoothstep(0.009, 0.009 + aa * 1.5, length(vec2(p.x, cell * 0.06))));
        }
        c += vec3(1.0) * ring * strength * 0.9;
        c += (tint * 1.6 + 0.4) * dash * strength;
        c += tint * dots * strength * 0.8;
        // A ring from the mark when the room's copy is heard.
        float r = length(p - vec2(0.0, yt));
        c += tint * exp(-pow((r - (1.0 - flash) * 1.4) / 0.05, 2.0)) * flash * 1.1;
    }

    vec4 color = vec4(c, 1.0);
    TDAlphaTest(color.a);
    oFragColor[0] = TDOutputSwizzle(color);
    for (int i = 1; i < TD_NUM_COLOR_BUFFERS; i++)
        oFragColor[i] = vec4(0.0);
}
