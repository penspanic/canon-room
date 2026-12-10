// The lines of light (GLSL MAT /project1/room/strand_mat): one phrase = one line, drawn as a tube
// around the points src/echo.py gives (src/engine.py writes them, a CHOP to TOP makes them the
// texture sStrand: STRAND points across, ROWS rows per line). The tube mesh is a grid whose u runs
// along the line and v around it; each instance is one line.
//
// Rows per line: 0-2 position, 3 radius, 4-7 colour and alpha, 8 form, 9 morph, 10 flare, 11 seed.
//   form 0  as played: a living line, breathing and rippling
//   form 1  back from Fold: pinched into pleats and swaying side to side, like a folded sheet
//   form 2  back from Mirror: pressed flat into a ribbon with a bright edge (see strand.frag)
//   form 3  back from Rise: flames licking up from it
// morph = how far the line has taken its form (0..1), flare = the moment it is heard.
uniform sampler2D sStrand;
uniform vec4 uInfo;      // x = points along a line, y = rows per line, z = seconds

out Vertex {
    vec3 worldPos;
    vec3 worldNorm;
    vec4 color;
    vec4 shape;          // form, morph, flare, up (how much the surface faces up)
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
    // Alive: it breathes, and ripples move along it.
    float wob = TDSimplexNoise(vec4(s * 7.0 + seed * 13.0, ca, sa, t * 0.7));
    r *= 1.0 + 0.13 * wob + 0.06 * sin(t * 2.4 + seed * 6.2832 - s * 9.0);
    vec3 extra = vec3(0.0);
    if (form == 1) {
        float pleat = sin(s * float(K) * 0.45 + t * 2.0);
        r *= mix(1.0, 0.4 + 0.8 * abs(pleat), morph);
        c += side * morph * 0.09 * pleat;
    } else if (form == 2) {
        sa *= mix(1.0, 0.2, morph);
        ca *= mix(1.0, 1.6, morph);
    } else if (form == 3) {
        vec3 dir = ca * side + sa * up;
        float upness = max(dir.y, 0.0);
        float flick = 0.65 + 0.35 * sin(t * 11.0 + s * 47.0 + seed * 20.0);
        extra = vec3(0.0, morph * upness * upness * r * 2.2 * flick, 0.0);
        r *= 1.0 - 0.3 * morph * (1.0 - upness);
    }
    r *= 1.0 + 0.45 * flare;
    vec3 n = normalize(ca * side + sa * up);
    vec3 p = c + (ca * side + sa * up) * r + extra;

    vec4 worldPos = TDDeform(vec4(p, 1.0));
    gl_Position = TDWorldToProj(worldPos);
    oVert.worldPos = worldPos.xyz;
    oVert.worldNorm = n;
    oVert.color = vec4(fetch(4, j), fetch(5, j), fetch(6, j), fetch(7, j) * step(0.0005, r));
    oVert.shape = vec4(float(form), morph, flare, max(n.y, 0.0));
}
