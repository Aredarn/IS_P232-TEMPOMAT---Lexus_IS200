# IS200 ESP32 cruise control – project handoff (for Claude Code)

Exported from a claude.ai chat on 2026-12-15. The owner is **Martin** (Hungarian; answer him in Hungarian, short and practical). He's a .NET/Angular developer with no Linux experience. He wants concise, practical answers with concrete examples.

---

## 1. The goal in one paragraph

Martin's 1999 pre-facelift **Lexus IS200** (1G-FE, early ETCS-i drive-by-wire) was converted from automatic to a **J160 6-speed manual**. It runs a **manual ECU** on the **automatic wiring harness**. The manual ECU has no cruise control. Combining the automatic and manual ECUs was investigated and rejected as not feasible. The chosen solution is a **DIY ESP32 box that emulates the accelerator-pedal sensor signals VPA and VPA2** while cruise is active:

- **Resting state, and whenever the box is unpowered:** a DPDT relay passes the real pedal straight to the ECU.
- **Cruise engaged:** the relay switches and the ECU receives DAC outputs. A PI loop uses the vehicle speed signal to set a virtual "pedal position".
- **Driver presses the gas while cruising:** output = max(pedal, cruise), so overtaking works.
- **Brake:** the relay coil is powered from the brake switch **NC contact (ST1−)**, so braking drops the relay in hardware, independent of software. The supply returns when the brake is released, so the firmware must latch the trip (see section 4).
- **Controls:** the factory steering-column cruise stalk (CCS resistor ladder). The dash CRUISE lamp will not work (it is bus-driven).
- **No new wires in the engine bay or firewall.** Every connection is made at the ECU plugs. Martin explicitly said he does **not** want new wires pulled; the brake switch is enough. **No clutch switch** (he dropped it).

## 2. Car / ECU facts (from Lexus RM684E service manual + EWD452E)

