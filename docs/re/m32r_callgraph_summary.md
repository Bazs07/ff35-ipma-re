# M32R host firmware symbol table & call-graph summary — F1FT-14F397-AG

Image: `F1FT-14F397-AG.block00.0x00010000.bin` (937528 B), flash `0x00010000..0x000F4E37` (Renesas M32192, big-endian, Continental CSF2F0 / Focus Mk3.5 IPMA, ECU 0x706, SW 4.93.06).

Generated reproducibly by `python -B tools/re/build_m32r_symbols.py` from `tools/dsp_work/WS5/host.lst` (234,382 words = whole image, addr = 0x10000 + 4*line), the raw `.bin`, `AG_strings.txt` and the VERIFIED anchors in `docs/architecture/*.md`, `docs/m32r/*.md`, `docs/dsp/WS5_m32r_consumers_canny.md`. Companion table: [m32r_symbols.tsv](m32r_symbols.tsv).

Confidence labels: `[VERIFIED]` = byte-exact anchor proven in docs/emulator; `[INFERRED]` = range/heuristic; `AUTO_CLUSTER` = address-cluster inference (hypothesis).

## 1. Flash address map `0x00010000..0x000F4E37`

| range | size | content | label |
|---|---|---|---|
| `0x00010000..0x00010093` | 148 | CPU vector table (23 bra.l slots) (RTOS_OSEK) — reset @0x10000 -> 0xAB750; IRQ slots 0x40..0x7C -> 0xA7620..0xA76D4 | [VERIFIED] |
| `0x00010094..0x0001013B` | 168 | boot parameter table (u16 array) (RTOS_OSEK) — decoded as data words 0x0EE5..0x7729 etc. | [HYPOTHESIS] |
| `0x0001013C..0x000101FF` | 196 | free flash (all 0xFF) - Tier-0 patch cave (FREE) — 196 B; hook stub lives here | [VERIFIED] |
| `0x00010200..0x00010227` | 40 | BootNfo (0x28 B) (BOOT_INFO) — 'BootNfo', 'A.D.C._CRCst', 'APP_release', '#@M32192', 'F1FT14F397AG'; CRC32 @0x10224 = 0x0CBC60C1 | [VERIFIED] |
| `0x000D4F24..0x000D4F2F` | 12 | CAN TX callout index table (VECTOR_CAN_COM) — [1] = 0x00024650 (0x298 TX callout) | [VERIFIED] |
| `0x000D5058..0x000D60FF` | 4264 | Vector CAN COM config struct (VECTOR_CAN_COM) — RAM ptr [0x807E74] = 0xD5058; +0x30 sig tbl 0xD521A, +0xA8 PDU tbl 0xD5C24, +0xEC callout 0xD5CEC, +0xE8 mask 0xD6050 | [VERIFIED] |
| `0x000D521A..0x000D5C23` | 2570 | COM signal descriptor table (70 sigs x 10 B) (VECTOR_CAN_COM) — PDU0 0x298 signal map (sig 70..81) | [VERIFIED] |
| `0x000D5C24..0x000D5CEB` | 200 | TX PDU table (VECTOR_CAN_COM) — PDU0 = 0x298 len 8 buf_off 0xA8 -> 0x807C44 | [VERIFIED] |
| `0x000D5CEC..0x000D604F` | 868 | TX callout index table (VECTOR_CAN_COM)  | [VERIFIED] |
| `0x000D6050..0x000D6057` | 8 | post-TX update-bit mask PDU0 (VECTOR_CAN_COM) — FF FF FF E6 BF FF FF FF | [VERIFIED] |
| `0x000D4574..0x000D46FF` | 396 | DSP provider table (44 entries) (APP_HPI_DSP_BOOT) — idx 0x2B = 0xAD110 NVM cal; 0x3012/0x3010 pull | [VERIFIED] |
| `0x000D9FA8..0x000DA20F` | 616 | UDS service dispatch table (VECTOR_UDS_DCM_DEM_NVM) — 0x35/0x36/0x37 slots @0xD9FFB..0xDA207 | [VERIFIED] |
| `0x000DA238..0x000DA5D7` | 928 | UDS DID table (16 B rows: did,len,mode,access,handler) (VECTOR_UDS_DCM_DEM_NVM) — FD05/FD06/FD07/41BB/FD22 etc. | [VERIFIED] |
| `0x00081100..0x0008158F` | 1168 | MT9V024 shadow-init table (APP_IC_MT9V024) — I2C 0x98/0x99 via 0x4DFB8 | [VERIFIED] |
| `0x000EC40C..0x000F4E17` | 35340 | DSP Stage-1 loader (boots DM6437 image @flash 0x200000) (APP_HPI_DSP_BOOT) — zlib BE image; HPI 0x100000; CRC-32C poly 0x82F63B78 | [VERIFIED] |
| `0x000F4E18..0x000F4E37` | 32 | tail: CRC32C 0x46C3AE4E @0xF4E30 between B0F0FFFF sentinels (INTEGRITY) — checked at runtime by 0x840A4..0x840B4 | [VERIFIED] |
| `0x00010228..0x000EC40B` | 901604 | application code + rodata (see clusters below) | mixed |

Application code+rodata occupies `0x00010228..0x000EC40B` with **3280** detected function entries.

