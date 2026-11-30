# HS 0x298 keret-összeállító lánc és a Tier 0 `0x2548C` hook — verifikált disassembly dokumentáció

**Dátum:** 2026-11-30 (teljes disassembly- és emulátor-verifikált javítás a biztonsági audit után)  
**Forrás:** `_github_staging/PSMC/analysis/ipma_fl_m32r.lst` (`F1FT-14F397-AG`, bázis `0x00010000`), `extracted/F1FT-14F397-AG.block00.0x00010000.bin`, `tools/build_tier0_298_patch.py`, `tools/m32r_emu/`.

> **Biztonsági audit javítások (2026-11-30):** A 2026-11-29-i első vázlat 3 kritikus hibát tartalmazott, amelyeket a jelen dokumentum és a `tools/build_tier0_298_patch.py` 100%-ban kijavított:
> 1. **`[0x0082C900]` (`0x82C8FC + 4`) NEM tracker node pointer**, hanem a `sig 71` (`b4[7]`) validitási flagje (`0 / 1 / 3`). Dereferálása (`ldh @(0x5C, r5)`) `1` vagy `3` esetén páratlan `0x5D`/`0x5F` címre → **M32R Address Error Exception** volt! Ráadásul `node+0x5C` nem függőleges szög (`alpha`), hanem `dy_px` (képkockák közötti függőleges pixel-delta, ld. `0x0007AB20`).
> 2. **`0x008079C4` NEM a `0x298` CAN TX PDU buffer**, hanem a `0x250D0` ideiglenes 4 bájtos `Com_SendSignal` staging word-je. A **valódi 8 bájtos `0x298` TX PDU buffer a `0x00807C44..0x00807C4B`** (`0x807B9C + 0x00A8`, `b2 = 0x00807C46`). A régi stub `b2`-t `0x8079C4+2`-re írta → **SOHA nem jutott ki a CAN buszra**.
> 3. **`[0x0082C8B8]` NEM `aim_mode`**, hanem `AHB_PUB_OUT + 0x2C` (célpont osztály: `0`=C3, `1`=C1, `2`=C2, `3/4`=nincs → `sig 73` → `b6[3:2]`). Továbbá a régi `([0x80C8C0] >> 10) & 0x3F` nappali fényben (`>= 64512` mlux) modulo-64 átcsordult `0`-ba (koromsötétnek jelezve a nappali napsütést!).

---

## 1. A `0x2548C` hook helye és a teljes Vector COM `0x298` TX lánc

A Vector COM konfigurációs struktúrája a ROM-ban a **`0x000D5058`** címen él (RAM pointer: **`[0x00807E74] = 0x000D5058`**):

| COM mező | Cím / érték | Jelentés (disassembly: `0x0002A08C`, `0x0002A120`, `0x00028DF4`) |
|---|---|---|
| `cfg + 0x1A` | `70` (`0x0046`) | Első TX signal ID (összesen 120 jel `0..119`, TX jelek `70..119`) |
| `cfg + 0x30` | **`0x000D521A`** | 10 bájtos signal leíró tábla (`[0]=bitlen, [1]=bitpos, [2..3]=pdu_id, [6..7]=flags`) |
| `cfg + 0xA8` | **`0x000D5C24`** | 6 bájtos TX PDU tábla: **TX PDU 0 (`0x298`)** → `len = 8`, `buf_off = 0x00A8` |
| TX PDU 0 buffer | **`0x00807C44..0x00807C4B`** | `0x00807B9C + 0x00A8` (TX PDU 1 `0x1B5` = `0x807C4C`, TX PDU 2 `0x0A5` = `0x807C54`) |
| `cfg + 0xEC` | `0x000D5CEC` | TX callout index tábla: PDU 0 → `callout_idx = 1` → **`0x000D4F24[1] = 0x00024650`** |
| `cfg + 0xE8` | **`0x000D6050`** | Post-TX update-bit törlő maszk PDU 0-ra: **`FF FF FF E6 BF FF FF FF`** |

