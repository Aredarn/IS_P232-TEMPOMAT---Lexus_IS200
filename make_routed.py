import sys, time, math, pcbnew
import build
import router
from router import Router
mm = pcbnew.FromMM

ANT = (31.7, 25.6, 62.3, 33.2)       # keep-out area under the ESP32 antenna (mm)

def zones(b):
    gnd = b.FindNet('GND')
    W, H = build.W, build.H
    for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b)
        z.SetLayer(lay); z.SetNet(gnd)
        o = z.Outline(); o.NewOutline()
        for x, y in [(0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)]:
            o.Append(mm(x), mm(y))
        z.SetLocalClearance(mm(0.35)); z.SetMinThickness(mm(0.3))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.5)); z.SetThermalReliefSpokeWidth(mm(0.5))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName('GND')
        b.Add(z)
    k = pcbnew.ZONE(b)
    k.SetIsRuleArea(True)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); k.SetLayerSet(ls)
    k.SetDoNotAllowCopperPour(True); k.SetDoNotAllowTracks(True); k.SetDoNotAllowVias(True)
    k.SetDoNotAllowPads(False); k.SetDoNotAllowFootprints(False)
    o = k.Outline(); o.NewOutline()
    x0, y0, x1, y1 = ANT
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        o.Append(mm(x), mm(y))
    k.SetZoneName('ESP32 antenna')
    b.Add(k)

if __name__ == '__main__':
    b = build.build('tempomat.kicad_pcb')
    r = Router(b, keepouts=[ANT])
    lens = {}
    for nid, pads in r.pads.items():
        xs = [p[1][0] for p in pads]; ys = [p[1][1] for p in pads]
        lens[nid] = (max(xs) - min(xs)) + (max(ys) - min(ys))
    gnd = r.nets['GND']
    router.LAYER_COST[:] = [1.0, 7.0]        # B.Cu = ground plane: short jumpers only
    order = sorted([n for n in r.pads if n != gnd], key=lambda n: lens[n])   # GND is connected by the plane
    t0 = time.time()
    ok = r.run(order, max_iter=10)
    print('routing ok:', ok, f'{time.time()-t0:.0f}s')
    # GND stitching vias on a 4 mm grid where free
    vm = r.via_mask(gnd)
    import numpy as np
    stitch = []
    step = int(4.0 / router.G)
    for iy in range(int(3 / router.G), r.ny - int(3 / router.G), step):
        for ix in range(int(3 / router.G), r.nx - int(3 / router.G), step):
            if vm[iy, ix] and r.edge_dist[iy, ix] > 1.5:
                stitch.append((ix * router.G, iy * router.G))
    r.vias.setdefault(gnd, []).extend(stitch)
    print('stitching vias:', len(stitch))
    r.write(b)
    pcbnew.SaveBoard('tempomat_routed.kicad_pcb', b)
    b = pcbnew.LoadBoard('tempomat_routed.kicad_pcb')
    zones(b)
    b.BuildConnectivity()
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    import silk; silk.apply(b); silk.extras(b)
    pcbnew.SaveBoard('tempomat_routed.kicad_pcb', b)
    print('saved')