### 1.1 Code-area region map (0x100-byte blocks, merged; kind = dominant content)


Region kind totals: code: 486 regions / 379904 B, const/pointer table: 12 regions / 5632 B, data/const: 509 regions / 544512 B, rodata: strings: 20 regions / 6896 B

| range | size | kind |
|---|---|---|
| `0x00010828..0x00011827` | 4096 | data/const |
| `0x00011B28..0x00012327` | 2048 | data/const |
| `0x00012928..0x00012E27` | 1280 | data/const |
| `0x00012E28..0x00013327` | 1280 | code |
| `0x00013528..0x00013927` | 1024 | data/const |
| `0x00014228..0x00014727` | 1280 | code |
| `0x00015728..0x00016627` | 3840 | code |
| `0x00016628..0x00016C27` | 1536 | data/const |
| `0x00016D28..0x00017827` | 2816 | data/const |
| `0x00018328..0x00018827` | 1280 | data/const |
| `0x0001AE28..0x0001B227` | 1024 | data/const |
| `0x0001B328..0x0001BE27` | 2816 | data/const |
| `0x0001C128..0x0001C527` | 1024 | data/const |
| `0x0001CA28..0x0001CF27` | 1280 | data/const |
| `0x0001D628..0x0001DD27` | 1792 | data/const |
| `0x0001E028..0x0001E527` | 1280 | code |
| `0x0001E728..0x0001EC27` | 1280 | data/const |
| `0x0001ED28..0x0001F227` | 1280 | data/const |
| `0x0001F428..0x0001F827` | 1024 | code |
| `0x0001F828..0x00020627` | 3584 | data/const |
| `0x00020628..0x00020A27` | 1024 | code |
| `0x00021828..0x00022027` | 2048 | code |
| `0x00022128..0x00023427` | 4864 | code |
| `0x00023828..0x00024727` | 3840 | code |
| `0x00024728..0x00024D27` | 1536 | data/const |
| `0x00025428..0x00025D27` | 2304 | code |
| `0x00025E28..0x00026227` | 1024 | code |
| `0x00026828..0x00026E27` | 1536 | data/const |
| `0x00026E28..0x00028127` | 4864 | code |
| `0x00028828..0x00029627` | 3584 | code |
| `0x00029C28..0x0002A127` | 1280 | code |
| `0x0002A528..0x0002AD27` | 2048 | code |
| `0x0002AF28..0x0002B727` | 2048 | code |
| `0x0002B928..0x0002CD27` | 5120 | code |
| `0x0002D028..0x0002DE27` | 3584 | code |
| `0x0002DF28..0x0002E327` | 1024 | code |
| `0x0002EB28..0x0002EF27` | 1024 | code |
| `0x0002EF28..0x0002F327` | 1024 | data/const |
| `0x0002F428..0x0002F927` | 1280 | data/const |
| `0x00030528..0x00031C27` | 5888 | code |
| `0x00032128..0x00032927` | 2048 | code |
| `0x00032C28..0x00033627` | 2560 | code |
| `0x00033728..0x00034E27` | 5888 | code |
| `0x00034F28..0x00035527` | 1536 | code |
| `0x00035C28..0x00036227` | 1536 | code |
| `0x00036828..0x00037127` | 2304 | code |
| `0x00037628..0x00038427` | 3584 | code |
| `0x00038528..0x00038D27` | 2048 | code |
| `0x00038F28..0x00039327` | 1024 | data/const |
| `0x00039328..0x00039D27` | 2560 | code |
| `0x00039D28..0x0003A727` | 2560 | data/const |
| `0x0003B328..0x0003B827` | 1280 | code |
| `0x0003BD28..0x0003C127` | 1024 | code |
| `0x0003C128..0x00041D27` | 23552 | data/const |
| `0x00041E28..0x00042527` | 1792 | data/const |
| `0x00042628..0x00044327` | 7424 | data/const |
| `0x00044428..0x00045227` | 3584 | data/const |
| `0x00045328..0x00045827` | 1280 | data/const |
| `0x00045828..0x00045C27` | 1024 | code |
| `0x00046028..0x00046527` | 1280 | data/const |
| ... | | 269 regions >= 0x400 B listed (of 1027 merged regions) |

### 1.2 Notable rodata strings (from `AG_strings.txt`, file offset + 0x10000, noise-filtered)