**Pontos futásidejű hívási és időzítési lánc (`0x0002A08C` `Com_TriggerTransmit` / `0x00028DF4` `Com_TxTransmit`):**

```
1. r10 = 0x00807B9C + tx_pdu[0].buf_off (0xA8) = 0x00807C44
2. TX callout: 0x00024650(pduId=0, buf=0x00807C44)
     └─ 0x00024654: bl.l 0x000250D0            (HS 0x298 TX builder)
          ├─ 0x000250D0: add3 sp,sp,#0xFF54 ; st r8,@-sp -> st lr,@-sp  (frame = 0xB4 B)
          ├─ 0x000250E0: bl.l 0x000B0314       -> @(0xB0,sp) = [0x82C938] (sys_mode)
          ├─ 0x0002512C: bl.l 0x000AFA4C       -> sp+0x94 = [0x82C8FC], sp+0x98 = [0x82C900] (sig 71 valid 0/1/3)
          ├─ 0x00025170: bl.l 0x000AF9A4       -> sp+0x60..0x93 = memcpy(0x82C88C, 52 B) (AHB_PUB_OUT)
          ├─ 0x00025114..0x00025488: 12× staging a 4 B 0x008079C4-be -> bl.l 0x0002A120 (Com_SendSignal)
          │    └─ 0x000285F8 bit-pack közvetlenül a 0x00807C44..0x00807C4B (b3..b7) bufferbe!
          └─ 0x0002548C: [HOOK] bl.l 0x0001013C (felülírja: `2E EF 28 EF  ld lr,@sp+ -> ld r8,@sp+`)
               └─ Tier 0 stub: írja b0[1:0]:b1 (0x00807C44 RMW) + b2 (0x00807C46), majd
                  lejátssza a 0x2548C..0x25494 epilogue-t -> visszatér 0x00024658-ra (r0=1)
3. 0x0002A0DC..0x0002A0E8: IRQ lock (0x39C40) + memcpy(can_hw_dst, 0x00807C44, 8) (0x39BB8) + IRQ unlock
4. Post-TX (0x00028CF4): PDU &= [0x000D6050] = FF FF FF E6 BF FF FF FF
     -> b0, b1, b2 maszkja 0xFF (100% érintetlen!), csak b3[0,3,4] és b4[6] update bitek törlődnek.
```

**Bizonyított tény:** `0x0002548C` és a CAN hardveres küldés (`memcpy` @ `0x0002A0E4`) között **semmi nem írja felül `0x00807C44`, `0x00807C45`, `0x00807C46`-ot**.

---

## 2. A `0x298` (TX PDU 0) teljes COM signal térképe (`0x000D521A`)

Az összes TX PDU 0-ra (`pdu_id == 0`) map-elt jel közvetlenül a `0x000D521A` ROM táblából dekódolva:

