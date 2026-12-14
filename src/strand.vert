// The lines of sound (GLSL MATs /project1/room/strand_mat and strand_mirror_<zone>): one stretch
// of playing = one line, drawn as a tube around the points src/canon.py Canon.strands gives
// (src/engine.py writes them, a CHOP to TOP makes them the texture sStrand: STRAND points across,
// ROWS rows per line). The tube mesh is a grid whose u runs along the line and v around it; each
// instance is one line.
//
// Rows per line: 0-2 position, 3 radius, 4-7 colour and alpha, 8 form, 9 morph, 10 flare, 11 seed.
//   form 0  going: one capsule per note in the note's colour, flying to its line on the mirror
//           and sliding along the glass to the line the room sings it on (src/canon.py)
//   form 1  back: the room's copy, capsules in the new notes' colour leaving that line
// morph = how far along its way it is (0..1), flare = the moment it is played or heard.
//
// uMirror (w = 1) draws the reflection in one mirror: every point is reflected in the mirror's
// plane (uMirrorP point, uMirrorN normal), and src/strand.frag keeps only what is seen through
// the panel.
uniform sampler2D sStrand;
uniform vec4 uInfo;      // x = points along a line, y = rows per line, z = seconds
uniform vec4 uMirrorP;   // xyz = a point on the mirror, w = 1 to draw the reflection
uniform vec4 uMirrorN;   // xyz = the mirror's normal

out Vertex {
    vec3 worldPos;
    vec3 worldNorm;
    vec4 color;
    vec4 shape;          // form, morph, flare, bead (0..1 along the beads)
} oVert;

int K;
int line;

float fetch(int row, int j)
{
    j = clamp(j, 0, K - 1);
    return texelFetch(sStrand, ivec2(j, line * int(uInfo.y) + row), 0).r;
}

vec3 at(int j)
{
    return vec3(fetch(0, j), fetch(1, j), fetch(2, j));
}

void main()
{
    K = int(uInfo.x);
    line = TDInstanceID();
    float fj = uv[0].x * float(K - 1);
    int j = int(floor(fj + 0.5));
    float ang = uv[0].y * 6.2831853;
    float t = uInfo.z;
    float s = fj / float(K);

    vec3 c = at(j);
    vec3 T = at(j + 1) - at(j - 1);
    T = length(T) < 1e-5 ? vec3(1.0, 0.0, 0.0) : normalize(T);
    vec3 ref = abs(T.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(1.0, 0.0, 0.0);
    vec3 side = normalize(cross(ref, T));
    vec3 up = cross(T, side);

    float r = fetch(3, j);
    int form = int(fetch(8, j) + 0.5);
    float morph = fetch(9, j);
    float flare = fetch(10, j);
    float seed = fetch(11, j);
    float ca = cos(ang), sa = sin(ang);

    float bead = 0.0;
    if (form == 0) {
        // Each note is already a capsule (src/canon.py pinches the line between notes); a faint
        // shimmer runs along it toward the front, so it reads as moving out.
        bead = 0.5 + 0.5 * sin(fj * 0.35 + t * 7.0 + seed * 6.2832);
        r *= 0.92 + 0.08 * bead;
    } else {
        // Solid, breathing a little.
        float wob = TDSimplexNoise(vec4(s * 5.0 + seed * 13.0, ca, sa, t * 0.6));
        r *= 1.0 + 0.08 * wob;
    }
    r *= 1.0 + 0.45 * flare;
    vec3 n = normalize(ca * side + sa * up);
    vec3 p = c + n * r;

    vec4 worldPos = TDDeform(vec4(p, 1.0));
    if (uMirrorP.w > 0.5) {
        vec3 N = normalize(uMirrorN.xyz);
        worldPos.xyz -= 2.0 * dot(worldPos.xyz - uMirrorP.xyz, N) * N;
        n -= 2.0 * dot(n, N) * N;
    }
    gl_Position = TDWorldToProj(worldPos);
    oVert.worldPos = worldPos.xyz;
    oVert.worldNorm = n;
    oVert.color = vec4(fetch(4, j), fetch(5, j), fetch(6, j), fetch(7, j) * step(0.0005, r));
    oVert.shape = vec4(float(form), morph, flare, bead);
}
