# Draws the shell (src/shell.py) as geometry. Script SOPs /project1/room/shell_surface and
# /project1/room/shell_lines use this file; the custom parameter Part says which.
#   surface  the shell as a mesh of quads (lit faintly)
#   lines    rings of equal height and meridians over the shell (the visible structure)
EVERY = 4      # lines: one ring / meridian per this many grid rows / columns


def onSetupParameters(scriptOp):
    page = scriptOp.appendCustomPage('Shell')
    page.appendMenu('Part', label='Part')
    scriptOp.par.Part.menuNames = ['surface', 'lines']
    page.appendPulse('Rebuild', label='Rebuild (after editing src/shell.py)')
    return


def onPulse(par):
    if par.name == 'Rebuild':
        par.owner.cook(force=True)
    return


def onCook(scriptOp):
    shell = op('/project1/room/shell_py').module
    A, E, P = shell.grid()
    rows, cols = P.shape[:2]
    scriptOp.clear()
    pts = [None] * (rows * cols)
    for r in range(rows):
        for c in range(cols):
            p = scriptOp.appendPoint()
            p.P = tuple(float(v) for v in P[r, c])
            pts[r * cols + c] = p
    if scriptOp.par.Part.eval() == 'surface':
        for r in range(rows - 1):
            for c in range(cols - 1):
                poly = scriptOp.appendPoly(4, closed=True, addPoints=False)
                poly[0].point = pts[r * cols + c]
                poly[1].point = pts[(r + 1) * cols + c]
                poly[2].point = pts[(r + 1) * cols + c + 1]
                poly[3].point = pts[r * cols + c + 1]
    else:
        for r in range(0, rows, EVERY):
            poly = scriptOp.appendPoly(cols, closed=False, addPoints=False)
            for c in range(cols):
                poly[c].point = pts[r * cols + c]
        for c in range(0, cols, EVERY):
            poly = scriptOp.appendPoly(rows, closed=False, addPoints=False)
            for r in range(rows):
                poly[r].point = pts[r * cols + c]
    return