| Byte | RAM cím | Gyári COM jelek (`0x000D521A`) | Update bitek (`0x000D6050`) | Tier 0 hook művelet |
|---|---|---|---|---|
| **`b0`** | **`0x00807C44`** | **NINCS (0 db gyári jel — 100% szabad)** | nincs (`0xFF`) | RMW: `(old & 0xFC) \| ((q >> 8) & 0x03)` (`b0[7:2]` megőrizve) |
| **`b1`** | **`0x00807C45`** | **NINCS (0 db gyári jel — 100% szabad)** | nincs (`0xFF`) | `q & 0xFF` (10 bites `q` alsó 8 bitje) |
| **`b2`** | **`0x00807C46`** | **NINCS (0 db gyári jel — 100% szabad)** | nincs (`0xFF`) | `b2[7:6] = 0`, `b2[5:0] = min(u32[0x80C8C0] >> 10, 63)` |
| `b3` | `0x00807C47` | `sig 72` = `b3[2:1]` (`[0x82CAB8]`) | `b3[0]`(71), `b3[3]`(72), `b3[4]`(80) (`0xE6`) | érintetlen |
| `b4` | `0x00807C48` | `sig 76` = `b4[2]`, `sig 70` = `b4[4:3]` (AHB req), `sig 71` = `b4[7]` (`[0x82C8FC]`, valid `[0x82C900]`) | `b4[6]`(77) (`0xBF`) | érintetlen |
| `b5` | `0x00807C49` | `sig 80` = `b5[0]`, `sig 79` = `b5[2:1]`, `sig 78` = `b5[5:3]`, `sig 81` = `b5[7:6]` (LKA/lane) | nincs (`0xFF`) | érintetlen |
| `b6` | `0x00807C4A` | `sig 74` = `b6[1:0]` (state `[0x82C8B4]`), `sig 73` = `b6[3:2]` (class `[0x82C8B8]`), `sig 77` = `b6[6:5]` | nincs (`0xFF`) | érintetlen |
| `b7` | `0x00807C4B` | `sig 75` = `b7[7:0]` (`round([0x82C8B0] / 2.5f)`, 2,5 m/LSB) | nincs (`0xFF`) | érintetlen |

`sig 73` + `sig 74` együttes kódolása `b6[3:0]`-ban (`0x000253EC..0x0002547C`):
- `state=2, cls=1` (Class 1 előttünk haladó) → `sig74=2, sig73=0` → **`b6[3:0] = 0x02`**
- `state=2, cls=2` (Class 2 szembejövő) → `sig74=2, sig73=1` → **`b6[3:0] = 0x06`**
- `state=1, cls=3` (nincs célpont) → `sig74=1, sig73=2` → **`b6[3:0] = 0x09`**

---

## 3. A függőleges célszög (`alpha` / `q`) disassembly-bizonyított forrása M32R RAM-ban

### Miért volt hibás a régi `[0x82C8FC+4]` / `node+0x5C` / `0x20F14` feltételezés?
- **`0x00020F14`** (`bl.l 0x1F614` @ `0x21054`): `0x1F614` egy biztonságos IEEE-754 `fadd` wrapper (NEM `atan2`!). A `0x20F14` a földsík `(out_X, out_Y)` metszéspontját számolja fix `H = 0.5f` magasságon (`0x6D61C..0x6D628`), és a horizont feletti célpontokat (`y_px < v_horizon + 1`) egyszerűen `1000.0f` méterre szaturálja (`0x6D5D4..0x6D5F8`).
- **`node+0x5C`**: `0x0007AB10..0x0007AB20` a `node+0x5A = dx_px` és `node+0x5C = dy_px` (képkockák közötti pixel-elmozdulás) mezőket írja, NEM szöget.
- **`[0x82C900]` (`0x82C8FC + 4`)**: `0x000AF9CC` a `sig 71` állapot validitási flagjét (`0/1/3`) írja ide; `0x25130` `beqz` vizsgálattal ellenőrzi.

### A VALÓDI, 100%-ban statikus RAM-alapú (0 pointer-dereferencia!) forrás
Az AHB célpont-kiválasztó (**`0x0006DB0C..0x0006E0A0`**) végigjárja a `0x008050A0` láncolt listát, osztályonként kiválasztja a legalacsonyabb képbeli (legközelebbi, max `y_px = ldh @(0x54, node)`) célpontot, és a **`0x0006D4FC`** függvénnyel **3 statikus, 36 bájtos (`0x24`) struktúrába** másolja az adatait:

