# Lane 3 — DSP TSR plauzibilitási szűrő (TPF) — README

**Státusz: OK (offline kész, verifikált). Autóra NEM került, semmi nincs flashelve.**
Tervezés, szabályok, indoklás: [DESIGN.md](DESIGN.md).

## 1. Mi ez

Egy kis C64x+ kódréteg az IPMA DSP (`F1FT-14F397-BE`) szabad code cave-jében (`0x81300000`), amely a TSR eredménytáblát a host felé küldés előtt átszűri:

- **R1** — alacsony korlát (5–40 km/h) eldobása, ha a saját sebesség ehhez képest valószínűtlenül nagy (`v > 2·L + 50 km/h`) — tipikusan lehajtó/pihenő/szervizút táblája autópálya-tempónál, vagy zajból kreált kis érték.
- **R2** — aszimmetrikus stabilitási kapu: korlátozó jelzés (alacsonyabb/egyenlő korlát, előzni tilos) 2, megengedő (magasabb korlát, bármely „vége” tábla) 3 egymást követő azonos osztályú észlelés után megy át ugyanazon a tracken.

Csak eldobni/késleltetni tud, sosem hoz létre vagy módosít táblát; érvénytelen kontextusnál fail-open. Önmagában (stock küszöbökkel) kis hatású; a **küszöb-lazító lane-ek kiegészítőjeként** van értelme.

## 2. Fájlok

| Fájl | Tartalom |
|---|---|
| `DESIGN.md` | szabály-értékelés, do-no-harm, hook, büdzsé, ellenőrzési mátrix |
| `src/tpf_core.h` | platformfüggetlen szűrőmag (DSP és host is ezt fordítja) |
| `src/tpf_dsp.c`, `src/tpf_dsp.cmd` | cave belépési pont + linker (`0x81300000`) |
| `host/tpf_host_shim.c` | host DLL a bit-egzakt összevetéshez |
| `model/tpf_model.py` | Python referencia-modell (normatív) |
| `model/c64sim.py` | C64x+ ciklus-szintű interpreter (a TI `dis6x` listán fut) |
| `model/run_tests.py` | 3-utas teszt: modell ↔ host-C ↔ szimulált DSP bináris |
| `model/mutation_check.py` | mutációs teszt (a tesztek érzékenységének bizonyítása) |
| `build.py` | teljes build + reseal + verifikáció egy paranccsal |
| `out/F1FT-14F397-BE_TPF_LANE3.VBF` | **a kész DSP VBF** (önálló, más lane patchei nélkül) |
| `out/tpf_cave_0x81300000.bin` | a cave kép (3136 B) |
| `out/hook_patch_words.txt` | a 3 hook-szó `--patch-word` formában |
| `logs/build_log.txt` | a teljes verifikációs napló |
| `logs/builder_{selftest,build,verify,dis6x}.txt` | a repo builder kimenetei (6 integritási réteg, dis6x) |
| `logs/test_report.txt`, `logs/mutation_report.txt` | teszt- és mutációs riport |
| `logs/vectors.jsonl` | determinisztikus tesztvektorok (bemenet, elvárt kimenet, állapot, telemetria képkockánként) |

Reprodukálás (Windows, TI CGT 8.3.12 a `D:\tools_dl\...` alatt, MinGW gcc, Python 3.13):

```
python -B build.py
```

## 3. Eredmények (a `logs/build_log.txt`-ből)

