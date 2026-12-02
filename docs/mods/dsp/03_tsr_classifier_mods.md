# 03 — TSR osztályozó és post-processing módosítások (index)

A korábbi üres váz helyett a tartalom három fájlban van (statikus RE, nincs flash):

| Fájl | Tartalom |
|---|---|
| [03a_tsr_country_profile.md](03a_tsr_country_profile.md) | Országprofil (Magyarország, idx 98, ISO 348), engedélyezett osztályok, települések (StVO 310/311) hiánya |
| [03b_tsr_cheap_tweaks.md](03b_tsr_cheap_tweaks.md) | Olcsó módosítások: Rec 13 host-kalibráció (R1–R3) és DSP-konstansok (D1–D5); **hibajegyzék a fájl elején** |
| [03c_tsr_new_class.md](03c_tsr_new_class.md) | Új osztály (pl. település-tábla) hozzáadása, 4–8 hét |

Kapcsolódó buildek és ellenőrzés: `mods_build/lane1_host_cal`, `lane2_dsp_patches`, `lane3_dsp_plausibility`, `mods_build/REVIEW_lanes_1_3.md`.
