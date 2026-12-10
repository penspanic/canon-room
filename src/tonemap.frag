// Tone map for /project1/room/tone: the render is in float, so bright hits keep their colour
// instead of clipping to white. uExposure.x scales the light before the curve. A faint pool of
// light behind the room keeps the dark reading as space rather than an empty screen.
uniform vec4 uExposure;
out vec4 fragColor;

void main()
{
    vec4 c = texture(sTD2DInputs[0], vUV.st);
    vec2 q = (vUV.st - vec2(0.5, 0.58)) * vec2(16.0 / 9.0, 1.0);
    c.rgb += vec3(0.020, 0.022, 0.038) * exp(-dot(q, q) * 2.5);
    // Curve on the brightest channel only, so saturated colours stay saturated.
    float peak = max(max(c.r, c.g), max(c.b, 1e-5));
    vec3 m = c.rgb * ((1.0 - exp(-peak * uExposure.x)) / peak);
    fragColor = TDOutputSwizzle(vec4(m, 1.0));
}