| Ellenőrzés | Eredmény |
|---|---|
| Stock VBF SHA-256 | `fb592c08…5f777` — egyezik |
| cl6x figyelmeztetés / RTS / B14 / SPLOOP / DINT/RINT / MVC | nincs (a várt „entry-point” megjegyzésen kívül) |
| ELF szekciók | 3 db, mind read-only PROGBITS a cave-ben (`0x81300000..0x81300C3F`) |
| Hook-szavak | stock szavak egyeznek, visszakódolva `0x811BDCC0`; új szavak → `0x81300000`, p-bit megtartva |
| Builder `selftest` | PASS (stock round-trip bájt-azonos) |
| **6 integritási réteg** (builder `verify`) | VBF `file_checksum` `0x5E1B9B85` · blokk-0 CRC16 `0xC04D` (blokk 1/2 `0xDB8E` érintetlen) · `crc_comp` `0xC96BC90C` · `crc_uncomp` `0x85405ED9` · BootNfo CRC32 `0x99038016` · boot-tábla 24 szekció, terminátor `@0x2250D4` pontos — mind MATCH |
| `dis6x` visszaolvasás | mindhárom helyen `CALLP.S2 0x81300000,B3` |
| **Független diff** (saját VBF/zlib/boot-tábla parser) | header (file_checksum nélkül), blokk 1/2, blokk-0 farok (BootNfo CRC nélkül), entry: azonos; a 21 stock szekcióban **pontosan 3 szó** különbözik (a hook-szavak); +3 szekció, mind a cave-ben és bájtra = ELF |
| 3-utas bit-egyezés | 6169 képkocka, tábla + állapot + telemetria, PASS |
| Mutációs teszt | 6/6 mutáns elkapva, alapeset tiszta |
| Kimeneti VBF | 1 537 280 B, SHA-256 `5783c8bd5b031aea32f785437dfa1cec6409bdee782e0531af4e9ad54f1a3296` |
| UDS `22 FD 22` 2. szó flash után | **`0xC96BC90C`** (stock `0xA6A09E1D`) |

## 4. Mit NEM lehetett offline tesztelni

1. **Valódi hardveres futás**: cache-viselkedés (a szimulátorban nincs cache; a telemetriát a kód `BCACHE_wbInv`-vel írja vissza, a többi puffert csak a DSP olvassa), valódi ciklusidő, megszakítás/task-preempció. A szimulátor a TI `dis6x` dekódolását használja, a végrehajtási szemantikát (késleltetési slotok, párhuzamos csomagok, egymásba ágyazott ágak) én implementáltam; a mutációs teszt mutatja, hogy a betöltési és elágazási késleltetés eltérését észreveszi, de a szimulátor nem TI-hitelesített.
2. **A stock környezet futásidejű feltételezései**: hogy `0x80C80000..0x80C80A00` futás közben tényleg szabad (statikusan 0 hivatkozás, 0 szekció — de dinamikus allokációt csak élő RAM-dump zárhat ki); hogy a három publikálási út sorosított (a stock ugyanazt az egy táblát használja mindháromnál, ebből következtetek rá); a host-oldali egység a `0x2008` `[26]` szóban (a DSP oldalon m/s, `[-27.7, 83.3]` ellenőrzés és ×3.6 bizonyítja).
3. **A szabályok valós haszna**: hány hamis/hiányzó/késő táblát javít vagy ront valódi úton — csak autós méréssel (§6).
4. **A host tracker reakciója** a ritkább/később érkező rekordokra (`0x96310` nincs dekódolva) — a host logikája változatlan, de a bemenete változik.
5. **Indulás utáni viselkedés**: a DDR boot utáni tartalma — a kód magic+~magic alapján inicializál, a szemét-tesztek (`init_random_garbage_state`, `init_valid_magic_corrupt_body`) offline lefutottak.

## 5. Kockázatok

