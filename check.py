"""Courtyard overlap and board-edge check of the placement."""
import sys, subprocess, pcbnew
from build import W, H
mm = pcbnew.ToMM
f = sys.argv[1] if len(sys.argv) > 1 else 'tempomat.kicad_pcb'
b = pcbnew.LoadBoard(f)
boxes = {}
for fp in b.GetFootprints():
    ref = fp.GetReference()
    # courtyard if present, otherwise around the pads + fab layer
    cy = fp.GetCourtyard(pcbnew.F_CrtYd)
    if cy.OutlineCount():
        bb = cy.BBox()
        x0, y0, x1, y1 = mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())
    else:
        bb = fp.GetBoundingBox(False, False)
        x0, y0, x1, y1 = mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())
    boxes[ref] = (x0, y0, x1, y1)
bad = 0
refs = sorted(boxes)
for i, a in enumerate(refs):
    A = boxes[a]
    if A[0] < -1.0 or A[1] < -0.01 or A[2] > W + 1.0 or A[3] > H + 0.01:
        print(f'OUTSIDE {a}: {A[0]:.1f},{A[1]:.1f} – {A[2]:.1f},{A[3]:.1f}'); bad += 1
    for c in refs[i+1:]:
        B = boxes[c]
        ox = min(A[2], B[2]) - max(A[0], B[0]); oy = min(A[3], B[3]) - max(A[1], B[1])
        if ox > 0.05 and oy > 0.05:
            print(f'OVERLAP {a}-{c}: {ox:.2f}x{oy:.2f}'); bad += 1
print('errors:', bad)
for r in ['J1','J2','K1','U1','U5','PS1']:
    print(r, ['%.1f' % v for v in boxes[r]])