- `0x00010200`  `BootNfo`
- `0x0001020F`  `UA.D.C._CRCst`
- `0x00010228`  `CSF2F0`
- `0x00010230`  `APP_release`
- `0x0001025B`  `F1FT14F397AG`
- `0x000141FB`  `/R_PYR`
- `0x0001DF79`  `RPQPR0`
- `0x0001DFFC`  `QPTPQ0T0`
- `0x0001E16E`  `PPP0 /@`
- `0x0001E3EA`  `y4 AP_P`
- `0x00028769`  `#R0YXY`
- `0x0002883C`  `YPY0RXR`
- `0x000288DD`  `@QXRXQ`
- `0x0004A0B8`  `QDTEPXP`
- `0x0004B53E`  `edbdad`
- `0x00051F36`  `1-PI A`
- `0x00052072`  `1-PI A`
- `0x00052CC0`  `SPRPZPS0R0Z0`
- `0x000570F6`  `UPVPQPZPU`
- `0x00057356`  `PPTPRPP`
- `0x000589D4`  `WPXPT0V0W0X0`
- `0x0005943C`  `SPZPR0S0`
- `0x0005B34A`  `UPPPU0`
- `0x0005B3DE`  `V0WPW0`
- `0x0005B40A`  `TPUPVPWPT`
- `0x0005B4B0`  `SFQDTE`
- `0x0005BCD2`  `PPSPP0`
- `0x0005BF0A`  `PGTHZI`
- `0x0005BF2C`  `UJTKPL`
- `0x0005CACE`  `TPUPVPWPT`
- `0x0005CBDE`  `TQURSS`
- `0x0005CFE6`  `UPVBPB`
- `0x0005D21E`  `UPPPU0P0`
- `0x0005D250`  `TPSPT0S0`
- `0x00062124`  `R8UXVXWX`
- `0x00062130`  `U8TXV8W8E`
- `0x0006213A`  `T8UXU8`
- `0x000621D8`  `PVVVQXP`
- `0x000621E2`  `Q8PXVX`
- `0x000621F4`  `TXUXT8U8`

## 2. RAM map `0x00800000..0x0083FFFF` (referenced addresses, grouped in 0x40 B blocks)

On-chip window: `0x00802010..0x00802028` = M32192 DRI peripheral regs [VERIFIED]; data RAM starts ~`0x00807xxx`. `0x0082F688` = BSS end, `0x0082FEE0` = boot RAM top [VERIFIED]. HPI window to DSP = `0x00100000` (peripheral, not RAM).

