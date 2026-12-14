// Vertex shader for the mirror panels (src/mirror.frag): a rectangle with uv 0..1 across it.
out Vertex {
    vec3 worldPos;
    vec3 worldNorm;
    vec2 uv;
} oVert;

void main()
{
    vec4 worldPos = TDDeform(P);
    gl_Position = TDWorldToProj(worldPos);
    oVert.worldPos = worldPos.xyz;
    oVert.worldNorm = normalize(TDDeformNorm(N));
    oVert.uv = uv[0].st;
}