| Osztály (`AHB_PUB_OUT.class` @ `0x82C8B8` / `sp+0x8C`) | Statikus struktúra címe | `+0x00` (`u32`) | `+0x04` (`s32`) | `+0x08` (`s32`) | `+0x18` (`f32`) |
|---|---|---|---|---|---|
| `cls == 0` (Class 3 egyéb) | **`0x0080CC7C`** | `node_ptr` (`0` ha nincs) | `x_px` (`node+0x52`) | **`y_px` (`0x0080CC84`)** | `dist_out` (`0x0080CC94`) |
| `cls == 1` (Class 1 előttünk) | **`0x0080CC58`** | `node_ptr` (`0` ha nincs) | `x_px` (`node+0x52`) | **`y_px` (`0x0080CC60`)** | `dist_out` (`0x0080CC70`) |
| `cls == 2` (Class 2 szembejövő) | **`0x0080CC34`** | `node_ptr` (`0` ha nincs) | `x_px` (`node+0x52`) | **`y_px` (`0x0080CC3C`)** | `dist_out` (`0x0080CC4C`) |

- A `0x0006DF40..0x0006DFF0` pontosan ugyanezt a 3 struktúrát olvassa `[0x80C88C]` (`cls = 0, 1, 2`) alapján a publikált távolsághoz (`0x80C884` → `0x82C8B0`).
- Zárt címképlet `cls < 3` (unsigned) esetén: **`struct_addr = 0x0080CC7C - cls * 36`**.
- `node_ptr` (`[struct+0x00]`) **csak `!= 0` vizsgálatra szolgál, SOHA nem dereferáljuk** → lehetetlen a hibás pointer / unaligned Address Error Exception!

### Kalibrált kamera-geometria statikus M32R RAM-ban
- **`[0x0080CDC8]` (`f32`) = `v_horizon`**: A `0x0006BB34..0x0006BB44` (`0x2083C(0x80E268, 5000.0f, 0.0f, 0.0f)`) írja minden kalibráció-init/frissítéskor (`0x6B984`/`0x6B994`). Tartalmazza a kamera pitch/roll/yaw kalibrációt, és ROI-offset nélkül, közvetlenül `node+0x54` (`y_px`) koordinátarendszerében él (igazolva: `0x6DA1C..0x6DA34` és `0x6D5D4..0x6D628`; ROM defaultokkal `v_horizon ≈ 219.94 px`).
- **`[0x0080E398]` (`f32`) = `fy`** (`0x80E268 + 0x130`): Függőleges fókusztávolság pixelben (ROM default `0x000EB860` → `0x206E0`: `fy = 1167.0f`).
- **Képkoordináta előjele:** `y_px` lefelé nő → `y_px > v_horizon` = horizont alatt (`alpha < 0`, `q < 512`), `y_px < v_horizon` = horizont felett / dombtetőn (`alpha > 0`, `q > 512`). Működik dombtetőn is, ahol a gyári földsík-távolságbecslés (`0x6D5E8`) `1000 m`-re szaturál!

### Pontos M32192 hardveres FPU képlet
$$\alpha_{\text{deg}} \approx \frac{v_{\text{horizon}} - y_{\text{px}}}{f_y} \cdot \frac{180}{\pi} \qquad (\text{hiba } < 0{,}013^\circ \text{ a teljes } \pm 5^\circ \text{ tartományon})$$
$$q = \mathrm{clamp}\!\left(\mathrm{trunc}\!\left(\frac{v_{\text{horizon}} - y_{\text{px}}}{f_y} \cdot 5729{,}578125 + 512{,}5\right),\; 1,\; 1022\right)$$

- Konstansok: `5729.578125f = 0x45B30CA0` (`18000 / pi`), `512.5f = 0x44002000`.
- **Kritikus HCM interakció (`HCM/FL_HCM/patch_smart_lighting.py`):**
  - Ha nincs aktív célpont (`sys_mode != 1` / `valid != 1` / `state != 2` / `cls >= 3` / `node_ptr == 0`) vagy kalibrálatlan/NaN (`fy <= 0` / `v_horizon <= 0`), a stub **`q = 512`** (`0,00°`, **SOHA nem `0`!**) értéket küld, így a HCM Stage 2-ben marad (fut a 1,5 s oncoming hold és a sötét `empty_boost`), és `lux6 == 0` mellett is felismeri a patchelt IPMA-t.
  - Aktív célpont clampje **`[1, 1022]`** (SOHA nem `0`!).