| range | approx size | owner subsystem (majority of referencing functions) | refs |
|---|---|---|---|
| `0x00800000..0x0080027F` | 640 | OSEK_BOOT | 193 |
| `0x00800300..0x0080033F` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x008003C0..0x0080053F` | 384 | AHB_VISION | 41 |
| `0x00800700..0x008007FF` | 256 | AHB_VISION | 179 |
| `0x00800900..0x0080093F` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00800A00..0x00800A3F` | 64 | AHB_VISION | 32 |
| `0x00800B80..0x00800C3F` | 192 | DSP_STAGE1_LOADER | 15 |
| `0x00800D80..0x00800DBF` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00800F40..0x00800F7F` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00801000..0x0080103F` | 64 | DSP_STAGE1_LOADER | 2 |
| `0x00801C00..0x00801C3F` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00802000..0x008020FF` | 256 | DRI peripheral regs (0x802010/20/28) — M32R_HAL_DRV [VERIFIED] | 58 |
| `0x008021C0..0x008021FF` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00803100..0x0080313F` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00803300..0x0080333F` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00804000..0x00804AFF` | 2816 | I2C | 997 |
| `0x00804B80..0x00804C3F` | 192 | AHB_VISION | 22 |
| `0x00804D40..0x00804EBF` | 384 | AHB_STATE | 216 |
| `0x00805000..0x0080517F` | 384 | MEAS_FREEZE | 185 |
| `0x00805200..0x0080527F` | 128 | OSEK_BOOT | 38 |
| `0x00805300..0x0080563F` | 832 | OSEK_ALARM | 118 |
| `0x008056C0..0x008056FF` | 64 | OSEK_TASK | 25 |
| `0x00805840..0x0080613F` | 2304 | LIBM | 502 |
| `0x008064C0..0x0080653F` | 128 | OSEK_TASK | 46 |
| `0x00806800..0x0080683F` | 64 | HPI_BOOT | 3 |
| `0x008068C0..0x008069FF` | 320 | CAL_LOAD | 78 |
| `0x00806E40..0x0080707F` | 576 | CAM_ALIGN | 92 |
| `0x008072C0..0x0080733F` | 128 | CAL_LOAD | 31 |
| `0x00807700..0x0080773F` | 64 | CAM_ALIGN | 4 |
| `0x00807880..0x00807BBF` | 832 | COM signal staging word (4 B) — VECTOR_CAN_COM [VERIFIED] | 320 |
| `0x00807CC0..0x00807DBF` | 256 | CAN_TX | 70 |
| `0x00807E40..0x00807EBF` | 128 | RAM ptr -> COM config 0xD5058 — VECTOR_CAN_COM [VERIFIED] | 113 |
| `0x00808000..0x008080FF` | 256 | CAN_RX | 56 |
| `0x00808400..0x0080843F` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00808800..0x0080883F` | 64 | DSP_STAGE1_LOADER | 3 |
| `0x00808BC0..0x00808C7F` | 192 | DEM | 108 |
| `0x00808D40..0x00808EFF` | 448 | UDS session/state RAM byte — VECTOR_UDS_DCM_DEM_NVM [VERIFIED] | 222 |
| `0x00808F80..0x0080903F` | 192 | UDS NRC RAM byte — VECTOR_UDS_DCM_DEM_NVM [VERIFIED] | 106 |
| `0x00809200..0x0080923F` | 64 | DSP_STAGE1_LOADER | 1 |
| `0x00809440..0x0080947F` | 64 | DAS | 3 |
| `0x008098C0..0x00809C3F` | 896 | HPI_BOOT | 181 |
| `0x0080A4C0..0x0080A63F` | 384 | HPI_BOOT | 36 |
| `0x0080A740..0x0080A7FF` | 192 | AHB_VISION | 4 |
| `0x0080B100..0x0080B13F` | 64 | AHB_VISION | 2 |
| `0x0080B1C0..0x0080B33F` | 384 | AHB_CLASS | 8 |
| `0x0080B3C0..0x0080B4FF` | 320 | AHB_VISION | 3 |
| `0x0080B700..0x0080B73F` | 64 | AHB_CLASS | 1 |
| `0x0080B940..0x0080B9FF` | 192 | AHB_VISION | 97 |
| `0x0080BA80..0x0080BAFF` | 128 | AHB_VISION | 6 |
| `0x0080BC40..0x0080C0FF` | 1216 | AHB cal-apply target (Rec 27-29) — APP_AHB [VERIFIED] | 390 |
| `0x0080C180..0x0080C1FF` | 128 | AHB_VISION | 56 |
| `0x0080C280..0x0080C57F` | 768 | AHB_TRACK | 189 |
| `0x0080C800..0x0080CA7F` | 640 | camera luma (mlux) + AHB hysteresis — APP_AHB [VERIFIED] | 325 |
| `0x0080CB40..0x0080CDFF` | 704 | AHB class 2 params (<=450 m, b6=0x06) — APP_AHB [VERIFIED] | 241 |
| `0x0080D1C0..0x0080D1FF` | 64 | AHB_VISION | 3 |
| `0x0080D3C0..0x0080D43F` | 128 | AHB_VISION | 9 |
| `0x0080D5C0..0x0080D5FF` | 64 | DRI_PIPE | 1 |
| `0x0080D740..0x0080D77F` | 64 | AHB_VISION | 3 |
| `0x0080D800..0x0080D83F` | 64 | AHB_STATE | 3 |
| `0x0080DB80..0x0080DBFF` | 128 | AHB_STATE | 11 |
| `0x0080DD80..0x0080DDBF` | 64 | DRI_PIPE | 1 |
| `0x0080DFC0..0x0080E07F` | 192 | AHB_VISION | 4 |
| `0x0080E180..0x0080E27F` | 256 | AHB_VISION | 65 |
| `0x0080E380..0x0080E43F` | 192 | AUTO_CLUSTER | 27 |
| `0x0080E580..0x0080E5BF` | 64 | AHB_TRACK | 1 |
| `0x0080E640..0x0080E67F` | 64 | DRI_PIPE | 15 |
| `0x00810000..0x0081003F` | 64 | OSEK_BOOT | 2 |
| `0x00810980..0x008109BF` | 64 | AHB_PIPE | 2 |
| `0x00810A80..0x00810ABF` | 64 | AHB_TRACK | 9 |
| `0x00810DC0..0x00810E3F` | 128 | AHB_TRACK | 3 |
| `0x00811200..0x0081127F` | 128 | AHB tracker nodes 200 x 0xA0 B (..0x81D460) — APP_AHB [VERIFIED] | 10 |
| `0x00814000..0x0081403F` | 64 | OSEK_BOOT | 1 |
| `0x00818F40..0x00818F7F` | 64 | AHB_TRACK | 1 |
| `0x008190C0..0x008191BF` | 256 | AHB_TRACK | 15 |
| `0x00819240..0x0081927F` | 64 | AHB_TRACK | 2 |
| `0x00819300..0x0081933F` | 64 | AHB_TRACK | 2 |
| `0x008193C0..0x0081983F` | 1152 | IC_MT9V024 | 236 |
| `0x0081A540..0x0081A57F` | 64 | AUTO_CLUSTER | 1 |
| `0x0081D800..0x0081D83F` | 64 | IC_MT9V024 | 1 |
| `0x0081DE00..0x0081DE3F` | 64 | IC_MT9V024 | 6 |
| `0x0081EA40..0x0081EC7F` | 576 | MT9V024 IC state/shadow — APP_IC_MT9V024 [VERIFIED] | 141 |
| `0x0081ED00..0x0081ED3F` | 64 | OSEK_TASK | 1 |
| `0x0081EE40..0x0081EE7F` | 64 | OSEK_TASK | 12 |
| `0x0081FFC0..0x0082003F` | 128 | DSP_STAGE1_LOADER | 2 |
| `0x00821580..0x008218BF` | 832 | OSEK_TASK | 133 |
| `0x00821980..0x00821AFF` | 384 | OSEK_SCHED | 31 |
| `0x00821F80..0x00821FBF` | 64 | AUTO_CLUSTER | 1 |
| `0x00824000..0x0082403F` | 64 | OSEK_BOOT | 1 |
| `0x008248C0..0x008248FF` | 64 | AUTO_CLUSTER | 1 |
| `0x008261C0..0x0082637F` | 448 | OSEK_KERNEL | 296 |
| `0x00828980..0x008289BF` | 64 | OSEK_TICK | 2 |
| `0x00828C80..0x00828CBF` | 64 | HPI | 5 |
| `0x00829140..0x008292FF` | 448 | DSP_BOOT | 73 |
| `0x00829380..0x008293BF` | 64 | LIBM | 6 |
| `0x00829480..0x0082953F` | 192 | LKA_STACK | 29 |
| `0x00829BC0..0x00829D7F` | 448 | LKA_STACK | 17 |
| `0x00829E00..0x00829E3F` | 64 | LKA_STACK | 8 |
| `0x00829EC0..0x00829F3F` | 128 | LKA_STACK | 4 |
| `0x00829FC0..0x0082A03F` | 128 | LDW | 16 |
| `0x0082A0C0..0x0082A0FF` | 64 | LDW | 6 |
| `0x0082A440..0x0082A4BF` | 128 | VDY input block — APP_VDY [HYPOTHESIS] | 9 |
| `0x0082AA40..0x0082AB3F` | 256 | LDW | 9 |
| `0x0082ABC0..0x0082AC7F` | 192 | LDW | 8 |
| `0x0082ADC0..0x0082AFFF` | 576 | LDW | 20 |
| `0x0082B680..0x0082B7BF` | 320 | TSR_IN | 52 |
| `0x0082B840..0x0082B8BF` | 128 | TSR_HOST | 13 |
| `0x0082BBC0..0x0082BCFF` | 320 | CPU_VECTOR | 36 |
| `0x0082BDC0..0x0082C03F` | 640 | OSEK_TASK | 31 |
| `0x0082C0C0..0x0082C27F` | 448 | meas/lane scratch — APP_LKA_LCA_LDW [HYPOTHESIS] | 111 |
| `0x0082C580..0x0082C5FF` | 128 | CAL_APPLY | 2 |
| `0x0082C680..0x0082CB7F` | 1280 | lane-assist bits 78-81 (HS 0x298 b5) — APP_LKA_LCA_LDW [VERIFIED] | 276 |
| `0x0082CE40..0x0082D0FF` | 704 | lane detection output (0x8C B) — APP_LKA_LCA_LDW [VERIFIED] | 49 |
| `0x0082D180..0x0082D1BF` | 64 | RTE_OUT | 1 |
| `0x0082D240..0x0082D3BF` | 384 | TSR result table (0x36C B, 8 x 0x6C recs) — APP_TSR [VERIFIED] | 81 |
| `0x0082D700..0x0082D9FF` | 768 | TSR_HOST | 176 |
| `0x0082DA80..0x0082DB3F` | 192 | VDY_SENSOR | 22 |
| `0x0082DC40..0x0082DCBF` | 128 | VDY_SENSOR | 10 |
| `0x0082DE00..0x0082E0FF` | 768 | VDY_SENSOR | 67 |
| `0x0082E2C0..0x0082E5FF` | 832 | VDY | 26 |
| `0x0082E680..0x0082E6FF` | 128 | VDY_SENSOR | 4 |
| `0x0082E780..0x0082E83F` | 192 | VDY | 5 |
| `0x0082E8C0..0x0082E9FF` | 320 | VDY | 15 |
| `0x0082EC40..0x0082ED3F` | 256 | VDY_SENSOR | 13 |
| `0x0082EE00..0x0082EE7F` | 128 | VDY_SENSOR | 18 |
| `0x0082EF40..0x0082EFBF` | 128 | VDY | 13 |
| `0x0082F140..0x0082F23F` | 256 | VDY | 5 |
| `0x0082F2C0..0x0082F3BF` | 256 | XCP_ON_CAN | 8 |
| `0x0082F480..0x0082F53F` | 192 | XCP_ON_CAN | 67 |
| `0x0082F600..0x0082F6BF` | 192 | BSS end — APP_SYSTEM_MAIN [VERIFIED] | 31 |
| `0x0082FEC0..0x0083003F` | 384 | boot RAM top — APP_SYSTEM_MAIN [VERIFIED] | 48 |

### 2.1 Verified RAM anchors

| addr | name | subsystem |
|---|---|---|
| `0x00802010` | DRI peripheral regs (0x802010/20/28) | M32R_HAL_DRV [VERIFIED] |
| `0x008079C4` | COM signal staging word (4 B) | VECTOR_CAN_COM [VERIFIED] |
| `0x00807B9C` | Vector COM RAM base (TX PDU buffers at +0xA8) | VECTOR_CAN_COM [VERIFIED] |
| `0x00807C44` | CAN 0x298 TX PDU buffer (8 B, ..0x807C4B) | VECTOR_CAN_COM [VERIFIED] |
| `0x00807C4C` | CAN 0x1B5 TX PDU buffer (TSR display) | APP_TSR [VERIFIED] |
| `0x00807C54` | CAN 0x0A5 TX PDU buffer | VECTOR_CAN_COM [VERIFIED] |
| `0x00807E74` | RAM ptr -> COM config 0xD5058 | VECTOR_CAN_COM [VERIFIED] |
| `0x00808E84` | UDS session/state RAM byte | VECTOR_UDS_DCM_DEM_NVM [VERIFIED] |
| `0x00808EE6` | UDS CANdesc shared RX/TX buffer (160 B ..0x808F85) | VECTOR_UDS_DCM_DEM_NVM [VERIFIED] |
| `0x00808F8C` | UDS NRC RAM byte | VECTOR_UDS_DCM_DEM_NVM [VERIFIED] |
| `0x0080BCC0` | AHB cal-apply target (Rec 27-29) | APP_AHB [VERIFIED] |
| `0x0080C8C0` | camera luma (mlux) + AHB hysteresis | APP_AHB [VERIFIED] |
| `0x0080C930` | frame base u16 [+0x54/+0x5A] | APP_MEAS [VERIFIED] |
| `0x0080CC34` | AHB class 2 params (<=450 m, b6=0x06) | APP_AHB [VERIFIED] |
| `0x0080CC58` | AHB class 1 params (<=150 m, b6=0x02) | APP_AHB [VERIFIED] |
| `0x0080CC7C` | AHB class 3 fallback (<=300 m) | APP_AHB [VERIFIED] |
| `0x00811260` | AHB tracker nodes 200 x 0xA0 B (..0x81D460) | APP_AHB [VERIFIED] |
| `0x0081EB3C` | MT9V024 IC state/shadow | APP_IC_MT9V024 [VERIFIED] |
| `0x0082A464` | VDY input block | APP_VDY [HYPOTHESIS] |
| `0x0082C124` | meas/lane scratch | APP_LKA_LCA_LDW [HYPOTHESIS] |
| `0x0082C230` | AHB scratch | APP_AHB [HYPOTHESIS] |
| `0x0082C6A4` | lane-assist bits 78-81 (HS 0x298 b5) | APP_LKA_LCA_LDW [VERIFIED] |
| `0x0082C88C` | AHB_PUB_OUT (52 B; HS 0x298 b4 source) | APP_AHB [VERIFIED] |
| `0x0082C8B0` | target range float (b7 = round/2.5) | APP_AHB [VERIFIED] |
| `0x0082C8B4` | host state qualifier (b6[1:0]) | APP_AHB [VERIFIED] |
| `0x0082C8B8` | target class (b6[3:2]) | APP_AHB [VERIFIED] |
| `0x0082C8FC` | sig 71 value (b4[7]) | APP_AHB [VERIFIED] |
| `0x0082C900` | sig 71 valid flag 0/1/3 | APP_AHB [VERIFIED] |
| `0x0082C938` | sys_mode | APP_SYSTEM_MAIN [VERIFIED] |
| `0x0082CAB8` | signal 72 (b3[2:1]) | APP_AHB [VERIFIED] |
| `0x0082D040` | lane detection output (0x8C B) | APP_LKA_LCA_LDW [VERIFIED] |
| `0x0082D0CC` | cam alignment (0x82D0D0/0x82D0E4, DID 41BB) | APP_VDY [VERIFIED] |
| `0x0082D3A8` | TSR result table (0x36C B, 8 x 0x6C recs) | APP_TSR [VERIFIED] |
| `0x0082F688` | BSS end | APP_SYSTEM_MAIN [VERIFIED] |
| `0x0082FEE0` | boot RAM top | APP_SYSTEM_MAIN [VERIFIED] |

## 3. Quantitative coverage

- Functions detected: **3306** (bl-target entries + prologue entries + vector/pointer-table entries + anchors)
- Flash bytes inside function ranges: **936896 / 937528** (99.9% of image)
- Direct call edges (bl/bl.s): **7412**; functions with indirect calls (`jl rX`): **79**
- Entries referenced only via pointer/dispatch tables (not bl targets): **298** [HYPOTHESIS entry points]
- Confidence: AUTO_CLUSTER=2597, VERIFIED=670, INFERRED=39

### 3.1 By layer

| layer | functions | bytes |
|---|---|---|
| VECTOR_UDS_DCM_DEM_NVM | 508 | 89200 |
| RTOS_OSEK | 383 | 58632 |
| VECTOR_CAN_COM | 359 | 43476 |
| APP_VDY | 324 | 120672 |
| APP_AHB | 313 | 166416 |
| UNKNOWN | 221 | 102200 |
| APP_LKA_LCA_LDW | 219 | 95468 |
| APP_HPI_DSP_BOOT | 202 | 64428 |
| APP_IC_MT9V024 | 123 | 30352 |
| APP_RTE | 119 | 8400 |
| APP_CAL_LOADER | 109 | 19312 |
| APP_TSR | 102 | 37196 |
| APP_MEAS | 92 | 17156 |
| CRT_MATH_LIB | 79 | 54548 |
| APP_XCP_MEAS | 54 | 7844 |
| APP_SYSTEM_MAIN | 41 | 10344 |
| M32R_HAL_DRV | 36 | 6816 |
| APP_DAS | 22 | 4436 |

### 3.2 By subsystem (top 30)

| subsystem | functions | bytes |
|---|---|---|
| CAN_RX | 239 | 28148 |
| AUTO_CLUSTER | 221 | 102200 |
| AHB_VISION | 201 | 86344 |
| DEM | 145 | 24472 |
| HPI_BOOT | 110 | 14996 |
| OSEK_TASK | 107 | 19080 |
| VDY_SENSOR | 101 | 22720 |
| CAN_TX | 96 | 10936 |
| RTE_OUT | 96 | 6660 |
| OSEK_BOOT | 93 | 16804 |
| TSR_HOST | 80 | 16256 |
| VDY_EST | 76 | 51684 |
| CAL_LOAD | 73 | 11320 |
| UDS_SESSION | 72 | 6944 |
| VDY | 67 | 14156 |
| LIBM | 66 | 54396 |
| UDS_RID | 65 | 7468 |
| IC_I2C | 63 | 14732 |
| UDS_DID | 62 | 8736 |
| IC_MT9V024 | 60 | 15620 |
| LKA_STACK | 55 | 17640 |
| XCP_ON_CAN | 52 | 4932 |
| NVM | 50 | 8560 |
| OSEK_EVENT | 48 | 6360 |
| DAS | 45 | 11180 |
| CPU_VECTOR | 39 | 1404 |
| DSP_BOOT | 37 | 9428 |
| CAM_ALIGN | 35 | 17980 |
| LKA_LCA_LDW | 33 | 15848 |
| XCP | 31 | 5228 |

## 4. Hub functions (top 25 by in-degree)

| addr | name | layer | subsystem | callers | callees | size | confidence |
|---|---|---|---|---|---|---|---|
| `0x0008BA0C` | OSEK_critical_exit | APP_MEAS | MEAS_FREEZE | 336 | 1 | 44 | VERIFIED |
| `0x0008B9EC` | OSEK_critical_enter | APP_MEAS | MEAS_FREEZE | 336 | 1 | 32 | VERIFIED |
| `0x000D291C` | TSR_result_consumer | APP_TSR | TSR_IN | 318 | 0 | 148 | VERIFIED |
| `0x000372F8` | UDS_finish | VECTOR_UDS_DCM_DEM_NVM | UDS_DISPATCH | 112 | 3 | 56 | VERIFIED |
| `0x000D3448` | LIBC_memset | CRT_MATH_LIB | LIBM | 112 | 0 | 24 | VERIFIED |
| `0x000D28D0` | LIBM_ftoi | CRT_MATH_LIB | LIBM | 107 | 0 | 76 | VERIFIED |
| `0x000D342C` | sub_000D342C | CRT_MATH_LIB | LIBM | 72 | 0 | 28 | AUTO_CLUSTER |
| `0x00036F10` | UDS_nrc_emit | VECTOR_UDS_DCM_DEM_NVM | UDS_DISPATCH | 67 | 0 | 28 | VERIFIED |
| `0x0008904C` | NVM_Read | VECTOR_UDS_DCM_DEM_NVM | NVM | 59 | 8 | 216 | VERIFIED |
| `0x0002D2F4` | sub_0002D2F4 | VECTOR_UDS_DCM_DEM_NVM | DEM | 58 | 2 | 64 | AUTO_CLUSTER |
| `0x0002CD04` | Dem_SetEventStatus | VECTOR_UDS_DCM_DEM_NVM | DEM | 57 | 6 | 912 | VERIFIED |
| `0x0008A1DC` | NVM_Write | VECTOR_UDS_DCM_DEM_NVM | NVM | 57 | 14 | 396 | VERIFIED |
| `0x000AAE0C` | OSEK_event_dispatch | RTOS_OSEK | OSEK_EVENT | 56 | 15 | 480 | VERIFIED |
| `0x000D3160` | LIBM_fabsf | CRT_MATH_LIB | LIBM | 49 | 1 | 64 | VERIFIED |
| `0x00029DCC` | Com_ReceiveSignal | VECTOR_CAN_COM | CAN_RX | 48 | 3 | 332 | VERIFIED |
| `0x00083088` | MEASFreezeData | APP_XCP_MEAS | MEAS | 44 | 1 | 12 | VERIFIED |
| `0x0002083C` | AHB_proj_v | APP_AHB | AHB_3D | 40 | 4 | 108 | VERIFIED |
| `0x00039C40` | OSEK_irq_lock | RTOS_OSEK | OSEK_IRQ | 40 | 1 | 52 | VERIFIED |
| `0x00039C74` | OSEK_irq_unlock | RTOS_OSEK | OSEK_IRQ | 40 | 1 | 48 | VERIFIED |
| `0x0008BF44` | os_err_hook | RTOS_OSEK | OSEK_KERNEL | 37 | 1 | 116 | VERIFIED |
| `0x0008BED4` | OSEK_lock_xcp | APP_XCP_MEAS | XCP | 37 | 1 | 112 | VERIFIED |
| `0x0008C654` | sub_0008C654 | RTOS_OSEK | OSEK_KERNEL | 35 | 4 | 440 | AUTO_CLUSTER |
| `0x000521E0` | sub_000521E0 | APP_AHB | AHB_VISION | 33 | 0 | 84 | AUTO_CLUSTER |
| `0x000946E0` | sub_000946E0 | UNKNOWN | AUTO_CLUSTER | 31 | 0 | 100 | AUTO_CLUSTER |
| `0x000947A4` | sub_000947A4 | APP_LKA_LCA_LDW | LKA_STACK | 30 | 0 | 56 | AUTO_CLUSTER |

### 4.1 Largest detected functions (may span embedded literal pools / small tables)

| addr | end | size | name | layer | confidence |
|---|---|---|---|---|---|
| `0x000D4254` | `0x000DA03C` | 24040 | sub_000D4254 | CRT_MATH_LIB | AUTO_CLUSTER |
| `0x0003C0B0` | `0x00041E00` | 23888 | LANE_blockB_b | APP_LKA_LCA_LDW | VERIFIED |
| `0x000E1BA8` | `0x000E71EC` | 22084 | sub_000E1BA8 | VECTOR_UDS_DCM_DEM_NVM | AUTO_CLUSTER |
| `0x000C7100` | `0x000CAD90` | 15504 | sub_000C7100 | APP_VDY | AUTO_CLUSTER |
| `0x000BF208` | `0x000C1F8C` | 11652 | sub_000BF208 | APP_VDY | AUTO_CLUSTER |
| `0x000DF2C4` | `0x000E16F0` | 9260 | sub_000DF2C4 | UNKNOWN | AUTO_CLUSTER |
| `0x000103EC` | `0x000123A0` | 8116 | sub_000103EC | UNKNOWN | AUTO_CLUSTER |
| `0x000CAFEC` | `0x000CCE8C` | 7840 | sub_000CAFEC | APP_VDY | AUTO_CLUSTER |
| `0x00042544` | `0x00044374` | 7728 | LKA_float_to_fixed | APP_LKA_LCA_LDW | VERIFIED |
| `0x000BCB78` | `0x000BE91C` | 7588 | sub_000BCB78 | CRT_MATH_LIB | AUTO_CLUSTER |
| `0x0006E8B4` | `0x00070580` | 7372 | sub_0006E8B4 | APP_AHB | AUTO_CLUSTER |
| `0x000EC678` | `0x000EE1C0` | 6984 | dsp_loader_000EC678 | APP_HPI_DSP_BOOT | INFERRED |
| `0x0009F114` | `0x000A0B44` | 6704 | sub_0009F114 | APP_TSR | AUTO_CLUSTER |
| `0x000DC5C4` | `0x000DDE0C` | 6216 | sub_000DC5C4 | UNKNOWN | AUTO_CLUSTER |
| `0x00078FE8` | `0x0007A75C` | 6004 | AHB_kinematics | APP_AHB | VERIFIED |

## 5. Vector / dispatch / task entry points

- CPU vector table `0x10000..0x10093` [VERIFIED]: reset `0x10000 -> 0xAB750`; slots `0x10/0x20/0x30 -> 0x8C5B0/0xA944C/0xA9458`; IRQ slots `0x40..0x7C -> 0xA7620..0xA76D4` (16 handlers); `0x80 -> 0xD24FC`, `0x90 -> 0xD2880`.
- Vector CAN COM config `0xD5058` [VERIFIED] (RAM ptr `[0x807E74]`); TX chain `Com_TriggerTransmit 0x2A08C -> Com_TxTransmit 0x28DF4 -> callout 0x24650 -> 0x250D0 (HS 0x298 builder, hook `0x2548C`) -> bit-pack `0x285F8` -> `0x807C44`; HW memcpy via `0x39BB8` under IRQ lock `0x39C40`.
- UDS/DCM/DEM/NVM: service dispatch table `0xD9FA8..0xDA207`, DID table `0xDA238..0xDA5D8` (16 B rows, `jl r0` @`0x38090`) [VERIFIED]; 0x35/0x36/0x37 handlers `0x32E40/0x32E50/0x32E98`; NVM cal loader `0xAD110` (provider table `0xD4574` idx 0x2B).
- OSEK/RTOS: reset `0xAB750`, exception/IRQ handlers above, IRQ lock/unlock `0x39C40/0x39C74`, dead OSEK lib fn `0x8BFF8..0x8C17F` (patch cave).
- DSP boot/HPI: Stage-1 loader `0xEC40C..0xF4E17` [VERIFIED region], HPI read `0x4F3EC`, HPI window `0x100000`, 0x2010 producer `0xB0E74`.
- Task/scheduler entries are reached via OS tables in rodata; the pointer-table scan marks them as AUTO_CLUSTER entries (see `layer=RTOS_OSEK` rows and `callers_count==0` rows in the TSV).

