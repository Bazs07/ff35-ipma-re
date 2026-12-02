# LKA/LDW "Lane Keeping Sensitivity" menü — end-to-end statikus RE (Ford Focus Mk3.5, IPMA CSF2F0)

**Cél:** a műszerfal "Lane Keeping Sensitivity" menüpontja mit változtat ténylegesen az IPMA kamera-modulban (M32R host, `F1FT-14F397-AG`, kalibráció `F1FT-14F398-AG`, aktív rekord **Rec 5** @ `0x00904090`). Csak statikus analízis, nincs flash.

**Jelölések:** `[VERIFIED]` = közvetlenül bizonyított (listing / nyers bájt / COM tábla); `[HYPOTHESIS]` = erős, de közvetett következtetés. M32R bitjelölés: a listában `btst #n` big-endian (`#0=0x80`…`#7=0x01`); itt LSB-0 jelölést használok és zárójelben a maszkot. Források: [PSMC/analysis/ipma_fl_m32r.lst](/d/FF3.5%20firmware%20mods/_github_staging/PSMC/analysis/ipma_fl_m32r.lst), [docs/re/m32r_lka_lca_ldw_vdy.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/m32r_lka_lca_ldw_vdy.md), [docs/re/m32r_uds_did_dtc_can.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/m32r_uds_did_dtc_can.md), [docs/re/cal_100pct_field_map.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md), [CAN logs DBC-k](/d/FF3.5%20firmware%20mods/CAN%20logs/FF35_C1MCA_MS.dbc).

---

## 1. Melyik 0x0C8 jel a szenzitivitás? (CAN RX → RAM → profilválasztás)

**A jel: CAN `0x0C8` (HS-CAN, DLC 8, Vector COM RX PDU 7), `sig30` = 4. bájt (b4) 4–5. bitje, 2 bit, DBC start bit 36** (`36|2@0+`, nyers = `(b4>>4)&3`). [VERIFIED] a COM szignáltáblából (`0xD521A` sor: `0x0C8 | 7 | 30 | b4[4] | 2 | … | callback 0x000223E4`, lásd [m32r_uds_did_dtc_can.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/m32r_uds_did_dtc_can.md) §6.3). Ez az egyetlen 2 bites, többértékű mező a 4. bájt kapcsolómezőjében (sig26–29 = b4[0..3] 1 bit, sig31 = b4[6], sig32 = b4[7]); a `sig10` (b1[3..6], 4 bit) **nem** megy be az LKA pipeline-ba [VERIFIED: 0x00044388 nem olvassa].

Értékkódolás: a `COM_RXcb_0x0C8_sig30` (`0x000223E4`) a `Com_ReceiveSignal`-től (0x00029DCC) kapott nyers 2 bitet normalizálja: **raw 0 → 2**, raw >3 → 2, egyébként átengedi (0x00022410–0x0002245C) [VERIFIED]. A normalizált érték a settings struktúra `0x82CED0+0x20` érték-slotjába, flag `+0x24`-be kerül (0x00022418/0x00022468), majd `0x000B1114` írja vissza [VERIFIED].

Teljes lánc (minden lépés [VERIFIED] a listingből):

```
HS-CAN 0x0C8 b4[4:5] (sig30, start bit 36, raw 0..3, 0→2)
  → COM_RXcb 0x000223E4 → settings struct 0x82CED0+0x20 (flag +0x24)
  → LKA input adapter 0x00044388: 0x82CED0 másolat sp+0x90-be (0x0004467C),
    sig30 érték+flag beolvasása 0x000446DC–0x0004473C → 0x8099C2 (in+0x46) bitjeibe csomagolva
  → 0x0004A098 (stage 1 része): 0x8099C2 → permutált bájt → mid+0x7B (0x0004A4E0/0x0004A538)
  → 0x0004A134: NVM blokk 0x115 (0x809B40[0]/[1]) frissítése + mentés 0x00049B04/0x8A1DC (0x0004A178–0x0004A194)
  → stage 1 (0x0004A370): NVM → mid+0x7E (0x0004A4BC/0x0004A49C) → mid+0x7C (0x0004A4D0)
    → mid+0x78 = 0x809A4C összeállítása 0x0004A5B8–0x0004A650
  → Stage 4 (0x00047780): lr = 2·bit5 + bit3 of 0x809A4C  (0x0004778C–0x000477B0)
    → LDW profil = 0x80478C + lr·20 (belső LUT), 0x8047DC + lr·20 (külső LUT),
      skálárok 0x80482C…0x80485C + 2·lr, reset 0x804864 + lr·20, 0x8048B4/0x80471C + 4·lr
  → Stage 7 (0x000478AC): lr_lka = bit3 of 0x809A4C → LKA set0/set1 (0x8048DC + lr·20)
```