---

## 4. Környezeti fényerő (`[0x0080C8C0]`) és `aim_mode` (`b2[7:6]`)

- **`[0x0080C8C0]`**: A `0x0007FCCC` (LUT @ `0x000E1B70`, 8-frame mozgóátlag) → `0x7F5E8` → `0xB0914` (`0x82CB2C`) → `0x63568` → `0xB09A8` → `0x80C8B8 + 0x08 = 0x0080C8C0` útvonalon íródik.
  - Típus: **`uint32` milliluxban**, tartomány **`0 .. 15 000 000`** (`0 .. 15 000 lux`).
  - Gyári AHB küszöbök (`0x80BCC0+0x08/+0x0C`): `<= 4000` mlux (koromsötét, `lux6 = 0..3`, HCM `< 5` sötét küszöb) és `>= 10000` mlux (közvilágított város, `lux6 >= 9`, HCM `>= 8` városi küszöb).
  - **Szaturált konverzió (`b2[5:0]`):** `lux6 = min(u32[0x0080C8C0] >> 10, 63)` (`cmpui r4, #63` + `bc.s +4 -> ldi8 r4, #63`). Nappali `131 072..15 000 000` mlux esetén stabilan **`63` (`0x3F`)**, nincs modulo-64 átcsordulás.
- **`aim_mode` (`b2[7:6]`):** Az M32R RAM-ban nincs egységes 2 bites Town/Country/Motorway/Weather enum, és a HCM (`patch_smart_lighting.py`) `b2 & 0x3F` maszkkal kizárólag `lux6`-ot használja (`b2[7:6]` figyelmen kívül marad). A stub tisztán **`0`**-n hagyja `b2[7:6]`-ot (`b2 ∈ 0x00..0x3F`).

---

## 5. Végleges M32R stub (`0x0001013C..0x000101FF`, 49 word = 196 bájt)

Generálja: `tools/build_tier0_298_patch.py` → `patches/exe_298_hook_tier0.patch` (200 B összesen: 4 B hook + 196 B stub; 0 bájt átfedés a Frame Grabberrel).

**Hook (`0x0002548C`):** felülírja a gyári `2E EF 28 EF` (`ld lr,@sp+ -> ld r8,@sp+`) szót:
```
0x0002548C:  FE FF AB 2C   bl.l 0x0001013C   ; disp = (0x1013C - 0x2548C) / 4 = -0x54D4
```

**Stub (`0x0001013C..0x000101FF`, 196 / 196 B a `0x10200 BootNfo` előtti `0xFF` régióban; csak `r0..r6` scratch regiszterek, `r8..r13`/`sp` sértetlen):**