## 6. Key discoveries encoded in the symbol table

- `0x250D0` COM 0x298 TX builder contains the Tier-0 hook site `0x2548C` (patched to `0x1013C`); bytes `b0[1:0]:b1` are 100% free in stock. [VERIFIED]
- Cal loader chain `0x15D94 -> 0xAA110` (bounds), consumer chain `0xB36C0 -> 0xB5AD8 -> 0xAD7FC -> 0xAD1B4`; JAMCRC L1 `0xA8C2C/0xA8B30`, L2 `0xAD8E4..0xAD910`. [VERIFIED]
- Integrity: EXE CRC-32C tail `0x46C3AE4E` @`0xF4E30` checked at runtime by `0x840A4..0x840B4`; BootNfo CRC32 `0x0CBC60C1` @`0x10224`. [VERIFIED]
- AHB DRI pipeline `0x72B60 -> 0x73828 / 0x72BB8 -> 0x742D4 -> 0x7638C -> 0x75428 -> tracker 0x8050A0` (nodes `0x811260`, 200 x 0xA0 B); class select `0x6D754/0x6DB34..0x6DB9C`; 3D projection `0x20F14`; AHB request `0x6C754` -> HS 0x298 `b4`. [VERIFIED]
- Free flash: exactly `0x1013C..0x101FF` (196 B, all 0xFF) — only free area before the tail. [VERIFIED]

