// The room is lit only by the sound: the notes and the places they hit are lights.
// Used by the GLSL MATs shell_surface_mat, shell_lines_mat and floor_mat.
//
// Each side of the shell carries its own pattern, drawn on the surface, so the three sides read
// as different things even in the dark:
//   left   Fold    ridge lines along every fold of the pleated wall
//   right  Mirror  concentric rings around the dish's axis, with a slow sheen
//   front  Rise    spiral lines that wind up into the horn's throat
// The plain grid (shell_lines_mat) fades out inside the three sides and stays between them.
//
// uLightPos[i]  xyz = a light (a group of notes, or a wall just hit), w = strength
// uLightCol[i]  rgb = its colour, a = seconds since that wall was hit (a ring spreads from the
//               hit); -1 for other lights
// uAim          x, y, z = how much the instrument points left / right / front (0..1)
// uLook         x = base brightness, y = 1 for lines (0 for surfaces), z = alpha, w = light reach
// uCam          xyz = camera position (farther parts of the room are dimmer), w = seconds
// uBeat         beats mode, the wall counting the phrase going to it: x = wall (0 left, 1 right,
//               2 front, -1 none), y = beats since the phrase's first note, z = the beat it comes
//               back on if the player stops, w = alpha. Each wall counts in its own shape:
//                 Fold    a front of light crosses the pleats toward the back
//                 Mirror  a ring closes in from the rim to the dish's centre
//                 Rise    a band climbs the horn to its throat
//               A line marks every beat; the last one, where the phrase comes back, is brightest.
uniform vec4 uLightPos[16];
uniform vec4 uLightCol[16];
uniform vec4 uAim;
uniform vec4 uLook;
uniform vec4 uCam;
uniform vec4 uBeat;
uniform vec4 uTempo;     // the running beat: x = 0..1 through the beat, y = 1 on the bar's first, z = on

in Vertex {
    vec3 worldPos;
    vec3 worldNorm;
} iVert;

layout(location = 0) out vec4 oFragColor[TD_NUM_COLOR_BUFFERS];

// Same as src/shell.py: CENTRE, PLEAT_DEG, and direction(*ZONE_DIR[zone]) for each side.
const vec3 CENTRE = vec3(0.0, 1.3, -0.6);
const float PLEAT_DEG = 11.0;
const vec3 LEFT_DIR = vec3(-0.9306, 0.1392, -0.3387);
const vec3 RIGHT_DIR = vec3(0.9306, 0.1392, -0.3387);
const vec3 FRONT_DIR = vec3(0.0, 0.6428, -0.7660);
const vec3 LEFT_TINT = vec3(1.0, 0.62, 0.3);
const vec3 RIGHT_TINT = vec3(0.35, 0.9, 1.0);
const vec3 FRONT_TINT = vec3(0.8, 0.6, 1.0);

float zoneWeight(vec3 d, vec3 z, float widthDeg) {
    float a = degrees(acos(clamp(dot(d, z), -1.0, 1.0)));
    return exp(-pow(a / widthDeg, 2.0));
}

// A thin anti-aliased line wherever x crosses a whole number.
float lineAt(float x, float width) {
    float d = abs(fract(x + 0.5) - 0.5);
    float w = min(max(fwidth(x), 1e-4) * width, 0.12);   // seen edge-on a fold would be all line
    return 1.0 - smoothstep(0.0, w, d);
}

