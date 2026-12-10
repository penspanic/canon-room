// Vertex shader for the room (shell surface, shell lines, floor). See src/room.frag.
out Vertex {
    vec3 worldPos;
    vec3 worldNorm;
} oVert;

void main()
{
    vec4 worldPos = TDDeform(P);
    gl_Position = TDWorldToProj(worldPos);
    oVert.worldPos = worldPos.xyz;
    oVert.worldNorm = normalize(TDDeformNorm(N));
}
