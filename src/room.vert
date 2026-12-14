// Vertex shader for the floor (src/floor.frag). With uMirrorP.w = 1 it draws the floor's
// reflection in one mirror: every point is reflected in the mirror's plane; srcPos keeps where the
// point really is, so the floor's pattern stays put.
uniform vec4 uMirrorP;   // xyz = a point on the mirror, w = 1 to draw the reflection
uniform vec4 uMirrorN;   // xyz = the mirror's normal

out Vertex {
    vec3 worldPos;
    vec3 worldNorm;
    vec3 srcPos;
} oVert;

void main()
{
    vec4 worldPos = TDDeform(P);
    oVert.srcPos = worldPos.xyz;
    vec3 n = normalize(TDDeformNorm(N));
    if (uMirrorP.w > 0.5) {
        vec3 M = normalize(uMirrorN.xyz);
        worldPos.xyz -= 2.0 * dot(worldPos.xyz - uMirrorP.xyz, M) * M;
        n -= 2.0 * dot(n, M) * M;
    }
    gl_Position = TDWorldToProj(worldPos);
    oVert.worldPos = worldPos.xyz;
    oVert.worldNorm = n;
}
