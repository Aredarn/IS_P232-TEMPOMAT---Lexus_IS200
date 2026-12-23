# IS200 car notes (findings, 2026-12-16)

Notes that came up while designing the cruise box and may be needed later. Sources are the Lexus IS200 service manual **RM684E** and wiring diagram **EWD452E**, as mirrored in [rimidalv333/lexus-is200-dossier](https://github.com/rimidalv333/lexus-is200-dossier).

## 1. Can the box make the ETCS-i throttle open faster?

**Short answer: no.** The box can only reshape the pedal signal the ECU sees (VPA/VPA2). The real opening speed is set by:
- the ECU's own target map and motor control loop
- the throttle motor, magnetic clutch, gearing and return spring

The box cannot change any of those.

**What the box *can* do (a possible future "sport mode", firmware only, same hardware):**
- **Steeper pedal curve.** For example, 20 % pedal → 35–40 % to the ECU. The car feels sharper, but full pedal stays the same; it is a sensitivity change, not more power. Commercial units such as Siecle DCX-T3 + FA-OTB (lists GXE10 1G-FE support), Pedal Commander and Sprint Booster work this way. Siecle also intercepts at ECU plug E5.
- **Lead / anticipation term.** On a fast stab, briefly send more than the pedal position, proportional to the pedal's rate of change. This only helps if the ECU deliberately rate-limits or filters the pedal target. That is **unconfirmed** for this ECU (the dossier also lists it as unknown).

**How to find out:**
1. Before writing any of this, scope VPA and the throttle position signal VTA together on a sharp pedal stab. The delay between them shows the stock map and any rate limit.
2. The current PCB has **no VTA input**. If the box itself should log the plate position, add a channel in v1.1.

**Constraints if this is ever implemented:**
- **The box must stay in the signal path permanently** (relay energised). A failure would then affect normal driving, not just cruise. Braking still drops the relay in hardware.
- **Full pedal must stay below the P1120 limit.** The dossier quotes VPA ≥ 4.8 V for the 1G-FE; the 2JZ-GE supplement page (RM870E) lists 4.7 V. Firmware must clamp this. This is the use case the dossier's 4.70 V ceiling was designed for. Cruise alone never needs it.
- **Keep VPA/VPA2 consistent.** The fault checks have time windows: most P1120/P1121 conditions must persist for **2.0 s** (the "both channels low" case for 0.4 s). A short glitch is tolerated; a wrong steady value is not.

## 2. P1126 – magnetic clutch circuit (intermittent, only at start-up)

**Symptom:**
- Occasionally sets P1126 **only at engine start**.
- Unresolved for about 8 years.
- Appears with **both the old (automatic) and the new (manual) ECU**, and already appeared when the car was still automatic.
- No other fault is present, and the clutch itself is believed to be fine.

The ECU and the manual swap are therefore ruled out.

**How the ECU detects it** (RM684E DI-106…108):
- **Normal clutch current: 0.8–1.0 A.** Coil resistance: 4.2–5.2 Ω at 20 °C (throttle control motor connector, pins 3–4).
- **Sets P1126 if, for 0.8 s:** current ≥ 1.4 A or ≤ 0.4 A.
- **Sets P1126 if, for 1.5 s:** current ≥ 1.0 A or ≤ 0.8 A.
- **When set:** the ECU cuts the throttle motor and clutch. The plate closes on its spring, and only cable limp mode remains until the key is turned off.

**Wiring:**
| What | Where |
|---|---|
| Clutch + | throttle control motor (T1) pin 3, wire R → ECU **E6-20 CL+** |
| Clutch − | T1 pin 4, wire Y → ECU **E6-19 CL−** |
| Motor | T1 pins 2 / 1 → ECU E6-8 M+ / E6-7 M− |
| ETCS supply | battery → **ETCS fuse** (engine room No.1 R/B) → ECU **E2-7 BM** (wire L-W); 9–14 V expected (DI-109/110, P1127) |

**Pin note:** the P1127 drawing on DI-109 labels this pin "E5 7", but the ECU terminal table (DI-23) and the wiring diagram (EWD452E) both give **E2-7**. E5-7 is PRG, the EVAP valve (wire GR). It also shows 9–14 V with the ignition on, so measuring there looks good and proves nothing. Go by the wire colour: L-W on the **E2** plug.

**Most likely cause: supply sag during cranking.** The starter's 100–200 A returns through the engine block and the ground straps. In Toyota cars the ECU grounds are usually on the engine (intake manifold). A tired or corroded ground strap or terminal can then shift the ECU ground up by 1–3 V while cranking. A weak ETCS fuse clip or BM path can do the same on the positive side. Either way the clutch current falls below 0.8 A. If cranking lasts longer than about 1.5 s, the code sets. A quick start doesn't set it, which explains why it only appears sometimes.

**Suspects, in order:**
1. Engine-to-body / battery ground straps and their terminals.
2. The BM path: battery + → ETCS fuse and its clip → E2-7.
3. Cranking duration: long cranking, for example when cold, makes it worse.
4. The clutch harness, or the throttle motor and clutch assembly itself. Less likely: an intermittent contact rarely lasts 0.8–1.5 s.

**Measurements (scope, during cranking):**
| Probe | Shows | OK if |
|---|---|---|
| Battery **negative post** (not body) → **engine block** | ground strap drop | < 0.3–0.5 V |
| Battery **positive post** → **E2-7 (BM)** | BM path drop | < 0.5 V |
| **E2-7 (BM)** → **ECU ground (E1)** | what the ECU really gets | ≥ 9 V |
| **CL+ → CL−** (E6-20 / E6-19) | PWM drive | if duty goes to max and current is still low, the supply is the problem |

**Quick tests:**
- **Booster test:** start several times with a booster or charger connected. If P1126 never appears, the cause is voltage sag.
- **Cranking time:** check whether the code correlates with longer cranking.
- **T1 connector:** unplug it and inspect pins 3–4 for corrosion or spread terminals.

**Manual's confirmation test (step 4):**
1. Clear the DTC.
2. Ignition ON, then start the engine.
3. Ignition OFF, wait 3 s, ignition ON.

If the code returns with good supply and wiring, the manual says to replace the throttle control motor (with clutch); otherwise the ECU.

**Likely fix if confirmed:** clean or replace the ground straps (engine–body and battery–body), add an extra engine-to-battery-negative strap, and clean the ETCS fuse clip.

## 3. Connector part numbers (harness side, EWD452E connector list)

These are housing part numbers only. Terminals are not listed; identify them on the plug.

| Code | Part | Toyota P/N |
|---|---|---|
| T1 | Throttle control motor + magnetic clutch (clutch on pins 3–4) | 90980-10942 |
| T2 | Throttle position sensor (TPS) | 90980-10711 |
| A9 | Accelerator position sensor, 1G-FE | 90980-10711 |
| A9 | Accelerator position sensor, 2JZ-GE | 90980-11150 |
| E2 | Engine ECU (same for A/T and M/T) | 90980-11638 |
| E3 | Engine ECU (same for A/T and M/T) | 90980-11637 |
| E4 | Engine and ECT ECU (A/T only) | 90980-11586 |
| E5 | Engine ECU (same for A/T and M/T) | 90980-11476 |
| E6 | Engine ECU (same for A/T and M/T); CL+/CL− here | 90980-11421 |
| F3 / F4 | Front fog light LH / RH (pre-facelift) | 90980-11096 |
| H6 / H8 | Headlight LH / RH low beam (same plug as the fog lights) | 90980-11096 |

Check the physical plug before ordering.

## Sources
- RM684E: DI-103 (P1125, throttle motor/clutch wiring), DI-106…108 (P1126), DI-109…110 (P1127, BM/ETCS fuse). Mirrored in `Engine Diagnostic Procedures/` of the dossier repo.
- EWD452E connector part-number list: `z_web/l_partno.pdf` in the dossier repo.
- P1120/P1121 thresholds and the pedal-remap discussion: dossier `README.md` §5–§7.
