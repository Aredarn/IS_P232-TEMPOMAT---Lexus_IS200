"""IS200 ESP32 cruise control - schematic (net-label style), consistent with netlist.py."""
import sys
import schemdraw
import schemdraw.elements as elm
schemdraw.config(fontsize=9, lw=1.1, font='DejaVu Sans')

NETC = '#1f5fbf'

def tag(d, xy, name, side='right', L=0.8):
    """short wire + net label"""
    x, y = xy
    if side == 'right':
        d.add(elm.Line().at((x, y)).to((x + L, y)))
        d.add(elm.Label().at((x + L + 0.1, y)).label(name, loc='right', halign='left', color=NETC, fontsize=9))
    elif side == 'left':
        d.add(elm.Line().at((x, y)).to((x - L, y)))
        d.add(elm.Label().at((x - L - 0.1, y)).label(name, halign='right', color=NETC, fontsize=9))
    elif side == 'up':
        d.add(elm.Line().at((x, y)).to((x, y + L)))
        d.add(elm.Label().at((x, y + L + 0.25)).label(name, valign='bottom', color=NETC, fontsize=9))
    elif side == 'down':
        d.add(elm.Line().at((x, y)).to((x, y - L)))
        d.add(elm.Label().at((x, y - L - 0.25)).label(name, valign='top', color=NETC, fontsize=9))

def gnd(d, xy):
    d.add(elm.Ground().at(xy))

def title(d, xy, s):
    d.add(elm.Label().at(xy).label(s, fontsize=12, halign='left', color='#222', font='DejaVu Sans'))

def box(d, x0, y0, x1, y1):
    d.add(elm.Line().at((x0, y0)).to((x1, y0)).color('#bbb').linestyle(':'))
    d.add(elm.Line().at((x1, y0)).to((x1, y1)).color('#bbb').linestyle(':'))
    d.add(elm.Line().at((x1, y1)).to((x0, y1)).color('#bbb').linestyle(':'))
    d.add(elm.Line().at((x0, y1)).to((x0, y0)).color('#bbb').linestyle(':'))

def ic(d, xy, name, label, pins, w=4.0, spacing=1.0):
    """pins: list of (side, pinnum, pinname, net or None)"""
    P = [elm.IcPin(name=pn, pin=str(num), side=side, anchorname=f'p{num}') for side, num, pn, net in pins]
    e = elm.Ic(pins=P, pinspacing=spacing, edgepadH=0.5, edgepadW=w*0.35, lofst=0.12, plblsize=8)
    e = e.right().anchor('center').at(xy).label(f'{name}\n{label}', 'top', fontsize=9)
    d.add(e)
    for side, num, pn, net in pins:
        if net is None: continue
        a = getattr(e, f'p{num}')
        if net == 'GND':
            if side == 'bottom': gnd(d, a)
            else:
                dx = -0.6 if side == 'left' else 0.6
                d.add(elm.Line().at(a).to((a[0] + dx, a[1]))); gnd(d, (a[0] + dx, a[1]))
        else:
            tag(d, a, net, {'top': 'up', 'bottom': 'down'}.get(side, side), L=1.5 if side == 'top' else 0.6)
    return e

