// The player mask, step 2 of 2. src/cutout_mask.frag marks each camera pixel as player or room;
// shadows on the screen and camera noise leave scattered specks near the threshold. The mask
// arrives blurred (Blur TOP), so each pixel holds the share of player around it: solid parts of
// the body stay near 1, loose specks fall well under a half and disappear.
//
// input 0 = camera, input 1 = blurred mask (r)
// Output is premultiplied: rgb = camera * alpha, a = alpha.
out vec4 fragColor;

void main()
{
    vec2 uv = vUV.st;
    vec3 c = texture(sTD2DInputs[0], uv).rgb;
    float m = texture(sTD2DInputs[1], uv).r;
    float a = smoothstep(0.45, 0.65, m);
    fragColor = TDOutputSwizzle(vec4(c * a, a));
}