A pontos bitpermutáció a `0x8099C2` → `0x0004A098` → NVM maszkokon keresztül kalibrációfüggő lehet [HYPOTHESIS az utolsó bit-hozzárendelésre; a jelszintű megfelelés (sig30 = a szenzitivitás) VERIFIED]. Élő méréssel egyértelműsíthető: lásd §6.

## 2. Menüérték → profil index; mi választja a többi profilt?

- A 4 LDW profil közül **kizárólag a 2 bites szenzitivitás mező választ** (stage 4, `0x00047780`, lr ∈ 0..3). Sebességfüggés nincs a profilválasztásban — a sebességkapuk (61..191 km/h LDW, 61..172 km/h LKA, hiszterézis 5/3 km/h) közösek (Rec 5 SB2/SB3, `0x46CE8`/`0x46538`) [VERIFIED].
- Az **LKA beavatkozás** trigger-határa (stage 7, `0x000478AC`) 1 bittel vált két LKA készlet között (set0/set1), ugyanez a bit választja a cél-margó LUT-ot is (`0x00049320` → `0x804988 + lr·20`). [VERIFIED a kód; de lásd §3: stock Rec 5-ben a két LKA készlet bájtra azonos.]
- Alert/Aid mód (LkaMode) a kapcsolóbájt többi bitjéből jön (0x8099C2 bits[6:4] csoport + stage 8 FSM `0x000484FC`, pl. `0x00049488`/`0x00049544`/`0x00049670` olvassák ugyanezt a bájtot) [VERIFIED a beolvasás, HYPOTHESIS a pontos bit↔mód megfelelés].
- A `sig30` nyers értékhez tartozó menücímkék élő log alapján: MS-CAN `0x255` (IPC_LkaStatusMs) `LkaSens` = b7.2, **0 = High, 1 = Low** [VERIFIED DBC + élő log jelölés, `CAN logs/FF35_C1MCA_MS.dbc` BO_ 597 + `DBC_JELTERKEP.html`]. A BCM ezt gatewayeli HS `0x0C8` b4-be (sig26..32). Feltételezhető megfelelés [HYPOTHESIS]: Low → set0/set1 (későbbi figyelmeztetés), High → set2/set3 (korábbi) — a profilértékek alapján lásd §3; pontos raw érték ↔ menü hozzárendelés élő CAN logból dönthető el (§6).

## 3. A 4 LDW profil értékei stock Rec 5-ben (0x00904090) és fizikai jelentésük

Forrás: közvetlen dekódolás a [firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin) Rec 5 (file offset 0x2090) bájtjaiból, mezőtérkép: [cal_100pct_field_map.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md) §4. Minden érték [VERIFIED].

Profilbázisok (rec+offset): **set0 @ 0x0BC, set1 @ 0x158, set2 @ 0x1FC, set3 @ 0x298** (0x9C bájt/profil; a set1 és set2 között 0x1F4 = figyelmeztetés max idő 3.9 s, 0x1F8 = újraélesedés 0.1 s). Közös mezők (mind a 4 profilban azonos Rec 5-ben): LUT X (sávszélesség) [2.6, 2.8, 3.0, 3.2, 3.4] m; `tlc_thresh` = **0.35 s**; `lat_vel_min` = **0.35 m/s**; param2 = −0.06; param3 = 0.15 m; param4/5/6 = 0.10/0.10/0.10 m; reset LUT Y (visszatérés hiszterézis) [0.2, 0.3, 0.4, 0.45, 0.5] m; reset margin 0.10 m; reset timeout 120 s.

| Mező (rec+set-alap+off) | set0 | set1 | set2 | set3 |
|---|---|---|---|---|
| inner LUT Y (belső trigger-határ, m, sávszélesség→oldaleltolás) | [-0.15, -0.10, 0.00, +0.04, +0.08] | [-0.15, -0.10, 0.00, +0.04, +0.08] | **[-0.5, -0.5, -0.5, -0.5, -0.5]** | **[-0.5 ×5]** |
| outer LUT Y (külső határ, m) | **-0.35** | **-0.30** | **-0.60** | **-0.60** |
| tlc / lat_vel / param2..6 / reset | azonos (lásd fent) | azonos | azonos | azonos |