# usage: python3 schematic.py [out.svg|out.png|out.pdf]   (default: schematic.svg)
OUT = sys.argv[1] if len(sys.argv) > 1 else 'schematic.svg'
with schemdraw.Drawing(file=OUT, show=False, canvas='svg' if OUT.endswith('.svg') else 'matplotlib', dpi=90) as d:
    d.config(unit=2.2)
    title(d, (0, 33.5), 'IS200 ESP32 cruise control · schematic v1.1 (2026-12)   ·   blue names are net labels: nets with the same name are connected')

    # ---------------- Connectors ----------------
    title(d, (0, 31.6), 'Connectors')
    box(d, -0.4, 20.4, 11.6, 31.2)
    x1 = ic(d, (1.6, 27.4), 'X1', 'Micro-Fit 6p (E5 pedal)', [
        ('right', 1, '1', 'VPA_IN'), ('right', 2, '2', 'VPA2_IN'), ('right', 3, '3', 'VPA_OUT'),
        ('right', 4, '4', 'VPA2_OUT'), ('right', 5, '5', 'VC'), ('right', 6, '6', 'E2')], w=1.4, spacing=0.8)
    x2 = ic(d, (7.4, 26.6), 'X2', 'Micro-Fit 8p (12 V signals)', [
        ('right', 1, '1', '+12V_IN'), ('right', 2, '2', 'GND'), ('right', 3, '3', 'ST1'),
        ('right', 4, '4', 'STP'), ('right', 5, '5', 'CCS'), ('right', 6, '6', 'SPD'),
        ('right', 7, '7', 'GND'), ('right', 8, '8', None)], w=1.4, spacing=0.8)
    d.add(elm.Label().at((-0.2, 22.0)).label('X1 (to E5):\n1–2 in from the pedal\n3–4 out to the ECU\n5 VC (E5-2)\n6 E2 (E5-18)', halign='left', fontsize=8, color='#555'))
    d.add(elm.Label().at((5.6, 21.6)).label('X2: 1 +B (E2-16, 1 A fuse)\n2 GND (E5-17)  3 ST1− (E3-12)\n4 STP (E3-6)  5 CCS (E3-22)\n6 SPD (E3-28)  7 GND, second wire\n8 free', halign='left', fontsize=8, color='#555'))

    # ---------------- Power ----------------
    title(d, (12.5, 31.6), 'Power: +B → 5 V')
    box(d, 12.1, 24.0, 31.0, 31.2)
    y = 28.8
    tag(d, (14.6, y), '+12V_IN', 'left', 0.6)
    d1 = d.add(elm.Schottky().at((14.6, y)).right().label('D1\n1N5822', 'top'))
    d.add(elm.Dot()); vb = d1.end
    d.add(elm.Line().at(vb).right().length(1.2))
    tvsp = d.here
    d.add(elm.Dot())
    d.add(elm.Zener().at(tvsp).down().reverse().label('D4\nP6SMB24CA\n(TVS)', 'right'))
    gnd(d, d.here)
    ln = d.add(elm.Line().at(tvsp).right().length(1.2))
    ps = ic(d, (21.6, y - 0.6), 'PS1', 'TSR1-2450', [
        ('left', 1, 'IN', None), ('bottom', 2, 'GND', 'GND'), ('right', 3, 'OUT', None)], w=2.6, spacing=1.0)
    d.add(elm.Line().at(ln.end).to((ln.end[0], ps.p1[1]))); d.add(elm.Line().at((ln.end[0], ps.p1[1])).to(ps.p1))
    d2 = d.add(elm.Schottky().at(ps.p3).right().label('D2\n1N5822', 'top'))
    d.add(elm.Dot())
    p5 = d2.end
    tag(d, p5, '+5V', 'right', 0.8)
    d.add(elm.Label().at((24.2, y - 0.6)).label('5V_DCDC', fontsize=8, color='#777'))
    d.add(elm.Label().at((16.8, y + 0.6)).label('VBAT', fontsize=8, color='#777'))
    d.add(elm.Label().at((12.6, 25.2)).label('D2: USB does not back-feed the DC-DC;\non the bench it also runs from USB (the DAC is dead without VC).', halign='left', fontsize=8, color='#555'))

    # ---------------- Relay + driver ----------------
    title(d, (32.5, 31.6), 'Relay: pedal ↔ DAC, brake releases it in hardware; ST1− sense')
    box(d, 32.1, 13.0, 55.6, 31.2)
    # coil
    tag(d, (36.0, 29.4), 'ST1 (X2-3)', 'up', 0.5)
    d.add(elm.Dot().at((36.0, 29.4)))
    coil = d.add(elm.Inductor2(loops=3).at((36.0, 29.4)).down().length(2.4))
    d.add(elm.Label().at((35.6, 28.2)).label('K1 coil\n(1–16)', halign='right', fontsize=8))
    d3x = 38.4
    d.add(elm.Line().at((36.0, 29.4)).to((d3x, 29.4)))
    d.add(elm.Line().at(coil.end).to((d3x, coil.end[1])))
    d.add(elm.Diode().at((d3x, coil.end[1])).up().toy(29.4))
    d.add(elm.Label().at((d3x + 0.4, 28.2)).label('D3\n1N4148', halign='left', fontsize=8))
    d.add(elm.Dot().at(coil.end))
    d.add(elm.Line().at(coil.end).down().length(0.5))
    q = d.add(elm.BjtNpn(circle=True).right().anchor('collector').at((36.0, coil.end[1] - 0.5)))
    d.add(elm.Label().at((q.emitter[0] + 0.5, q.emitter[1] + 0.9)).label('Q1\nBC337', halign='left', fontsize=8))
    gnd(d, q.emitter)
    d.add(elm.Line().at(q.base).left().length(0.9)); bnode = d.here
    d.add(elm.Dot().at(bnode))
    r2 = d.add(elm.Resistor().at(bnode).down().length(1.8))
    d.add(elm.Label().at((bnode[0] - 0.35, bnode[1] - 0.9)).label('R2\n100k', halign='right', fontsize=8))
    gnd(d, r2.end)
    r1 = d.add(elm.Resistor().at(bnode).left().length(2.0).label('R1 1k', 'top', fontsize=8))
    tag(d, r1.end, 'RELAY (GPIO26)', 'left', 0.4)
    d.add(elm.Label().at((36.5, coil.end[1] + 0.25)).label('COIL_N', halign='left', fontsize=7, color='#777'))
    d.add(elm.Label().at((32.6, 16.2)).label('ST1− = NC contact of the brake switch: brake\npressed → no 12 V on the coil\n→ relay releases, the pedal goes\nto the ECU, independent of software.', halign='left', fontsize=8, color='#555'))
    # ST1- sense for the firmware
    tag(d, (34.6, 21.6), 'ST1', 'up', 0.4)
    r19 = d.add(elm.Resistor().at((34.6, 21.6)).down().length(2.0)); d.add(elm.Label().at((34.15, 20.6)).label('R19\n100k', halign='right', fontsize=8))
    d.add(elm.Dot()); sn = r19.end
    r20 = d.add(elm.Resistor().at(sn).down().length(2.0)); d.add(elm.Label().at((34.15, sn[1] - 1.0)).label('R20\n27k', halign='right', fontsize=8))
    gnd(d, r20.end)
    d.add(elm.Line().at(sn).right().length(1.2)); sc = d.here
    d.add(elm.Dot())
    c8 = d.add(elm.Capacitor().at(sc).down().length(1.4)); d.add(elm.Label().at((sc[0] + 0.45, sc[1] - 0.7)).label('C8\n100n', halign='left', fontsize=8))
    gnd(d, c8.end)
    tag(d, sc, 'ST1_ADC (IO13)', 'right', 0.5)
    # contacts
    for i, (com, nc, no, rr, dac, lab) in enumerate([
            ('VPA_OUT', 'VPA_IN', 'VPA_DAC', 'R3', 'DAC_A', 'K1a (4-6-8)'),
            ('VPA2_OUT', 'VPA2_IN', 'VPA2_DAC', 'R4', 'DAC_B', 'K1b (13-11-9)')]):
        yy = 28.4 - i * 6.6
        sw = d.add(elm.SwitchSpdt2().at((47.0, yy)).right().reverse().label(lab, 'top', ofst=0.4))
        # sw.a = common (right), b/c = the two throws (left)
        tag(d, sw.a, com + ' (X1)', 'right', 0.6)
        tag(d, sw.b, nc + ' (NC)', 'left', 1.0)
        d.add(elm.Line().at(sw.c).left().length(0.6))
        rx = d.add(elm.Resistor().left().label(f'{rr}\n220', 'bottom').length(2.0))
        tag(d, rx.end, dac, 'left', 0.5)
        d.add(elm.Label().at((sw.c[0] - 0.4, sw.c[1] - 0.45)).label('NO', fontsize=7, color='#777'))
    d.add(elm.Label().at((41.0, 14.3)).label('at rest (NC): pedal → ECU\nenergised (NO): DAC → 220 Ω → ECU', halign='left', fontsize=8, color='#555'))

    # ---------------- DAC + level shifter ----------------
    title(d, (56.9, 31.6), 'DAC (from VC, ratiometric) + 3.3→5 V level shifter')
    box(d, 56.5, 13.0, 80.0, 31.2)
    u2 = ic(d, (72.0, 24.6), 'U2', 'MCP4922', [
        ('left', 1, 'VDD', 'VC'), ('left', 3, 'CS', 'CS_5V'), ('left', 4, 'SCK', 'SCK_5V'), ('left', 5, 'SDI', 'SDI_5V'),
        ('left', 8, 'LDAC', 'GND'), ('left', 9, 'SHDN', 'VC'),
        ('right', 14, 'VOUTA', 'DAC_A'), ('right', 13, 'VREFA', 'VC'), ('right', 10, 'VOUTB', 'DAC_B'),
        ('right', 11, 'VREFB', 'VC'), ('right', 12, 'VSS', 'GND')], w=3.0, spacing=0.75)
    u3 = ic(d, (61.8, 22.0), 'U3', '74AHCT125', [
        ('left', 2, '1A', 'SCK_3V'), ('left', 5, '2A', 'MOSI_3V'), ('left', 9, '3A', 'CS_3V'), ('left', 12, '4A', 'GND'),
        ('right', 3, '1Y', 'SCK_5V'), ('right', 6, '2Y', 'SDI_5V'), ('right', 8, '3Y', 'CS_5V'), ('right', 11, '4Y', None),
        ('bottom', 7, 'GND', 'GND'), ('top', 14, 'VCC', 'VC')], w=2.6, spacing=0.75)
    d.add(elm.Label().at((65.4, 15.2)).label('1OE, 2OE, 3OE, 4OE (1, 4, 10, 13) → GND', halign='left', fontsize=8, color='#555'))
    for k, xy in enumerate([(61.0, 28.6), (63.6, 28.6)]):
        c = d.add(elm.Capacitor().at(xy).down().length(1.4).label(f'C{k+1}\n100n', 'right', fontsize=8))
        tag(d, xy, 'VC', 'up', 0.4); gnd(d, c.end)
    d.add(elm.Label().at((65.4, 13.7)).label('VDD = VREF = VC: the output is ratiometric with the pedal sensor and never exceeds VC.\nFirmware: BUF=0, GA=1×, LDAC=GND.', halign='left', fontsize=8, color='#555'))

    # ---------------- ADC ----------------
    title(d, (0, 19.6), 'Pedal and VC measurement (ADS1115 module)')
    box(d, -0.4, 0.0, 25.0, 19.2)
    u5 = ic(d, (19.6, 11.6), 'U5', 'ADS1115-M module', [
        ('left', 1, 'VDD', '+3V3'), ('left', 2, 'GND', 'GND'), ('left', 3, 'SCL', 'SCL'), ('left', 4, 'SDA', 'SDA'),
        ('left', 5, 'ADDR', 'GND'), ('left', 6, 'ALRT', None),
        ('right', 7, 'A0', 'ADC_A0'), ('right', 8, 'A1', 'ADC_A1'), ('right', 9, 'A2', 'ADC_A2'), ('right', 10, 'A3', 'E2')], w=2.6, spacing=0.75)
    for i, (src, mid, rt, rb, cc) in enumerate([('VPA_IN', 'ADC_A0', 'R5', 'R6', 'C4'), ('VPA2_IN', 'ADC_A1', 'R7', 'R8', 'C5'), ('VC', 'ADC_A2', 'R9', 'R10', 'C6')]):
        x = 1.6 + i * 4.3
        tag(d, (x, 16.8), src, 'up', 0.4)
        rtop = d.add(elm.Resistor().at((x, 16.8)).down().length(2.2)); d.add(elm.Label().at((x - 0.45, 15.7)).label(f'{rt}\n100k', halign='right', fontsize=8))
        d.add(elm.Dot()); m = rtop.end
        rbot = d.add(elm.Resistor().at(m).down().length(2.2)); d.add(elm.Label().at((x - 0.45, m[1] - 1.1)).label(f'{rb}\n100k', halign='right', fontsize=8))
        gnd(d, rbot.end)
        d.add(elm.Line().at(m).right().length(1.2)); cx = d.here
        d.add(elm.Dot())
        cap = d.add(elm.Capacitor().at(cx).down().length(1.6).label(f'{cc}\n100n', 'right', fontsize=8))
        gnd(d, cap.end)
        tag(d, cx, mid, 'up', 0.5)
    d.add(elm.Label().at((0.0, 4.6)).label('Divider ½: 5 V → 2.5 V (FSR ±4.096 V). The same divider on VPA and VC,\nso the VPA/VC ratio is exact. E2 goes directly to A3 (ground offset measurement).', halign='left', fontsize=8, color='#555'))

    # ---------------- LM393 ----------------
    title(d, (26.4, 11.6), 'Speed signal and STP (LM393)')
    box(d, 26.0, 0.0, 55.6, 11.2)
    u4 = ic(d, (45.4, 6.2), 'U4', 'LM393', [
        ('left', 3, 'IN1+', 'SPD_DIV'), ('left', 2, 'IN1−', 'VTH'), ('left', 5, 'IN2+', 'STP_DIV'), ('left', 6, 'IN2−', 'VTH'),
        ('right', 1, 'OUT1', 'SPD_OUT (GPIO17)'), ('right', 7, 'OUT2', 'STP_OUT (GPIO16)'),
        ('top', 8, 'VCC', '+5V'), ('bottom', 4, 'GND', 'GND')], w=2.6, spacing=0.8)
    for i, (src, mid, rt, rb) in enumerate([('SPD', 'SPD_DIV', 'R11', 'R12'), ('STP', 'STP_DIV', 'R13', 'R14'), ('+3V3', 'VTH', 'R15', 'R16')]):
        x = 28.0 + i * 3.6
        tag(d, (x, 9.4), src, 'up', 0.4)
        rtop = d.add(elm.Resistor().at((x, 9.4)).down().length(2.2)); d.add(elm.Label().at((x - 0.45, 8.3)).label(f'{rt}\n100k', halign='right', fontsize=8))
        d.add(elm.Dot()); m = rtop.end
        rbot = d.add(elm.Resistor().at(m).down().length(2.2)); d.add(elm.Label().at((x - 0.45, m[1] - 1.1)).label(f'{rb}\n100k', halign='right', fontsize=8))
        gnd(d, rbot.end)
        tag(d, m, mid, 'right', 0.5)
    c3 = d.add(elm.Capacitor().at((51.5, 9.4)).down().length(1.4).label('C3\n100n', 'right', fontsize=8))
    tag(d, (51.5, 9.4), '+5V', 'up', 0.4); gnd(d, c3.end)
    d.add(elm.Label().at((26.4, 1.0)).label('Input divided by 2, threshold 1.65 V; works for 12 V and 5 V, square and sine signals.\nHigh impedance: does not load the ECU speed signal. The outputs are open collector:\nthe firmware enables the internal pull-ups on GPIO16/17.', halign='left', fontsize=8, color='#555'))

    # ---------------- ESP32 + CCS ----------------
    title(d, (56.9, 11.6), 'ESP32 D1 mini (inner 2×10 rows) and steering-column switch')
    box(d, 56.5, 0.0, 80.0, 11.2)
    u1 = ic(d, (73.4, 5.6), 'U1', 'ESP32-D1-MINI', [
        ('left', 4, 'IO36', 'CCS_ADC'), ('left', 6, 'IO26', 'RELAY'), ('left', 8, 'IO18', 'SCK_3V'), ('left', 10, 'IO19', 'CS_3V'),
        ('left', 12, 'IO23', 'MOSI_3V'), ('left', 16, '3V3', '+3V3'), ('left', 18, 'IO13', 'ST1_ADC'),
        ('right', 25, 'IO22', 'SCL'), ('right', 27, 'IO21', 'SDA'), ('right', 29, 'IO17', 'SPD_OUT'), ('right', 31, 'IO16', 'STP_OUT'),
        ('right', 35, '5V', '+5V'), ('right', 33, 'GND', 'GND')], w=2.6, spacing=0.7)
    # CCS
    tag(d, (59.0, 9.8), '+3V3', 'up', 0.3)
    r17 = d.add(elm.Resistor().at((59.0, 9.8)).down().length(2.0)); d.add(elm.Label().at((59.45, 8.8)).label('R17\n1k', halign='left', fontsize=8))
    d.add(elm.Dot()); cn = r17.end
    tag(d, cn, 'CCS (X2-5)', 'left', 0.4)
    r18 = d.add(elm.Resistor().at(cn).down().length(2.0)); d.add(elm.Label().at((59.45, cn[1] - 1.0)).label('R18\n100k', halign='left', fontsize=8))
    d.add(elm.Dot()); ca = r18.end
    c7 = d.add(elm.Capacitor().at(ca).down().length(1.4)); d.add(elm.Label().at((58.5, ca[1] - 0.7)).label('C7\n100n', halign='right', fontsize=8))
    gnd(d, c7.end)
    tag(d, ca, 'CCS_ADC', 'right', 0.5)
    d.add(elm.Label().at((56.8, 0.7)).label('CCS: RES≈0.6 V, SET≈1.3 V, CANCEL≈2.0 V, MAIN≈0 V, neutral 3.3 V', halign='left', fontsize=8, color='#555'))
