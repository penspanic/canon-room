// The lines' light (see strand.vert), drawn additively.
//   going  pale: mostly white with a little of the note's colour, bright beads, a soft rim
//   back   the mirror's colour, solid: a bright core and edge
// A reflection (uMirrorP.w = 1) is kept only where it is seen through its mirror's panel, and is
// a little dimmer and cooler, like light in glass.
uniform vec4 uCam;       // xyz = camera position, w = seconds
uniform vec4 uMirrorP;   // xyz = mirror centre, w = 1 for a reflection
uniform vec4 uMirrorN;   // xyz = normal
uniform vec4 uMirrorU;   // xyz = the panel's up, w = half height
uniform vec4 uMirrorR;   // xyz = the panel's right, w = half width

in Vertex {
    vec3 worldPos;
    vec3 worldNorm;
    vec4 color;
    vec4 shape;
} iVert;

layout(location = 0) out vec4 oFragColor[TD_NUM_COLOR_BUFFERS];

void main()
{
    TDCheckDiscard();
    float a = iVert.color.a;
    if (a < 0.01)
        discard;
    float dim = 1.0;
    if (uMirrorP.w > 0.5) {
        // Seen through the panel? Follow the ray from the camera to this point to the mirror's plane.
        vec3 N = normalize(uMirrorN.xyz);
        vec3 d = iVert.worldPos - uCam.xyz;
        float den = dot(d, N);
        if (abs(den) < 1e-5) discard;
        float tt = dot(uMirrorP.xyz - uCam.xyz, N) / den;
        if (tt <= 0.0 || tt >= 1.0) discard;            // the reflection lies behind the glass
        vec3 q = uCam.xyz + d * tt - uMirrorP.xyz;
        float x = abs(dot(q, uMirrorR.xyz)) - uMirrorR.w;
        float y = abs(dot(q, uMirrorU.xyz)) - uMirrorU.w;
        if (x > 0.0 || y > 0.0) discard;
        dim = 0.55 * smoothstep(0.0, 0.12, -max(x, y));  // fade in at the frame
    }
    vec3 n = normalize(iVert.worldNorm);
    vec3 v = normalize(uCam.xyz - iVert.worldPos);
    float facing = abs(dot(n, v));
    float rim = pow(1.0 - facing, 2.2);
    float core = pow(facing, 1.6);
    int form = int(iVert.shape.x + 0.5);
    vec3 col = iVert.color.rgb;
    vec3 c;
    if (form == 0) {
        vec3 pale = mix(vec3(0.9, 0.93, 1.0), col, 0.3);
        float bead = smoothstep(0.55, 1.0, iVert.shape.w);
        c = pale * (0.05 + 0.18 * core + 0.75 * rim) + pale * bead * 0.6;
    } else {
        c = col * (0.35 + 0.45 * core + 1.5 * rim);
    }
    c *= 1.0 + 1.6 * iVert.shape.z;
    if (uMirrorP.w > 0.5)
        c = mix(c, c * vec3(0.8, 0.9, 1.1), 0.5);
    c *= dim;
    oFragColor[0] = TDOutputSwizzle(vec4(c * a, a));
    for (int i = 1; i < TD_NUM_COLOR_BUFFERS; i++)
        oFragColor[i] = vec4(0.0);
}