| Cím | Word (BE) | Utasítás | Megjegyzés |
|---|---|---|---|
| `0x0001013C` | `60016302` | `ldi8 r0,#1 -> ldi8 r3,#2` | `r0=1`, `r3=2` |
| `0x00010140` | `A1CF00B0` | `ld r1,@(0xB0,sp)` | `sys_mode` (`[0x82C938]`) |
| `0x00010144` | `B1100023` | `bne r1,r0,0x101D0` | `sys_mode != 1` → `fallback` |
| `0x00010148` | `A1CF0090` | `ld r1,@(0x90,sp)` | `AHB_PUB_OUT.valid` (`[0x82C8BC]`) |
| `0x0001014C` | `B1100021` | `bne r1,r0,0x101D0` | `valid != 1` → `fallback` |
| `0x00010150` | `A1CF0088` | `ld r1,@(0x88,sp)` | `AHB_PUB_OUT.state` (`[0x82C8B4]`) |
| `0x00010154` | `B113001F` | `bne r1,r3,0x101D0` | `state != 2` (nincs aktív cél) → `fallback` |
| `0x00010158` | `A1CF008C` | `ld r1,@(0x8C,sp)` | `AHB_PUB_OUT.class` (`[0x82C8B8]`) |
| `0x0001015C` | `80510003` | `cmpui r1,#3` | `C = (cls < 3)` unsigned |
| `0x00010160` | `7D1C6424` | `bnc.s 0x101D0 -> ldi8 r4,#0x24` | `cls >= 3` → `fallback`; különben `r4=36` |
| `0x00010164` | `E580CC7C` | `ld24 r5,#0x80CC7C` | Class 3 statikus struktúra bázis |
| `0x00010168` | `11640521` | `mul r1,r4 -> sub r5,r1` | `r5 = 0x80CC7C - cls*36` (`CC7C`/`CC58`/`CC34`) |
| `0x0001016C` | `24C56200` | `ld r4,@r5 -> ldi8 r2,#0` | `r4 = node_ptr` (NEM dereferáljuk!), `r2 = 0.0f` |
| `0x00010170` | `B0840018` | `beqz r4,0x101D0` | `node_ptr == 0` → `fallback` |
| `0x00010174` | `E380E398` | `ld24 r3,#0x80E398` | `&fy` |
| `0x00010178` | `E680CDC8` | `ld24 r6,#0x80CDC8` | `&v_horizon` |
| `0x0001017C` | `23C326C6` | `ld r3,@r3 -> ld r6,@r6` | `r3 = fy`, `r6 = v_horizon` (`f32`) |
| `0x00010180` | `D30201C0` | `fcmp r1,r3,r2` | quiet `fcmp`: `+1` iff `fy > 0.0f` és nem NaN |
| `0x00010184` | `B1100013` | `bne r1,r0,0x101D0` | `fy <= 0` vagy `NaN` → `fallback` |
| `0x00010188` | `D60201C0` | `fcmp r1,r6,r2` | quiet `fcmp`: `+1` iff `v_horizon > 0.0f` és nem NaN |
| `0x0001018C` | `B1100011` | `bne r1,r0,0x101D0` | `v_horizon <= 0` vagy `NaN` → `fallback` |
| `0x00010190` | `A4C50008` | `ld r4,@(0x08,r5)` | `y_px` (`s32`, statikus struktúrából) |
| `0x00010194` | `D4004400` | `itof r4,r4` | `(f32)y_px` |
| `0x00010198` | `D6040440` | `fsub r4,r6,r4` | `v_horizon - y_px` (`>0` horizont felett) |
| `0x0001019C` | `D4032400` | `fdiv r4,r4,r3` | `alpha_rad = (v_horizon - y_px) / fy` |
| `0x000101A0` | `D1C045B3` | `seth r1,#0x45B3` | `5729.578125f` felső 16 bit |
| `0x000101A4` | `81E10CA0` | `or3 r1,r1,#0x0CA0` | `5729.578125f = 18000 / pi` |
| `0x000101A8` | `D4011400` | `fmul r4,r4,r1` | `alpha_deg * 100.0` |
| `0x000101AC` | `D1C04400` | `seth r1,#0x4400` | `512.5f` felső 16 bit |
| `0x000101B0` | `81E12000` | `or3 r1,r1,#0x2000` | `512.5f` (kerekítés + 512 offset) |
| `0x000101B4` | `D4010400` | `fadd r4,r4,r1` | `alpha_deg * 100.0 + 512.5` |
| `0x000101B8` | `D4004080` | `ftoi r0,r4` | `q = trunc(r4)` (`s32`) |
| `0x000101BC` | `80400001` | `cmpi r0,#1` | `C = (q < 1)` signed |
| `0x000101C0` | `7D016001` | `bnc.s +4 -> ldi8 r0,#1` | alsó clamp: `q = max(q, 1)` (SOHA nem `0`!) |
| `0x000101C4` | `91F003FE` | `ldi16 r1,#1022` | felső határ `1022` |
| `0x000101C8` | `01407D03` | `cmp r1,r0 -> bnc.s 0x101D4` | ha `q <= 1022` → `write_pdu` |
| `0x000101CC` | `10817F02` | `mv r0,r1 -> bra.s 0x101D4` | felső clamp: `q = 1022` → `write_pdu` |
| `0x000101D0` | `90F00200` | `ldi16 r0,#512` | **`fallback:`** `q = 512` (`0,00°`, nem `0`!) |
| `0x000101D4` | `E2807C44` | `ld24 r2,#0x807C44` | **`write_pdu:`** VALÓDI `0x298` TX PDU buffer |
| `0x000101D8` | `E480C8C0` | `ld24 r4,#0x80C8C0` | `ambient_lux` (`u32` millilux) |
| `0x000101DC` | `23B224C4` | `lduh r3,@r2 -> ld r4,@r4` | `r3 = BE16[b0:b1]`, `r4 = mlux` |
| `0x000101E0` | `83C3FC00` | `and3 r3,r3,#0xFC00` | `b0[7:2]` megőrzése |
| `0x000101E4` | `03E0540A` | `or r3,r0 -> srli r4,#10` | `r3 \|= q`, `r4 = mlux >> 10` |
| `0x000101E8` | `23224202` | `sth r3,@r2 -> addi r2,#2` | `b0:b1` írás `0x807C44`-re; `r2 = 0x807C46` (`b2`) |
| `0x000101EC` | `8054003F` | `cmpui r4,#63` | `C = (lux6 < 63)` unsigned |
| `0x000101F0` | `7C01643F` | `bc.s +4 -> ldi8 r4,#63` | unsigned szaturáció `<= 63`; `b2[7:6] = 0` |
| `0x000101F4` | `2EEF28EF` | `ld lr,@sp+ -> ld r8,@sp+` | elmozdított epilogue (`0x2548C`) |
| `0x000101F8` | `8FAF00AC` | `add3 sp,sp,#0xAC` | elmozdított epilogue (`0x25490`) |
| `0x000101FC` | `24021FCE` | `stb r4,@r2 -> jmp lr` | `b2` írás `0x807C46`-ra és visszatérés `0x24658`-ra |