| ECU pin | Signal | Wire colour | Condition | Factory value |
|---|---|---|---|---|
| E5-2 | VC (5 V sensor supply) | L-Y | ignition on | 4.5–5.5 V |
| E5-15 | VPA | LG-B | pedal released / floored | 0.3–0.9 V / 3.2–4.8 V |
| E5-16 | VPA2 | L-W | pedal released / floored | 1.8–2.7 V / 4.7–5.1 V |
| E5-18 | E2 (sensor ground) | BR | | 0 V |
| E5-17 | E1 (ECU ground) | BR | | 0 V |
| E3-22 | CCS (cruise stalk) | L-R | neutral / RES+ / SET− / CANCEL / MAIN | 10–16 V / 2.4–3.8 / 4.7–6.9 / 6.9–9.8 / <1 V (measured with the automatic ECU's pull-up) |
| E3-12 | ST1− (brake NC contact) | B-L | brake released / pressed | 10–14 V / <1 V |
| E3-6 | STP (brake lamp, NO contact) | G-W | brake pressed / released | 10–16 V / <1 V |
| E3-28 | SPD (vehicle speed) | W-L | Martin confirmed this pin is live and he wired it | waveform type still to be measured |
| E2-16 | +B (after EFI main relay, live with ignition) | B-R | | 12 V |

- **Cruise stalk** (switch connector pins 4–5): RES/ACC 220–260 Ω, SET/COAST 600–660 Ω, CANCEL 1500–1600 Ω, MAIN = short, neutral = open. With a 1 kΩ pull-up to 3.3 V this gives ≈0.6 / 1.3 / 2.0 / 0 / 3.3 V.
- **APPS location:** the '99 IS200 APPS sits on the throttle body and is cable-driven by the pedal.
- **P1120 / P1121:** inconsistent VPA vs. VPA2 (or VPA > ~4.8 V) sets these codes. The ECU then cuts the throttle motor and magnetic clutch, and only the cable limp mode remains. **The two output channels must always follow the measured VPA→VPA2 curve.**
- **E3-22 (CCS) and E3-12 (ST1−):** the manual ECU does not use them. They are leftovers from the automatic harness, so de-pinning them takes nothing away.

**Wiring method:**
- **De-pin** VPA and VPA2 into the box (harness side in, new terminal back into the ECU plug). **De-pin** CCS and ST1− into the box as well.
- **Tap** (strip a small window, solder, tape) VC, E2, STP, SPD, +B (via an inline 1 A fuse) and E1 (two separate splices, for X2-2 and X2-7).
- **ST1− also gets an inline 1 A fuse.** It is fed from the car's 7.5 A IGN fuse, which also feeds the ECU's ignition input (IGSW).
- The harness is never cut, and every change is reversible.

## 3. Box connectors (Molex Micro-Fit 3.0, PCB side = 90° headers)

**X1 – 6-pin, 43045-0600 (pedal signals to the E5 plug)**
| Pin | Signal |
|---|---|
| 1 | VPA in, from the pedal/harness (de-pinned from E5-15) |
| 2 | VPA2 in (de-pinned from E5-16) |
| 3 | VPA out, to the ECU (new terminal into E5-15) |
| 4 | VPA2 out (new terminal into E5-16) |
| 5 | VC (E5-2) |
| 6 | E2 (E5-18) |

**Bypass plug** (for driving without the box): 43020-0600 male housing with **1–3 and 2–4 jumpered**. X1 must be latched. Without the box and without the bypass plug, the ECU gets no pedal signal and goes into limp mode.

**X2 – 8-pin, 43045-0800 (12 V side)**

1. +B (E2-16, 1 A inline fuse)
2. GND (E1 / E5-17)
3. ST1− (E3-12)
4. STP (E3-6)
5. CCS (E3-22)
6. SPD (E3-28)
7. GND, second wire (E1, own splice; new in v1.1)
8. free

The two connectors have different pin counts on purpose, so they cannot be swapped. X1 does not need to be a shielded cable; OEM APPS wiring isn't shielded. If you do use a shielded cable, ground the drain at the box end only (on E2).

## 4. Hardware design v1.1 (final; the PCB is done)

### Changes v1.0 → v1.1 (2026-12-22, after a full review)
- **U5 (ADS1115) turned by 180°.** The v1.0 silkscreen outline was mirrored: with the module component side up and its body left of the header, VDD is the **bottom** pin (HESTORE product photo). v1.0 boards only work with the module mounted face down.
- **ST1− sense added:** R19 100k / R20 27k / C8 100 nF → IO13. Reason: a broken STP tap reads as "brake not pressed", and the relay would pull in again when the brake is released.
- **Second ground wire** on X2-7. Reason: with a single lost ground, the box current would return through E2 or VC into the ECU.
- **Relay holes 1.0 mm** (Omron datasheet; the KiCad footprint has 0.7 mm). Done in `build.py`.
- **U3 = SN74AHCT125N** instead of 74HCT125 (stock; same pinout).
- **Router:** minimum 0.3 mm hole-to-hole, also inside one net. English silkscreen.

### Key design decisions (changed vs. the original Claude Doc parts list)
- **Removed the MCP6002/MCP6022 op-amp buffer.** The MCP4922 output is already buffered and rail-to-rail; 220 Ω series resistors are enough.
- **Removed the TL431 + BAT54 "4.70 V ceiling".** It never protected against a runaway, because 4.7 V is already full throttle. If the DAC fails high, it is *safer* for the ECU to see an out-of-range value, throw P1120 and close the throttle.
- **Removed the 3× PC817 optocouplers.** An **LM393** handles both SPD and STP: high impedance, does not load the ECU's speed line, and works for square and sine waves (input ÷2, threshold 1.65 V).
- **The DAC and level shifter run from the ECU's VC** (VDD = VREFA = VREFB = VC). The output is therefore ratiometric with the pedal sensor and can never exceed VC.
- **LM2596 module → TRACO TSR1-2450** (SIP3, 6.5–36 V in). Protection is a 1N5822 series diode plus a P6SMB24CA TVS. A second 1N5822 after the DC-DC stops USB back-feeding the converter.
- **ADS1115-M2MINI → ADS1115-M** (GY-ADS1115 style), because only this module's pin order could be verified: VDD, GND, SCL, SDA, ADDR, ALRT, A0, A1, A2, A3.
- **Removed:** 200 kΩ, 10 µF, LEDs, perfboard and all spares. The dividers are now 100k/100k (÷2).
- **ESP32 board:** HESTORE ESP32-D1-MINI = MH-ET LIVE MiniKit layout (CP2104). **Only the inner 2×10 rows are used** (WeMos-compatible).

### GPIO map (ESP32)
| GPIO | Function |
|---|---|
| 26 | RELAY: 1k into the BC337 base, 100k base pull-down (relay off during boot/reset) |
| 18 / 23 / 19 | SPI SCK / MOSI / CS → 74AHCT125 (VCC = VC) → MCP4922 |
| 21 / 22 | I2C SDA / SCL → ADS1115 (addr 0x48, ADDR = GND) |
| 36 | CCS ADC: 1k pull-up to 3.3 V, 100k series, 100 nF |
| 17 | SPD_OUT (LM393 out 1, open collector) → **enable the internal pull-up** |
| 16 | STP_OUT (LM393 out 2, open collector) → **enable the internal pull-up** |
| 13 | ST1_ADC = 0.213 × ST1− (100k / 27k, 100 nF). Brake released 2.1–3.0 V, pressed 0 V. ADC2: usable with Bluetooth, not with Wi-Fi |

**ADS1115 channels:** A0 = VPA_in/2, A1 = VPA2_in/2, A2 = VC/2, A3 = E2 (direct). Use FSR ±4.096 V. The VPA and VC dividers are identical, so the VPA/VC ratio is exact.

### Firmware requirements (not written yet)
- **MCP4922:** unbuffered VREF (BUF=0), gain 1× (GA=1), LDAC tied low, SHDN high. Since VREF = VC: `code = ratio × 4096`, where `ratio = V_target / VC` (both measured by the ADS1115). The ECU measures against E2 and the DAC works against the box GND, so add the measured E2 offset to `V_target`; clamp the code to 0–4095.
- **SPI pins only when VC is present** (> 4.5 V), otherwise low, so USB power cannot feed the ECU's VC rail.
- **While cruise is off, the DAC follows the real pedal.** A stuck relay then still passes the pedal.
- **Learn the VPA→VPA2 curve** from the real pedal and always output a consistent pair; otherwise you get P1120/P1121.
- **Bumpless engage:** before energising the relay, set the DAC to the current APPS value.
- **Override:** output = max(pedal, cruise).
- **Ramp:** the output may only rise slowly. Enforce a configurable upper throttle limit.
- **Trip immediately (relay off) on any of these:**
  - STP goes high
  - ST1− missing (below about 8 V)
  - speed signal lost
  - VPA/VPA2 implausible
  - CANCEL or MAIN/OFF pressed
  - output sitting at the upper limit while speed keeps dropping (clutch pressed or hill too steep)
  - watchdog
- **Trips are latched.** Only a new SET or RES press may engage again, never the brake release.
- **Brake self-test:** refuse to engage until one brake press since power-up was seen on both STP and ST1−.
- **Use the RTC/task watchdog** so a hung CPU resets and the relay releases.
- **Bluetooth logging** is planned.
- **Clutch:** no clutch switch, so the rule for the driver is: CANCEL or brake before clutching. Pressing the clutch with cruise engaged will rev the engine to the limiter.
- **SPD scaling:** pulses/km to be calibrated against GPS.

### Testing order (from the doc)
1. **Bench:** a pot simulates the pedal, a signal generator or second ESP32 simulates the speed signal. Check relay switching, override and every trip. Also with the STP wire disconnected: brake press and release must leave cruise off.
2. **Car, engine off, ignition on:** scope the ECU input during relay switching, then read DTCs.
3. **Idle:** same checks, plus the throttle override.
4. **Empty road, with a passenger and logging:** trips first (brake, CANCEL, decel protection), then PI tuning on flat road, then uphill and downhill.

## 5. Netlist (single source of truth: `netlist.py`)

```
+12V_IN   D1.2 J2.1
+3V3      R15.1 R17.1 U1.16 U5.1
+5V       C3.1 D2.1 U1.35 U4.8
5V_DCDC   D2.2 PS1.3
VBAT      D1.1 D4.1 PS1.1
ADC_A0    C4.1 R5.2 R6.1 U5.7
ADC_A1    C5.1 R7.2 R8.1 U5.8
ADC_A2    C6.1 R10.1 R9.2 U5.9
CCS       J2.5 R17.2 R18.1
CCS_ADC   C7.1 R18.2 U1.4
COIL_N    D3.2 K1.16 Q1.1
CS_3V     U1.10 U3.9        CS_5V   U2.3 U3.8
SCK_3V    U1.8 U3.2         SCK_5V  U2.4 U3.3
MOSI_3V   U1.12 U3.5        SDI_5V  U2.5 U3.6
DAC_A     R3.1 U2.14        DAC_B   R4.1 U2.10
E2        J1.6 U5.10
GND       C1-C8.2 D4.2 J2.2 J2.7 PS1.2 Q1.3 R2.2 R6.2 R8.2 R10.2 R12.2 R14.2 R16.2 R20.2 U1.33 U2.8 U2.12 U3.1/4/7/10/12/13 U4.4 U5.2 U5.5
RELAY     R1.1 U1.6         RLY_B   Q1.2 R1.2 R2.1
SCL       U1.25 U5.3        SDA     U1.27 U5.4
SPD       J2.6 R11.1        SPD_DIV R11.2 R12.1 U4.3     SPD_OUT U1.29 U4.1
STP       J2.4 R13.1        STP_DIV R13.2 R14.1 U4.5     STP_OUT U1.31 U4.7
ST1       D3.1 J2.3 K1.1 R19.1     ST1_ADC C8.1 R19.2 R20.1 U1.18
VC        C1.1 C2.1 J1.5 R9.1 U2.1 U2.9 U2.11 U2.13 U3.14
VTH       R15.2 R16.1 U4.2 U4.6
VPA_IN    J1.1 K1.6 R5.1    VPA_OUT  J1.3 K1.4   VPA_DAC  K1.8 R3.2
VPA2_IN   J1.2 K1.11 R7.1   VPA2_OUT J1.4 K1.13  VPA2_DAC K1.9 R4.2
```

**Pin references:**
- **G5V-2 relay:** coil 1–16; pole A COM 4 / NC 6 / NO 8; pole B COM 13 / NC 11 / NO 9.
- **BC337 (TO-92):** 1 = C, 2 = B, 3 = E.
- **KiCad diodes:** pad 1 = cathode.
- **MCP4922 (PDIP-14):** 1 VDD, 3 CS, 4 SCK, 5 SDI, 8 LDAC, 9 SHDN, 10 VOUTB, 11 VREFB, 12 VSS, 13 VREFA, 14 VOUTA (verified against the datasheet).

## 6. BOM / ordering (HESTORE, Hungary; net prices, +27 % VAT)

The file is `out/hestore_rendeles.xml` (25 lines, exactly one unit). HESTORE cart import: Kosár → "Kosár export/import" → load the file, multiplier ("Szorzó") = 1.

| Ref | Part | HESTORE cid | Qty |
|---|---|---|---|
| U1 | ESP32-D1-MINI | 100.429.50 | 1 |
| U2 | MCP4922-E/P | 100.477.35 | 1 |
| U3 | SN74AHCT125N | 100.429.91 | 1 |
| U4 | LM393-CF | 100.430.37 | 1 |
| U5 | ADS1115-M | 100.417.98 | 1 |
| K1 | Omron G5V2-12 | 100.414.40 | 1 |
| Q1 | BC337-40 | 100.207.96 | 1 |
| D3 | 1N4148 | 100.230.64 | 1 |
| PS1 | TSR1-2450 | 100.407.21 | 1 |
| D1, D2 | 1N5822 | 100.222.55 | 2 |
| D4 | P6SMB24CAT3G | 100.375.81 | 1 |
| | 100k 1 % | 100.205.64 | 15 |
| R20 | 27k 1 % | 100.205.51 | 1 |
| | 1k 1 % | 100.205.17 | 2 |
| | 220R 1 % | 100.205.00 | 2 |
| | 100 nF | 100.259.92 | 8 |
| | DIL14 / DIL08 socket | 100.231.33 / 100.231.32 | 2 / 1 |
| | 40-pin header | 100.261.61 | 1 |
| | 43045-0600 / 43045-0800 (PCB, 90°) | 100.275.32 / 100.356.30 | 1 / 1 |
| | 43025-0600 / 43025-0800 (cable housings) | 100.281.87 / 100.356.43 | 1 / 1 |
| | 43020-0600 + 4× 43031-0007 (bypass plug) | 100.356.47 / 100.356.48 | 1 / 4 |

- **Stock (2026-12-22):** P6SMB24CAT3G is "on request" only. P6SMB18CA (100.221.41, 3 working days, SMB, 15.3 V stand-off) fits the same pads. MCP4922 and TSR1-2450: 3 working days.
- **Cost:** about 13k Ft net (about 16k gross).
- **Martin already has:** female Micro-Fit crimp contacts, cable, pot, USB cable, solder, ECU de-pin tool, heat-shrink.
- **Still to buy elsewhere:** two inline 1 A fuses with holders, for +B and ST1− (auto shop), the box, and the ECU terminals (only after identifying the terminal type on the car).
- **Customs (EU, since 1 July 2026):** a flat €3 duty per customs line on parcels ≤ €150, plus 27 % VAT. China/AliExpress isn't worth it for these parts (clone risk). A JLCPCB bare PCB, 5 pcs, is about 8–12k Ft including shipping and duty; fully assembled PCBA isn't worth it for 1–2 units.

## 7. PCB (`out/`)

- **Board:** 100 × 64 mm, 2 layers. **B.Cu is a nearly solid GND plane** (only about 115 mm of short jumpers). Signals are on F.Cu with a GND pour, plus 153 stitching vias on a 4 mm grid. There is a copper keep-out under the ESP32 antenna.
- **Rules:** tracks 0.3 mm signal / 0.5–0.6 mm power, 0.25 mm clearance, 0.8/0.4 mm vias.
- **Parts:** all through-hole except the SMB TVS. M3 holes in the corners. Micro-Fit right-angle headers at the left (X2) and right (X1) edges; ESP32 USB at the bottom edge.
- **KiCad 7 DRC:** 0 unconnected, 0 clearance errors. The only remaining items are silkscreen warnings, "library not configured" notes and 10 single-spoke thermals.
- **Checked:** the exported Gerbers and drill files were rasterised and traced independently of KiCad: 41 nets, 380 plated holes, no shorts, no opens, clearance ≥ 0.25 mm. On Windows, KiCad 7.0.11 reproduces the v1.0 routing exactly.

**Files:**
- `IS200_tempomat_gerber_JLCPCB.zip`: upload this to JLCPCB
- `IS200_tempomat.kicad_pcb`
- `IS200_tempomat_schematic.pdf` / `.png`: the schematic (schemdraw, net-label style)
- `IS200_tempomat_assembly.pdf`: assembly drawing
- `IS200_tempomat_PCB_copper.png`, `IS200_tempomat_PCB_bottom_ground.png`, `IS200_tempomat_PCB_silkscreen.png`: PCB images

### Regenerating

Commands and one-time setup (Windows, KiCad **7.0.11**): see "Regenerating the board" in `README.md`. KiCad is installed per user in `%LOCALAPPDATA%\Programs\KiCad\7.0`; its own `python.exe` runs `build.py`, `check.py`, `make_routed.py` and `render.py`. `schematic.py` needs a normal Python with `schemdraw`.

`kicad-cli` 7 has no DRC command. From Python, `pcbnew.WriteDRCReport` hangs on a hidden assert window unless a `wx.App` with `SetAssertMode(wx.APP_ASSERT_SUPPRESS)` exists first.

`schematic.py` is drawn by hand and does **not** read `netlist.py`: change both together.

**Notes on the toolchain:**
- **Router:** `router.py` is a home-made grid A* router (0.2 mm grid, rip-up), deterministic and about 15 s per run. FreeRouting was **not** used. B.Cu has a cost factor of 7, so it is used only for short jumpers. GND is not routed; it connects through the planes.
- **ESP32 footprint:** `lib.pretty/ESP32_D1_MINI_inner.kicad_mod`, derived from github.com/r0oland/ESP32_mini_KiCad_Library, inner rows only, drill changed to 1.0 mm.
- **ADS1115 module body:** drawn on the silkscreen as a rectangle left of its header (x 64–81, y 1.5–29), component side up, VDD = bottom pin. Keep that area free of tall parts.

## 8. Open items / must-check before ordering
1. **Verify the ESP32 board pinout** against the received board.
   - Left inner row: RST, IO36, IO26, IO18, IO19, IO23, IO5, 3V3, IO13, SD3.
   - Right inner row: TX, RX, IO22, IO21, IO17, IO16, GND, 5V, TD0, SD0.
   - The USB end faces the PCB edge.
2. **Verify the ADS1115-M header order** on the received part (component side up, header on the right: VDD at the **bottom**, A3 at the top).
3. **Measurements on the car before building:**
   - APPS curve (VPA vs VPA2 in XY mode on the scope, plus VC and E2)
   - SPD waveform and level, and pulses/km
   - stalk resistances
   - ST1−/STP levels
   - **ECU terminal type** (to order new terminals)
   - **Note:** the ECU pinout drawing is an ECU-side view; looking into the harness plug you see its mirror image.
4. **Update the Claude Doc.** It still lists the old parts (MCP6002, TL431, PC817, LM2596, 4.70 V ceiling). Martin was offered this; he hasn't answered.
5. **Write the firmware** (nothing written yet). Suggested: ESP-IDF or Arduino, PCNT for speed, I2C ADS1115 at 860 SPS, SPI DAC, BT logging.
6. **Optional:** a nicer hand-tidy of the routing in KiCad (it is electrically fine as is).

## 9. Links
- **Car notes** (throttle-response / pedal-remap limits, P1126 start-up diagnosis, connector part numbers): `docs/car-notes.md`
- **Old Hungarian description** (PDF of the Claude Doc, 2026-12-11): `docs/archive/`. ECU pinout pages are useful, the parts list is outdated.
- **Claude Doc** (description, wiring, safety rules, test order, ECU pinout tab with drawings for both ECUs): https://claude.ai/artifact/JZfnfsaVhD5o7jGy5pp2Wx
- **Interactive 3D model of the box** (older design, exploded view, switchable data-cable view): https://claude.ai/artifact/KyvkJJFXh1sySTCkmgpNCU
- **RM684E service manual index** (EWD452E is in the same place): https://jdmfsm.info/Auto/Japan/Lexus/IS/XE10%20IS200%20IS300%20(1998-2005)/2001%20IS200%20Service%20Manual%20Europe%20(RM684E)/site/index.html
- **Similar DIY project** (relay bypass plus a 4.70 V ceiling): https://github.com/rimidalv333/lexus-is200-dossier
- **HESTORE cart import format:** https://www.hestore.hu/help/faq.php?b