- Fizikai jelentés [VERIFIED kód + HYPOTHESIS szemantika]: a stage 4 kernel (`0x000479BC`, LUT-interpoláció `0x0004B4BC`) a belső/külső LUT-hoz hasonlítja az előrejelzett sávon belüli pozíciót (DLC — distance to line crossing), a `tlc_thresh`-sel (TLC — time to line crossing, 0.35 s) debounce-ol; a stage 6 (`0x0004A94C`) ez alapján adja a figyelmeztetést (rezgés + ikon, max 3.9 s, újraélesedés 0.1 s után). Minél negatívabb az inner/outer Y, annál **korábban** (messzebb a vonaltól) kapcsol a figyelmeztetés → **set2/set3 = "High" (érzékenyebb), set0/set1 = "Low/Normal" (későbbi)** [HYPOTHESIS a címkékre, VERIFIED az értékekre és az irányra].
- **set2 és set3 stockban bájtra azonos; set0 és set1 csak az outer Y-ban tér el (-0.35 vs -0.30)** → gyakorlatilag 3 megkülönböztethető viselkedés van gyárilag [VERIFIED]. Ugyanez minden Rec 0..12-re igaz (átnézve: set2==set3 mindig).
- **LKA beavatkozás:** stage 7 két készlete (rec+0x374 és +0x410) stock Rec 5-ben **bájtra azonos** (inner Y [0.05, 0.10, 0.20, 0.28, 0.35] m, outer −0.80 m, tlc 0.35 s, param4 1.0 m…), és a cél-margó LUT is két azonos másolat (rec+0x4DC és +0x500: X [2.6..3.4] m → Y [0.25, 0.30, 0.40, 0.48, 0.55] m) [VERIFIED]. Tehát **a menü a beavatkozás kezdetét stock kalibrációval nem változtatja**, csak a figyelmeztetés (LDW) időzítését/határát.
- **Kormánynyomaték/szög nagysága:** a `LaRefAng` szabályozó (0x000048770 → 0x00048E70) kizárólag a közös SB4 erősítésekből számol (K_lat=1.0 rec+0x610, K_head=0.4 rec+0x614, K_curv=0.8 rec+0x620, lookahead T_LA=0.5 s, L_off=50 m, L_min=10 m, L_max=60 m) — **ezekhez a profilok nem nyúlnak hozzá** [VERIFIED]. A szenzitivitás tehát sem a kormányszög-kérést (LaRefAng, HS 0x0A5 sig93), sem a nyomatékot nem módosítja.

## 4. IPC oldal: menü, átvitt jel, perzisztencia

- A Focus IPC (V850, `F1ET-14C026-BBJ`) kódja symbol nélküli dekompilátum ([IPC/decompiled/ipc_v850.c](/d/FF3.5%20firmware%20mods/_github_staging/IPC/decompiled/ipc_v850.c)); a menüpont konkrét kezelője statikusan nem azonosítható egyértelműen [HYPOTHESIS]. A Kuga Mk2.5 IPC képe tömörített/packolt, statikusan nem dekódolható ([Kuga_mk25_IPC/FF3.5_ANALYSIS_root/41_kuga_ipc_blocked.md](/d/FF3.5%20firmware%20mods/_github_staging/Kuga_mk25_IPC/FF3.5_ANALYSIS_root/41_kuga_ipc_blocked.md)).
- A DBC-szintű megfelelés viszont adott és élő loggal igazolt: **MS-CAN `0x255` IPC_LkaStatusMs** (küldő: IPC): `LkaMode` = b7[6:5] (1=Alert, 2=Aid, 3=Alert+Aid), **`LkaSens` = b7.2, 0=High, 1=Low** [VERIFIED: [FF35_C1MCA_MS.dbc](/d/FF3.5%20firmware%20mods/CAN%20logs/FF35_C1MCA_MS.dbc) BO_ 597 + VAL_ táblák, és `DBC_JELTERKEP.html` [V] jelölésekkel]. A BCM ezt HS-CAN `0x0C8` 4. bájtjára (sig26..32, köztük sig30) gatewayeli — az IPMA COM táblája ezt igazolja vissza [VERIFIED].
- **Perzisztencia gyújtásciklusok között:** igen, mindkét oldalon. IPC: a jel-setter réteg (`FUN_ram_0001c1a0`, ipc_v850.c:9660) változáskor NVM dirty-t állít (`FUN_ram_000205c0(2)`), az EEPROM blokk checksummal védett ([IPC_DETAILED.md](/d/FF3.5%20firmware%20mods/_github_staging/IPC/IPC_DETAILED.md) §2.6/§5) [VERIFIED]. IPMA: a beállítást NVM blokk **0x115**-be tükrözi (`0x809B40`, betöltés 0x00049B2C, mentés 0x00049B04/0x8A1DC) és minden ciklusban a friss 0x0C8 értékkel felülírja (0x0004A098/0x0004A134) [VERIFIED]. Az IPC a master (menü), az IPMA csak cache — gyújtás után az IPC újraküldi, így az IPMA NVM csak offline tartalék.