void main()
{
    TDCheckDiscard();
    vec3 p = iVert.worldPos;
    vec3 n = normalize(iVert.worldNorm);
    vec3 d = normalize(p - CENTRE);
    float wl = zoneWeight(d, LEFT_DIR, 36.0);
    float wr = zoneWeight(d, RIGHT_DIR, 36.0);
    float wf = zoneWeight(d, FRONT_DIR, 40.0);
    float wsum = max(wl + wr + wf, 1e-3);
    vec3 tint = (LEFT_TINT * wl + RIGHT_TINT * wr + FRONT_TINT * wf) / wsum;
    float zone = max(max(wl, wr), wf);
    float aim = wl * uAim.x + wr * uAim.y + wf * uAim.z;
    bool lines = uLook.y > 0.5;

    float far = length(p - uCam.xyz);
    float depth = 0.45 + 0.75 * exp(-max(far - 4.0, 0.0) * 0.15);

    // The notes light what is near them; a wall just hit sends a ring across itself.
    vec3 lit = vec3(0.0);
    for (int i = 0; i < 16; i++) {
        float s = uLightPos[i].w;
        if (s <= 0.0) continue;
        vec3 L = uLightPos[i].xyz - p;
        float dist = length(L);
        float fall = s / (1.0 + dist * dist / (uLook.w * uLook.w));
        float facing = lines ? 1.0 : 0.35 + 0.65 * abs(dot(n, L / max(dist, 1e-4)));
        lit += uLightCol[i].rgb * fall * facing;
        float age = uLightCol[i].a;
        if (age >= 0.0) {
            float radius = 0.2 + age * 4.0;
            float band = exp(-pow((dist - radius) / 0.3, 2.0)) * exp(-age * 2.0);
            lit += uLightCol[i].rgb * band * 1.6;
        }
    }

    // The whole room pulses on the running beat, more on the bar's first beat.
    float tick = uTempo.z * exp(-uTempo.x * 7.0) * (uTempo.y > 0.5 ? 1.5 : 0.7);

    vec3 c;
    if (lines) {
        // The plain grid: faint structure between the sides, giving way to each side's pattern.
        vec3 base = mix(vec3(0.55, 0.58, 0.7), tint, 0.4 + 0.6 * zone) * uLook.x * (1.0 + 1.2 * aim) * (1.0 + 1.2 * tick);
        c = (base * depth + lit) * (1.0 - 0.85 * zone);
    } else {
        float az = degrees(atan(d.x, -d.z));
        float el = degrees(asin(clamp(d.y, -1.0, 1.0)));
        // Fold: a ridge line on every fold, plus a fainter one in each valley.
        float fold = lineAt(az / PLEAT_DEG, 1.4) + 0.45 * lineAt(az / PLEAT_DEG + 0.5, 1.0);
        // Mirror: rings around the dish's axis, and a sheen that sweeps across them.
        float ang = degrees(acos(clamp(dot(d, RIGHT_DIR), -1.0, 1.0)));
        float rings = lineAt(ang / 4.0, 1.3) * (0.7 + 0.6 * smoothstep(0.85, 1.0, sin(ang * 0.12 - uCam.w * 0.8)));
        // Rise: spiral lines winding up into the throat.
        float spiral = lineAt(az / 15.0 + el / 9.0, 1.3) + 0.5 * lineAt(az / 15.0 - el / 9.0, 1.0);
        float pattern = wl * fold + wr * rings + wf * spiral;

        // The beat count on the wall the phrase is going to.
        vec3 clock = vec3(0.0);
        if (uBeat.x > -0.5 && uBeat.w > 0.0) {
            int zi = int(uBeat.x + 0.5);
            float w = zi == 0 ? wl : (zi == 1 ? wr : wf);
            vec3 ztint = zi == 0 ? LEFT_TINT : (zi == 1 ? RIGHT_TINT : FRONT_TINT);
            float sc = zi == 0 ? (-40.0 - az) / 60.0 : (zi == 1 ? 1.0 - ang / 36.0 : (el - 20.0) / 60.0);
            float target = max(uBeat.z, 1.0);
            float prog = clamp(uBeat.y / target, 0.0, 1.0);
            float inside = step(0.0, sc) * step(sc, 1.0) * smoothstep(0.12, 0.45, w);
            float frac = fract(uBeat.y);
            float pulse = exp(-frac * 5.0);
            float ticks = lineAt(sc * target, 1.6) * step(0.5 / target, sc);
            float passed = step(sc, prog + 0.5 / (target * 8.0));
            float last = lineAt(sc * target, 2.6) * step(1.0 - 0.5 / target, sc);
            float justNow = lineAt(sc * target, 2.2) * step(abs(sc * target - floor(uBeat.y)), 0.5) * pulse;
            float head = exp(-pow((sc - prog) * target / 0.12, 2.0)) * (0.7 + 0.8 * pulse);
            float fill = passed * 0.35 * exp(-max(prog - sc, 0.0) * target * 1.2);   // a trail behind the front, about a beat long
            float glow = head * 2.0 + fill;
            if (zi == 0) glow *= 0.12 + 1.3 * fold;    // on the folds the light runs along the ridges
            clock = ztint * inside * uBeat.w * (ticks * (0.5 + 0.8 * passed) + last * 2.2 + justNow * 2.0 + glow);
        }
        float glow = 0.55 * (1.0 + 1.4 * aim) * (1.0 + 0.9 * tick);
        c = tint * pattern * glow * depth            // the pattern, always faintly there
          + pattern * lit * 2.2                      // and strongly lit by the sound
          + lit * 0.18                               // the surface itself catches a little light
          + tint * uLook.x * depth
          + clock;
    }
    vec4 color = vec4(c, uLook.z);
    TDAlphaTest(color.a);
    oFragColor[0] = TDOutputSwizzle(color);
    for (int i = 1; i < TD_NUM_COLOR_BUFFERS; i++)
        oFragColor[i] = vec4(0.0);
}