---

## 6. Verifikált VBF kimenetek és emulátor tesztek (`m32r_emu`)

- **`patches/F1FT-14F397-AG_298HOOK_TIER0.VBF`**: 4/4 CRC PASS (`L0=0x19F6336E`, `L1=0x62F23865`, `L2=0x5DC1`, `L3=0x5FE55C2B`).
- **`patches/F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF`**: 4/4 CRC PASS (`L0=0x710EAFE4`, `L1=0x2848F7AB`, `L2=0xE1E3`, `L3=0x30C885BA`), `sim-uds-upload --full-frame` PASS (DRI 16 KB + DSP DDR2 721 920 B).
- **`patches/F1FT-14F397-AG_FRAMEGRABBER.VBF`**: érintetlen, 4/4 CRC PASS (`L0=0x2E3B32C4`, `L1=0x4606AF0F`, `L2=0xEA68`, `L3=0xCF50C9D9`).
- **`cargo test` (`tools/m32r_emu`)**: 26/26 PASS, beleértve:
  - valódi `[0x82C900] = 0, 1, 3` tesztet (0 Address Error Exception),
  - valódi, **unhooked** Vector COM TX lánc tesztet (`0x00024650 -> 0x000250D0 -> 0x0002A120 -> 0x000285F8 -> 0x0001013C`) közvetlenül a `0x00807C44..0x00807C4B` TX PDU bufferen,
  - dombtető (`y_px < v_horizon` → `alpha > 0`), `[1, 1022]` clamp, `q = 512` fallback és `15 000 000` mlux nappali szaturáció teszteket.