## 5. Mod lehetőségek és kockázatok

1. **Profilok átírása Rec 5-ben** (file offset `0x2090 + mezőoffset`, cím `0x00904090 + offset`): pl. set2/set3 inner Y-ját (-0.5) emelni (kevésbé agresszív "High"), vagy set0/1-et csökkenteni; az egyetlen kihasználható különbség set0 vs set1 outer Y (-0.35/-0.30). Cél: a meglévő menüállásokhoz kívánt viselkedés. [VERIFIED hogy ezek a mezők vezérlik a határt.]
2. **"Extra mód" a 4. profilból:** set3-at átírni egyedi értékekre — ehhez viszont a menünek 4. állás kellene, amihez IPC/BCM oldali változtatás kell (sig30 2 bitjének új értéke); statikusan nem elérhető (lásd §4), élő buszon kell feltérképezni, mely raw érték mit csinál (§6). [HYPOTHESIS]
3. **Kockázatok:** (a) a Rec 5 rekord JAMCRC/CRC újraszámítandó — különben cal-hiba/esemény vagy visszaállás (a kalibrációs blokk ellenőrzése a `0x2000`/rekord CRC logika szerint, lásd [m32r_uds_did_dtc_can.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/m32r_uds_did_dtc_can.md) §NVM/flash cal) [VERIFIED a mechanizmus, HYPOTHESIS a konkrét következmény]; (b) a túl korai LDW figyelmeztetés (nagy negatív inner/outer Y) zavaró lehet, a túl késői biztonsági funkciót ront — a LDW csak figyelmeztet (rezgés/ikon), beavatkozást nem változtat (§3), így a kockázat mérsékelt; (c) garancia/jogi szempont a vezetőtámogató módosításnál; (d) NVM blokk 0x115 értékét (utolsó menüállás) UDS/XCP-vel is lehet írni — ez önmagában is "módosítja" a viselkedést újraindítás nélkül.

## 6. Amit csak élő XCP/CAN mérés dönthet el — pontos recipe

1. **CAN log menüváltás közben:** HS-CAN `0x0C8` teljes b4 bájlja + MS-CAN `0x255` b7 — "Lane Keeping Sensitivity" High↔Low váltásakor. Várható: `LkaSens` (0x255 b7.2) vált 0↔1, és HS 0x0C8 b4[4:5] (sig30, start bit 36) két értéket vesz fel (raw 1/2/3; 0→2 normalizáció). Ebből lesz végleges a menü↔profil hozzárendelés.
2. **XCP olvasás** IPMA-n (lásd [m32r_xcp_meas_debug.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/m32r_xcp_meas_debug.md)): `0x82CED0+0x20` (sig30 tárolt érték), `0x8099C2`, `0x809A4C`, `0x809B40[0..9]` (NVM 0x115 tükör) minden menüállásban → a pontos bitpermutáció a §1 láncban.
3. **Aktív profil azonosítása:** stage 4 után a profil pointerek `0x80478C + lr·20` — XCP-vel `0x809A4C`-ből számolható lr, vagy közvetve MEAS/0x0A5 `LdwActvStats` időzítése különböző szenzitivitásoknál zárt pályán.
4. **LKA beavatkozás ellenőrzése:** ha a cél az LKA trigger módosítása, stockban a két LKA készlet azonos — vagy Rec 5 set1-et (0x410..) kell átírni, vagy a közös margó LUT második másolatát (0x500..) — de a választó bit ugyanaz (0x809A4C bit3), így menüből csak akkor lesz értelme, ha a BCM/IPC tényleg küld külön értéket hozzá (ld. 1. pont).

---

*Készült statikus RE alapján; nem lett fájl módosítva a kutatás során, csak ez a dokumentum jött létre.*
