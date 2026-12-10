// The lines' light (see strand.vert): a soft core and a brighter edge, so each line reads as
// light, not a solid tube. Drawn additively.
uniform vec4 uCam;    // xyz = camera position, w = seconds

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
    vec3 n = normalize(iVert.worldNorm);
    vec3 v = normalize(uCam.xyz - iVert.worldPos);
    float facing = abs(dot(n, v));
    float rim = pow(1.0 - facing, 2.2);
    float core = pow(facing, 1.6);
    int form = int(iVert.shape.x + 0.5);
    float m = iVert.shape.y;
    vec3 col = iVert.color.rgb;
    vec3 c = col * (0.18 + 0.5 * core + 1.7 * rim) + col * pow(core, 10.0) * 0.5;
    if (form == 2) {
        // Mirror: clear in the middle, a bright edge, and a glint sliding along it.
        float glint = smoothstep(0.93, 1.0, sin(dot(iVert.worldPos, vec3(2.0, 1.0, 1.5)) * 3.0 - uCam.w * 3.0));
        c = mix(c, col * (0.15 * core + 2.6 * rim) + vec3(0.9) * glint * rim, m);
    } else if (form == 3) {
        // Rise: hotter where the flames lick up.
        c *= 1.0 + 1.4 * m * iVert.shape.w;
        c += vec3(0.2) * m * iVert.shape.w * iVert.shape.w;
    }
    c *= 1.0 + 1.6 * iVert.shape.z;
    oFragColor[0] = TDOutputSwizzle(vec4(c * a, a));
    for (int i = 1; i < TD_NUM_COLOR_BUFFERS; i++)
        oFragColor[i] = vec4(0.0);
}