| Kockázat | Súlyosság | Kezelés |
|---|---|---|
| Boot / DSP stabilitás (új kód a publikálási úton) | közepes | 16 B többlet-stack, nincs megszakítás-tiltás, nincs RTS, minden stock regiszter-szerződés szimulátorban ellenőrizve (callee-saved, SP, egyszeri publisher-hívás ugyanazzal a B4/A6-tal). Első lépés a boot-ellenőrzés (§6/1). |
| Valódi tábla elejtése R1 miatt | alacsony | csak `L ≤ 40` és `v > 2L+50`; ilyenkor a host az előző értéket mutatja |
| Késés R2 miatt | alacsony | 1–2 hívás (~66–130 ms @15 Hz) |
| Rövid ideig látható valódi tábla elvész R2 miatt (≤ 2–3 képkocka) | alacsony–közepes | nagy sebességnél / takarásnál előfordulhat; emelő iránynál a host a korábbi, alacsonyabb értéket tartja (biztonságos irány) |
| Hibás v_ego (egység/érvényesség) | alacsony | valid-szó + előjel/NaN/tartomány ellenőrzés; telemetriában mérendő (`v_bits`) |
| RAM-ütközés más lane-nel / jövőbeli patch-csel | alacsony | cave `0x81300000`, RAM `0x80C80000`, egyik sem azonos a T30/T33 (`0x81221200`, `0x80A70000`) tartományaival; kombináláskor egy builder-hívásban kell összerakni |
| Ugyanazt a 3 hívási helyet más lane is hookolja | — | ütközés; ilyenkor láncolni kell (egyik hook hívja a másikat), nem lehet mindkét VBF-et külön flashelni |

## 6. Autós mérési terv (csak a tulajdonos döntése után, a saját autón)

1. **Boot-ellenőrzés:** flash után UDS `22 FD 22` → 2. szó = `0xC96BC90C`. TSR státusz HS `0x1B5` sig 106 (`b2[2:0]`) = 1/2 (nem 0/4); nincs `0x810`/`0x80E` DSP-hiba és nincs új U3000 DTC.
2. **Telemetria (`0x80C80800`, 64 B)** a FRAMEGRABBER AG-moddal (UDS `0x35` DFI `0x02` tetszőleges DSP-cím, `tools/client/ipma_frame_grabber.py upload_memory`, ugyanúgy, mint a `read_t30_smoke` a `0x80A70000`-ról; a szóvégrend a T30 dekóderéhez hasonlóan ellenőrizendő). Mezők: `+0x00 "TPF1"`, `+0x04 calls` (→ hívási frekvencia, várhatóan ~15 Hz), `+0x08/0x0C` be/ki rekordok, `+0x10 drop_r1`, `+0x14 drop_r2`, `+0x18 failopen` (0 kell legyen), `+0x1C last_limit`, `+0x20 v_bits` (×3.6 = km/h, vesd össze a kilométeróraval), `+0x24 v_valid`, `+0x34 unconfirmed` (a nem megerősített rekordok aránya), `+0x3C ts`.
3. **A/B útvonal:** ugyanaz az útvonal stock és mod képpel (és a küszöb-lazító lane-nel/nélküle), HS `0x1B5` `b6/b7` (kijelzett érték + lifecycle) logolása CAN-loggerrel, kézi „igazság” jegyzettel. Mérőszámok: hamis kijelzés/óra, kihagyott tábla, késés (első megjelenés a tábla elhaladásához képest).
4. **Célzott helyzetek:** autópálya lehajtó melletti 40/30/60 táblák 110–130 km/h-val; falu-bejárat 90→50/30; útépítési lépcső 130→…→40; „minden tilalom vége” tábla; VMS kapuk (LED variánsok `…6/…1`); dugó autópályán (alacsony v, R1 inaktív).
5. **Opcionális:** host-oldali `0x82D3A8` (DSP rekordok másolata az M32R-en) XCP-vel, a DSP→host rekordszám összevetésére.

## 7. Rollback

Stock `firmware/stock/F1FT-14F397-BE.VBF` (SHA-256 `fb592c083fdb396880116f612ef0faa694c249f9de545646313283697475f777`) visszaírása. A mod csak a BE (DSP) képet érinti; az AG (M32R) és a kalibráció (`F1FT-14F398-AG`) változatlan, így ezekhez nem kell nyúlni. Visszaállás után UDS `22 FD 22` 2. szó = `0xA6A09E1D`.
