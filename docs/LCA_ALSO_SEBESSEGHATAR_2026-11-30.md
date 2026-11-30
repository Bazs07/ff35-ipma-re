# LCA alsó sebességhatár — mit mutatnak a menetlogok (2026-11-30)

Passzív elemzés a meglévő HS-logokon. Semmi nem lett flashelve, a buszra semmi nem ment ki.

Jelölés: **[B]** mért vagy statikusan igazolt, **[V]** valószínű, **[H]** nyitott.

## Röviden

- Az LCA **újraélesedését** ezen az autón a **PSCM ~40 km/h-s belépési kapuja** korlátozza, nem az IPMA. [B]
- Ha a sávtartás már aktív, a PSCM 40 km/h alatt is **megtartja** az elérhetőséget. Ilyenkor nem a sebesség, hanem az IPMA kilépése ejti. A mért legalacsonyabb ilyen pont 23,4 km/h. [B]
- Az autón lévő IPMA-kalibráció a viselkedés alapján **nem a gyári**: az LCA ~30 km/h-ig megmarad, a gyári kapu ~75 km/h-nál ejtené. Hogy melyik VBF van fent, **nem bizonyított**. [V]
- Az aktív kalibrációs rekord az As-Built alapján a **Rec 5** (`0x2090`). [B]

## Adatforrás és jelek

- Logok: `CAN logs/Can_bus_logger_*` (2026-11-27 és 2026-11-29), HS-busz.
- Jármű-sebesség: HS `0x130` b6:7 `& 0x7FFF`, 0,01 km/h/bit.
  - A PSCM a `0x1E0` b4:5-öt (`Veh_V_ActlBrk`) veszi. Ez a `0x130`-cal r = 1,0000, arány 1:1. [B]
- PSCM elérhetőség: HS `0x140` b7[3:2] = `LaActAvail_D_Actl` (3 = elérhető, 1 = nem). [B, CV6T-14C217-AR]
- IPMA kérés/állapot: HS `0x0A5` b3[6:4] = `LkaActvStats_D_Req` (6 = LCA folyamatban, 7 = mindkét oldal elnyomva). [B]
- Szkriptek: `CAN logs/elemzes_szkriptek/23_lca_pscm_elerhetoseg.py`, `23b_lca_pscm_atmenetek.py`, `23c_pscm_sebessegforras.py` (futtatás: `python -I -B`).

## 1. A PSCM belépési kapuja ~40 km/h [B]

| Átmenet | Esetek | Sebesség |
|---|---:|---|
| `LaActAvail` 1→3 (bekapcsol) | 190 | mind 39,7–40,0 km/h, **egyszer sem 40 alatt** |
| `LaActAvail` 3→1 (kikapcsol) | 191 | túlnyomórészt 39,4–39,9 km/h |

Gyorsításkor 40 km/h alatt a PSCM soha nem jelez `3`-at. Állóhelyzetből vagy 40 alatti haladásból tehát a sávtartás nem élesedik.

## 2. Aktív sávtartás közben a PSCM tart [B]

A 191 kikapcsolásból négy történt 40 km/h alatt. Mind a négy az IPMA állapotváltása után jött, rövid késéssel:

| Sebesség | IPMA-állapot a leesésnél | Idő az IPMA utolsó váltása óta |
|---:|---:|---:|
| 23,4 km/h | 7 | 836 ms |
| 25,6 km/h | 7 | 947 ms |
| 28,6 km/h | 7 | 391 ms |
| 32,5 km/h | 5 | 507 ms |

Az IPMA oldaláról nézve: a 6-os állapotból (LCA) a 7-be 29,9 / 30,0 / 30,1 km/h-n lépett ki. A PSCM ekkor még `3`-at jelzett, 8–11 s óta változatlanul.

**Következtetés:** a PSCM kapuja belépési jellegű. Ha a sávtartás aktív, a PSCM 40 km/h alatt is megtartja az elérhetőséget, és az IPMA kilépése után kb. 0,4–0,9 s-mal ejti.

**Amit ez nem bizonyít [H]:**
- 23,4 km/h alatt nincs mérés. Hogy a PSCM-nek van-e saját alsó tartási határa, nem ismert.
- A PSCM-oldali kódot ehhez nem követtük vissza.

## 3. Az autón lévő IPMA-kalibráció [V]

- A gyári F1FT LCA-kapu `+0x598` = 80,0 km/h, sáv `+0x5A8` = 5,0 km/h, vagyis a leesés ~75 km/h-nál lenne.
- A logban az LCA ~30 km/h-ig megmarad. Ez egy lejjebb húzott LCA-kapuval egyezik (pl. 35 km/h belépés és 5 km/h-s sáv).
- A cikkszám módosított kalibrációnál is `F1FT-14F398-AG` marad, ezért a felrakott VBF a cikkszámból nem azonosítható.
- Azonosítás: UDS `FD22` (AG/cal/BE CRC-ujjlenyomat) kiolvasása és összevetése a jelölt VBF-ekkel.

## 4. Aktív rekord [B]

Az As-Built (`DE00 = 06 01 01 02 01 12`, `DE02[13] = 0`) a `0x0F` variánssorra, azon át a **Rec 5**-re (cal `0x2090`) vezet. Részletek: a `0xB5AD8` és a `0xAD1B4` nyomkövetése. A Rec 2 a Kuga-kulcscsaládhoz tartozik, nem ehhez az autóhoz.

## Gyakorlati következmény

- IPMA-kalibrációval az LCA **belépése** ezen az autón legfeljebb ~40 km/h-ig vihető le. Ez alatt a PSCM kapuja dönt.
- Az aktív LCA lassításkor 40 km/h alatt is megmarad, a mért adatok szerint 23,4 km/h-ig. Kilépéskor az IPMA saját kilépési kapuja számít.
- Alacsony sebességen további korlátok is vannak:
  - az LKA erősítési görbéjének tengelye 25 km/h-nál kezdődik;
  - a kamera szögreferenciája ±5,87°-on telítődik, és szűk ívben ez hamar elfogy.

## Biztonság

A kormányzást érintő beavatkozás olyan sebességtartományba kerül, amelyre a gyár nem hangolta. Bármilyen kalibrációs változtatás előtt el kell menteni a gyári kalibrációt. A próba csak zárt területen, élő CAN-figyeléssel és azonnali kézi felülbírálással végezhető.
