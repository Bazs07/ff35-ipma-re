# TI DM6437Q DSP Sign Recognition (`SR*`): PCA + Polynomial Classifier Kernels, `Sec 15` Banks & Semantic Class IDs

> **Target Firmware**: Ford Focus Mk3.5 IPMA (`F1FT-14F397-BE`, Continental CSF2F0, TI TMS320DM6437Q C64x+ Vision DSP)
> **Workstream**: `W2-DSP-SR-PCA-CLOSE` — closes open item §8 from [`dsp_tsr_pca_qda_uart_meas.md`](file:///D:/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/dsp_tsr_pca_qda_uart_meas.md)
> **Primary Inputs**: [`dsp_full.dis`](file:///D:/FF3.5%20firmware%20mods/_github_staging/IPMA/tools/dsp/dsp_full.dis), [`F1FT-14F397-BE.dsp_inflated.bin`](file:///D:/FF3.5%20firmware%20mods/_github_staging/IPMA/firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin), [`dsp_mem.py`](file:///D:/FF3.5%20firmware%20mods/_github_staging/IPMA/tools/dsp/dsp_mem.py), [`refs.tsv`](file:///D:/FF3.5%20firmware%20mods/_github_staging/IPMA/tools/dsp/refs.tsv), [`dsp_symbols.tsv`](file:///D:/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/dsp_symbols.tsv)
> **Companion Machine-Readable Dataset**: [`dsp_sr_classes.json`](file:///D:/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/dsp_sr_classes.json) (`classifier_banks` & `class_id_map`)
> **Evidence Policy**: Every technical claim is explicitly tagged `[VERIFIED]` (proven directly from C64x+ disassembly and/or parsed post-cinit image bytes) or `[HYPOTHESIS]` (inferred semantics beyond direct instruction/byte proof).

---

## 1. Executive Summary & Resolution of Wave 1 Open Questions

All open questions from Wave 1 (`dsp_tsr_pca_qda_uart_meas.md` §8) are now **100% resolved** from disassembly and binary parsing:

1. **Classifier Architecture (`[VERIFIED]`)**: `SRCLApplyPcClassifier` (`0x811DD0B0` / hierarchical wrapper `0x811DD1F0`) is **not** a generic Mahalanobis/log-det QDA classifier. It is a **2-stage hierarchical Whitened PCA + Degree-2 Schürmann Polynomial Classifier (`PcClassifier`)** with quadratic one-hot Euclidean rejection radii $r_k^2 = \|\mathbf{y} - \mathbf{e}_k\|^2$.
2. **Fixed-Point Scaling / Q14 Refutation (`[VERIFIED]`)**: Wave 1's suspicion of Q14 (`>> 14`) arithmetic is **REFUTED**. No `>> 14` scaling exists in the SR classifier. Instead:
   - **PCA projection** uses truncating signed-magnitude right shifts: **`>> 22`** (`int32`, `0x811E7E00`) for all 7 main sign banks (`17×17 = 289` px) and **`>> 23`** (`int16`, `0x811E7B60`) for all 7 supplementary sign banks (`12×24 = 288` px).
   - **Polynomial classifier** accumulates exact integer degree-0 / degree-1 / degree-2 MAC sums (`acc0`, `acc1`, `acc2`) and converts to IEEE-754 float using **explicit per-degree integer scale divisors** `(S_x, S_w0, S_w1, S_w2)` stored in the `PcClassifier` descriptor (`+0x34..+0x40`).
3. **Verification of the `8 / 17 / 17 / 6 / 14 / 14 / 5` Main Sign Class Counts (`[VERIFIED]`)**: The previously unverified `8 / 17 / 17 / 6 / 14 / 14 / 5` counts are **100% REAL**. Wave 1 missed them because they are not stored in a contiguous table in `Sec 15` — they are compiled `MVK` immediates inside the main classifier bank initializers `0x811E3BCC` and `0x811E358C..0x811E3AE8`, which populate the 7-slot (`7 × 0x58` B) global `SRClassifierSet` at `0x80A37290`.
4. **Resolution of Wave 1's 13 "Irregular-Gap" `Sec 15` Blocks & `0x240`-Stride Templates (`[VERIFIED]`)**: All 13 Wave-1 blocks (`0x810CB9A8..0x810FFCC0`) and the 7 `0x240`-byte (`576` B = `288 × int16`) pixel-domain templates (`0x8110B010..0x8110BD90`) belong to the **7 Supplementary Sign (`12×24 = 288` px) 16-bit PCA + Polynomial Classifier banks** (plus a 7th weight matrix at `0x81104018` after the country table), wired by `0x811DE460` / `0x811DE6EC` (jump table `0x81220B14`, 8 cases `0..7` with `Case 0 == Case 3`). In this EU build, `0x811DEBA4` hardcodes **Case 0/3 (`K=9`)** at init and sets `*0x809A5A60 = 3`; `0x811DE460`/`0x811DE6EC` have zero runtime callers.
5. **Exact Semantic Sign ID Pipeline (`[VERIFIED]`)**: Raw bank output indices map through per-bank `class_id_lut`s into two German StVO (`VZ-Katalog`) master tables:
   - **Main signs**: 150-entry `u32` table at `0x8110ADB8` (`0..149`, with `+0` = static sign, `+1` = LED/VMS sign; `149 = 999990` sentinel) + outer-only fallback `801000..807000, 800990` (`0x811F1070`).
   - **Supplementary signs**: 56-entry `u32` table at `0x8110D818` (`0..55`, `100010..106030`, `55 = 100990` reject).
   - **TSR Output Buffer (`0x80A52B3C` / `0x2010 +0x090`, `8 × 0x6C` B)** written by `SR_BuildResultTable` (`0x811B4FD8`): `E+0x20` holds the 6-digit German StVO main sign ID (`0x811F11EC`), `E+0x2C` holds main confidence float, `E+0x30` holds the Ford-normalized supplementary code from `0x811D3760` (collapsing all 59 valid StVO supplementary codes to generic `100000`!), and `E+0x3C` holds the country-gated supplementary confidence float from `0x811D39A0` (8 explicit ISO 3166-1 country bitmasks + default `0xFFFFFFFF`).

---

## 2. Patch Preprocessing & Normalization (`17×17` Main & `12×24` Supplementary)

### 2.1 Main Sign Normalization Pipeline (`SRNNormalizeRoi`, `0x811F9720`) `[VERIFIED]`

Initialization (`0x811F98D0`) configures the `17×17` (`0x11 × 0x11 = 289` px) patch normalizer context:
- Target patch dimensions: `W = 17`, `H = 17` (`*+A11[7] = 17`, `*+A11[8] = 17`).
- Inner statistics border margin (`0x811F98F4..0x811F994C`): `margin = int(17.0f * 0.2f)` (`0x3E4CCCCD`) = **`3` pixels** on each side → inner statistics window is **`11 × 11` (`121` pixels)** (`x ∈ [3, 13]`, `y ∈ [3, 13]`).
- Circular mask pointer (`0x811F9960..0x811F9978`): **`0x8110D0D8`** (`289` bytes: `1` inside the inscribed sign circle, `0` in the corners).

Per-ROI execution inside `SRNNormalizeRoi` (`0x811F9720..0x811F98CC`):
1. **Optional Blue-Pixel Suppression (`0x811F97B0..0x811F97C4`)**: If enabled (`A12 != 0`), copies the ROI into scratch `0x80A46720` and calls `SRNBlurOutBluePixels` (`0x811DFD80`) to suppress blue background/sign pixels before luminance extraction.
2. **16-bit Resampling (`0x811F9824..0x811F9854`)**: Calls `0x811C9560` to resize the cropped ROI into a `17×17` `uint16` (10-bit sensor range `0..1023`) patch.
3. **2D Illumination-Plane Shading Correction + Mean/Std Normalization (`0x811C8E44` → `0x811C8D80` → `0x811C8600`)**:
   - **Step 3a — Row/Column Projections (`0x811C86A0..0x811C8960`)**: Unrolled 17-row accumulator sums all 17 column projections (`>> 4`, `17 × uint16` at `0x80A26748`) and all 17 row projections (`>> 4`, `17 × uint16` at `0x80A2676A`), forming a 34-element projection vector $\mathbf{v} \in \mathbb{Z}_{\ge 0}^{34}$.
   - **Step 3b — 2D Illumination Plane Fit (`0x811C8948..0x811C89E0`)**: For each pixel $i \in [0, 288]$, projects $\mathbf{v}$ against the precomputed `289 × 34` fixed-point plane matrix at `0x80A1F838` (`SPLOOPD 2`, `MPYUS`/`MPYSU`):
     $$L[i] = \left\lfloor \frac{\sum_{j=0}^{33} A_{\text{plane}}[i,j] \cdot v[j]}{2^{17}} \right\rfloor \quad (\text{stored at } \texttt{0x80A26500}[i])$$
   - **Step 3c — Shading Division (`0x811C89F0..0x811C8B38`)**: Computes global plane scale $M_L = \text{float}\!\left(\left\lfloor \frac{1}{256} \sum_{i=0}^{288} L[i] \right\rfloor\right)$ (`SHRU A3, 8`) and divides each 10-bit pixel (`0..1023`) in-place:
     $$I'[i] = \min\!\left(1023,\; \left\lfloor I[i] \cdot \frac{M_L}{L[i] + 1.0} \right\rfloor\right) \qquad (\texttt{0x3F800000} = 1.0\text{f},\; \texttt{0x447FC000} = 1023.0\text{f})$$
   - **Step 3d — Inner-Window Mean & Unbiased Sample Std (`0x811C8B40..0x811C8C78`)**: Over the inner `11×11` (`N = 121`) window:
     $$\mu = \left\lfloor \frac{1}{N}\sum_{(r,c)\in\text{inner}} I'[r,c] \right\rfloor, \qquad \text{SSE} = \sum_{(r,c)\in\text{inner}} (I'[r,c] - \mu)^2$$
     $$\sigma_{\text{int}} = \left\lfloor \sqrt{\frac{\text{float}(\text{SSE})}{\text{float}(N) - 1.0 + 10^{-6}}} \right\rfloor \qquad (\texttt{0x358637BD} = 1.0\times 10^{-6}\text{f},\; \texttt{0x811FB400} = \text{sqrtf})$$
     If $\sigma_{\text{int}} \le \sigma_{\min}$ (`0x811C8C70`), fills all 289 output bytes with a uniform fallback constant (`0x811C8D2C..0x811C8D44`) and returns `0` (flat/low-contrast patch rejected).
   - **Step 3e — Affine Quantization to `uint8` (`0x811C8C78..0x811C8CFC`)**:
     $$P_{\text{u8}}[i] = \text{clamp}_{[0,255]}\!\left(\text{target\_mean} + \left\lfloor \frac{(I'[i] \ll 7) - (\mu \ll 7)}{\sigma_{\text{int}}} \right\rfloor\right)$$
   - **Step 3f — Circular Corner Masking (`0x811C8DC0..0x811C8E10`)**: Loops `i = 0..288` (`SPLOOP 1`) over `0x8110D0D8`; wherever `mask[i] == 0`, overwrites `P_u8[i] = fill_byte` (`ctx+0x04`).

### 2.2 IA Inner-Area Re-Crop for Banks 1 & 2 (`0x811DD1F0`) `[VERIFIED]`

For outer stage-1 routing cases `1` and `2` (static speed/overtake signs, jump table `0x81220C28`), `0x811DD1F0` re-crops the inner area ("IA") of the detected circle (trimming the red outer ring so the `17×17` patch focuses on the digits/pictogram) and runs `SRNNormalizeRoi` a second time before invoking Inner Bank 1 or Inner Bank 2.

### 2.3 Supplementary Sign Patch (`12×24 = 288` px) `[VERIFIED]`

Supplementary plates are rectangular (`height = 12`, `width = 24`, `N_in = 288 = 0x120`), visually verified by rendering the pixel-domain `int16` mean vector at `0x8110B010` (`12 rows × 24 cols`) which clearly displays a bright centered horizontal rectangular plaque with dark top/bottom edges.

---

## 3. Decompiled PCA & Polynomial Classifier SPLOOP MAC Kernels

### 3.1 Data Structure Layout (`0x58` = 88 Bytes per Bank Slot) `[VERIFIED]`

Every main bank in `SRClassifierSet` (`0x80A37290`, 7 slots × `0x58` B) and the active supplementary classifier (`ctx + 0x027C` initialized by `0x811DEBA4`) shares the identical packed `[PcaDesc (0x14 B), PcClassifier (0x44 B)]` layout:

| Slot Offset | Sub-struct Offset | Type | Field | Main Banks (0..6) | Suppl Banks (Cases 0..7) |
|---:|---:|---|---|---|---|
| `+0x00` | `PCA+0x00` | `int16` | `N_in` | `289` (`0x121`) | `288` (`0x120`) |
| `+0x02` | `PCA+0x02` | `int16` | `N_eig` | `40` (Bank 0), `48` (Banks 1–6) | `40` (Cases 0/1/3/5), `32` (Cases 2/4/6/7) |
| `+0x04` | `PCA+0x04` | `ptr` | `eigvec[N_eig][N_in]` | `int32*` (Sec 15) | `int16*` (Sec 15) |
| `+0x08` | `PCA+0x08` | `ptr` | `mean[N_in]` | `int32*` (Sec 15) | `int16*` (Sec 15, `0x240`-stride) |
| `+0x0C` | `PCA+0x0C` | `ptr` | `whiten[N_eig]` | `int32*` (Sec 15) | `int16*` (Sec 15) |
| `+0x10` | `PCA+0x10` | `char` | `pca_mode` | `'w'` (`0x77`, whitening ON) | `'w'` (`0x77`, whitening ON) |
| `+0x12` | `PCA+0x12` | `int16` | `pca_shift` | **`22`** (`0x16`) | **`23`** (`0x17`) |
| `+0x14` | `PC+0x00` | `int32` | `dim_poly` | `861` (`d=40`) / `1225` (`d=48`) | `861` (`d=40`) / `561` (`d=32`) |
| `+0x18` | `PC+0x04` | `int32` | `degree` | `2` (validated `<= 2`) | `2` (validated `<= 2`) |
| `+0x1C` | `PC+0x08` | `int32` | `num_classes` ($K$) | `8, 17, 17, 6, 14, 14, 5` | `9, 11, 6, 9, 10, 6, 6, 3` |
| `+0x20` | `PC+0x0C` | `int32*` | `class_id_lut[K]` | Maps raw `0..K-1` → global index | Maps raw `0..K-1` → suppl index `0..55` |
| `+0x24` | `PC+0x10` | `int32` | `parent_outer_id` | `-1, 1, 2, 0, 4, 5, 3` | `-1` |
| `+0x28` | `PC+0x14` | `char` | `pc_mode` | `1` (from DP) | `1` (from DP `B14[3977]`) |
| `+0x2C` | `PC+0x18` | `int32` | `dim_in` ($= N_{\text{eig}}$) | `40` / `48` | `40` / `32` |
| `+0x30` | `PC+0x1C` | `float` | `thresh` | `0.5f` (`0x3F000000`) | `0.5f` (`0x3F000000`) |
| `+0x34` | `PC+0x20` | `ptr` | `weights[dim_poly][K]` | `int32*` (term-major, class-minor) | `int16*` (term-major, class-minor) |
| `+0x38` | `PC+0x24` | `float*` | `scores_out[K]` | DDR `0x80A55630..0x80A5577C` | DDR `0x80A566F8` |
| `+0x3C` | `PC+0x28` | `int32` | `aux_0` | `0` (zeroed by `0x811E34C0`) | `0` |
| `+0x40` | `PC+0x2C` | `int32` | `aux_1` | `0` (zeroed by `0x811E34C0`) | `0` |
| `+0x44` | `PC+0x30` | `float*` | `rej_radii_thresh[K]` | DDR `0x80A55780..0x80A558CC` | DDR `0x80A55DD8` |
| `+0x48` | `PC+0x34` | `int32` | `S_x` | `64` (`2^6`) | `32` (`2^5`) |
| `+0x4C` | `PC+0x38` | `int32` | `S_w0` | `524288` (`2^19`) | `32768` (`2^15`) or `65536` (`2^16`) |
| `+0x50` | `PC+0x3C` | `int32` | `S_w1` | `262144` (`2^18`) | `65536` (`2^16`) or `131072` (`2^17`) |
| `+0x54` | `PC+0x40` | `int32` | `S_w2` | `131072` (`2^17`) | `131072` (`2^17`) |

> **DP mode bytes (`[VERIFIED]`)**: `pca_mode` (`'w' = 0x77`) and `pc_mode` (`1`) are loaded from DP (`B14`) offsets `B14[4086..4098]` (main banks) and `B14[3972..3984]` (supplementary banks).

### 3.2 Whitened PCA Transform Kernels (`0x811E7E00` int32 & `0x811E7B60` int16) `[VERIFIED]`

Both kernels take `(PcaDesc* pca, uint8* patch, out_t* x_out)` and execute the exact same 3-step integer pipeline:

1. **Mean-Subtracted Projection (`SPLOOPD`)**:
   - **32-bit Main (`0x811E7E00..0x811E7F9C`)**: 2× unrolled `SPLOOPD 2` (`LDBU` patch, `LDW` mean, `SUB`, `LDW` eigvec, `MPY32`, `ADD`) + tail `SPLOOP 2` for odd `N_in = 289`:
     $$z_k = \sum_{i=0}^{N_{\text{in}}-1} \left(\text{int32}(\text{patch}[i]) - \text{mean}[i]\right) \cdot \text{eigvec}[k, i], \qquad k = 0, \dots, N_{\text{eig}}-1$$
   - **16-bit Suppl (`0x811E7B60..0x811E7DF8`)**: 2× unrolled `SPLOOPD 3` using `LDH`/`MPYLI` over `N_in = 288`.
2. **Eigenvalue Whitening (`mode == 'w'`, `0x77`)**:
   $$z_k \leftarrow z_k \cdot \text{whiten}[k] \qquad (\texttt{MPY32}\text{ / }\texttt{MPYLI})$$
   Inspection of `0x8110DD10..0x8110E3A8` and `0x8110EA30..0x8110EFD0` confirms `whiten[k]` is strictly ascending with $k$ (proportional to $1/\sqrt{\lambda_k}$ since PCA eigenvalues $\lambda_k$ decrease with $k$).
3. **Truncating Signed-Magnitude Right Shift (`SPLOOPD 2`, `NEG`/`SHRU`/`NEG`)**:
   Exact C signed integer division by $2^{\text{shift}}$ (truncation toward zero, NOT arithmetic `SHR` toward $-\infty$):
   $$x_k = \text{sign}(z_k) \cdot \left\lfloor \frac{|z_k|}{2^{\text{shift}}} \right\rfloor, \qquad \text{shift} = \begin{cases} 22 & \text{main banks (int32)} \\ 23 & \text{suppl banks (int16)} \end{cases}$$

*(Note: A floating-point PCA routine exists at `0x811E7FA0..0x811E810C` in the image but has zero callers in this build.)*

### 3.3 Degree-2 Schürmann Polynomial Classifier Kernels (`0x811CE2F0` int32 & `0x811CDF8C` int16) `[VERIFIED]`

Validation guards at entry (`0x811CE2F0` / `0x811CDF8C`): rejects if `degree > 2`, `dim_poly > 1350 (0x546)`, or `K >= 26 (0x1A)`.

1. **Polynomial Feature Vector Expansion** (written into static scratch `0x80A4A330`, length `dim_poly` $= 1 + d + \frac{d(d+1)}{2}$, where $d = N_{\text{eig}}$):
   - $d = 40 \implies \text{dim\_poly} = 1 + 40 + 820 = \mathbf{861}$
   - $d = 48 \implies \text{dim\_poly} = 1 + 48 + 1176 = \mathbf{1225}$
   - $d = 32 \implies \text{dim\_poly} = 1 + 32 + 528 = \mathbf{561}$
   $$\mathbf{p} = \Big[\;\underbrace{S_x}_{\text{deg } 0,\; 1\text{ term}},\;\; \underbrace{x_0, \dots, x_{d-1}}_{\text{deg } 1,\; d\text{ terms}},\;\; \underbrace{x_0 x_0, x_0 x_1, \dots, x_{d-1} x_{d-1}}_{\text{deg } 2,\; 0 \le i \le j < d}\;\Big]$$
2. **Separate Per-Degree Integer MAC Accumulation** (3 stack arrays `acc0[K]`, `acc1[K]`, `acc2[K]` in `int32`; weight matrix `W` stored **term-major, class-minor** as `W[t * K + c]`):
   - `SPLOOP 1` / `SPLOOP 2` inner loops use `MPY32` (32-bit kernel `0x811CE2F0`) or `MPY` (16-bit kernel `0x811CDF8C`):
     $$\text{acc}_0[c] = p[0] \cdot W[0, c] = S_x \cdot W[0, c]$$
     $$\text{acc}_1[c] = \sum_{i=0}^{d-1} x_i \cdot W[1 + i,\, c]$$
     $$\text{acc}_2[c] = \sum_{0 \le i \le j < d} (x_i x_j) \cdot W[\text{idx}(i,j),\, c]$$
3. **Exact Float Discriminant Output (`scores_out[c]`)**:
   $$y_c = \frac{\text{float}(\text{acc}_0[c])}{S_x \cdot S_{w0}} + \frac{\text{float}(\text{acc}_1[c])}{S_x \cdot S_{w1}} + \frac{\text{float}(\text{acc}_2[c])}{S_x^2 \cdot S_{w2}}, \qquad c = 0, \dots, K-1$$
   - For all 7 main banks (`S_x = 64`, `S_w0 = 2^{19}`, `S_w1 = 2^{18}`, `S_w2 = 2^{17}`):
     $$y_c = \frac{\text{acc}_0[c]}{2^{25}} + \frac{\text{acc}_1[c]}{2^{24}} + \frac{\text{acc}_2[c]}{2^{29}} = \frac{W[0,c]}{2^{19}} + \sum_i \frac{x_i W[1+i,c]}{2^{24}} + \sum_{i\le j} \frac{x_i x_j W[\text{idx}(i,j),c]}{2^{29}}$$
   - Because the trained target vector for class $c$ is the one-hot indicator $\mathbf{e}_c \in \{0,1\}^K$ (Schürmann MSE polynomial classifier), scores approximate posterior class probabilities $y_c \approx P(\omega_c \mid \mathbf{x})$ with $\sum_c y_c \approx 1$.

*(Note: A floating-point degree-1..3 polynomial classifier exists at `0x811CE650` and is called once at `0x811AE688` for an auxiliary non-main-sign feature classifier; `0x811CDF8C` also has 3 auxiliary callers at `0x811B30C4`, `0x811B3524`, `0x811C7DF4` in addition to the supplementary sign classifier `0x811DEDCC`.)*

### 3.4 Schürmann Rejection Radii & Post-Score Processing (`0x811DD0B0`) `[VERIFIED]`

`SRCLApplyPcClassifier` (`0x811DD0B0`) executes a 6-step post-processing pipeline on the raw discriminant vector $\mathbf{y} \in \mathbb{R}^K$:

1. **Run Polynomial Classifier (`0x811DD0C0`)**: Calls `0x811CE2F0(clf, x_pca)` to populate `scores_out[0..K-1]`.
2. **Descending Sort (`0x811DCC68`)**: Sorts `(class_idx, score)` pairs in descending score order via `_cmpf` (`0x81200180`).
3. **Dynamic Top-$m$ Selection (`0x811DCF78`)**: Selects the candidate count $m \in [1, \min(10, K)]$ maximizing:
   $$J(m) = \frac{\left(\sum_{r=0}^{m-1} y_{(r)}\right) - 0.5}{m} \qquad (\texttt{0x3F000000} = 0.5\text{f},\; \texttt{0x3F800000} = 1.0\text{f})$$
4. **Squared One-Hot Rejection Radius (`0x811CEB84` int32 / `0x811CE980` int16)**:
   Extracts the top-$m$ candidates (scratch `0x80A4A260` / `0x80A4A2C4`, sentinel `-10000.0f = 0xC61C4000`) and computes the exact squared Euclidean distance from $\mathbf{y}$ to each candidate's one-hot target $\mathbf{e}_k$:
   $$r_k^2 = \|\mathbf{y} - \mathbf{e}_k\|_2^2 = \left(\sum_{c=0}^{K-1} y_c^2 + 1.0\right) - 2 y_k$$
   Each bank's threshold array `rej_radii_thresh[0..K-1]` is initialized by `0x811E34C0`: when rejection mode `cfg[2] == 2`, classes `0..K-2` receive `cfg->rej_radius`, while the **last class `K-1` (the Reject/Background class)** receives a tightened threshold **`0.33f * cfg->rej_radius`** (`0x3EA8F5C3`, `0x811E354C..0x811E356C`).
5. **Score Shift / Conversion Method 1 (`0x811DCD58`)**: Finds $\min_{r} y_{(r)}$; if negative, shifts all kept scores up (`0x8121EB30` add) to make them non-negative.
6. **Global Class ID Remap (`0x811DD1A0`)**: Maps each surviving local class index `c` through `clf->class_id_lut[c]` (`*+A12[3]`).

### 3.5 Two-Stage Hierarchical Main Routing (`0x811DD1F0`, Jump Table `0x81220C28`) `[VERIFIED]`

`0x811DD1F0` initializes the outer result slots to sentinel **`8`** (`MVK 8, B1` at `0x811DD25A`) and inner result slots to sentinel **`149`** (`MVK 149, B3` at `0x811DD28E` → StVO `999990`):
1. Runs `SRNNormalizeRoi` (`17×17`) → PCA Bank 0 (`0x811E7E00`) → PC Bank 0 (`0x811DD0B0`, `K=8`).
2. Switches on winning outer class `outer ∈ 0..7` via jump table `0x81220C28`:
   - `outer == 0` → **Inner Bank 3** (Static End-of-Restriction, `K=6`)
   - `outer == 1` → IA inner-area re-crop + `SRNNormalizeRoi` → **Inner Bank 1** (Static Speed/Overtake A, `K=17`)
   - `outer == 2` → IA inner-area re-crop + `SRNNormalizeRoi` → **Inner Bank 2** (Static Speed/Overtake B, `K=17`)
   - `outer == 3` → **Inner Bank 6** (LED/VMS End-of-Restriction, `K=5`)
   - `outer == 4` → **Inner Bank 4** (LED/VMS Speed/Overtake Dark-Border, `K=14`)
   - `outer == 5` → **Inner Bank 5** (LED/VMS Speed/Overtake Bright-Border, `K=14`)
   - `outer == 6` / `outer == 7` (Reject) → No inner bank invoked (falls back to outer class / sentinel `149`).

---

## 4. Complete `Sec 15` Classifier Bank Map (`0x81000000..0x81110207`)

### 4.1 All 7 Main Sign 32-bit Classifier Banks (`0x80A37290`, `7 × 0x58` B) `[VERIFIED]`

Common parameters across all 7 main banks: `N_in = 289 (17×17)`, `dtype = int32`, `pca_mode = 'w'`, `pca_shift = 22`, `degree = 2`, `pc_mode = 1`, `thresh = 0.5f`, `S_x = 64`, `S_w0 = 524288`, `S_w1 = 262144`, `S_w2 = 131072`.

| Bank | DDR Slot | Role (`parent_outer`) | `N_eig` / `dim_poly` | $K$ | `eigvec` (size) | `mean` (`0x484` B) | `whiten` | `weights` (size) | `class_id_lut` | DDR `scores` / `radii` |
|---:|---|---|---:|---:|---|---|---|---|---|---|
| **0** | `0x80A37290` | Outer Stage-1 (`-1`) | 40 / 861 | **8** | `0x810AC6D8` (`0xB4A0`) | `0x81106958` | `0x8110E308` | `0x810BEE50` (`0x6BA0`) | `0x8110FC10` | `0x80A55630` / `0x80A55780` |
| **1** | `0x80A372E8` | Inner Static Speed/Overtake A (`1`, IA) | 48 / 1225 | **17** | `0x81091558` (`0xD8C0`) | `0x81107268` | `0x8110E010` | `0x81000000` (`0x14564`) | `0x8110EDC0` | `0x80A55650` / `0x80A557A0` |
| **2** | `0x80A37340` | Inner Static Speed/Overtake B (`2`, IA) | 48 / 1225 | **17** | `0x8109EE18` (`0xD8C0`) | `0x811076F0` | `0x8110E0D0` | `0x81014568` (`0x14564`) | `0x8110EE08` | `0x80A55698` / `0x80A557E8` |
| **3** | `0x80A37398` | Inner Static End-of-Restriction (`0`) | 48 / 1225 | **6** | `0x81083C98` (`0xD8C0`) | `0x81106DE0` | `0x8110DF50` | `0x810B7B78` (`0x72D8`) | `0x8110FEF0` | `0x80A556E0` / `0x80A55830` |
| **4** | `0x80A373F0` | Inner LED/VMS Speed/Overtake Dark (`4`) | 48 / 1225 | **14** | `0x81068B18` (`0xD8C0`) | `0x81106048` | `0x8110DDD0` | `0x81039A68` (`0x10BF8`) | `0x8110F100` | `0x80A556F8` / `0x80A55848` |
| **5** | `0x80A37448` | Inner LED/VMS Speed/Overtake Bright (`5`) | 48 / 1225 | **14** | `0x810763D8` (`0xD8C0`) | `0x811064D0` | `0x8110DE90` | `0x8104A660` (`0x10BF8`) | `0x8110F138` | `0x80A55730` / `0x80A55880` |
| **6** | `0x80A374A0` | Inner LED/VMS End-of-Restriction (`3`) | 48 / 1225 | **5** | `0x8105B258` (`0xD8C0`) | `0x81105BC0` | `0x8110DD10` | `0x810C59F0` (`0x5FB4`) | `0x81110058` | `0x80A55768` / `0x80A558B8` |

Key binary observations (`[VERIFIED]`):
- **Bank 1 vs Bank 2**: In this EU firmware (`F1FT-14F397-BE`), `eigvec`, `mean`, `whiten`, `weights`, and `class_id_lut` of Bank 1 and Bank 2 are **100% byte-for-byte identical** (two outer-stage sub-clusters share the same EU static speed/overtake model).
- **Bank 4 vs Bank 5**: Distinct LED/VMS models — Bank 4's mean patch has a dark border (avg `54.7`) and bright center (`152.7`), whereas Bank 5's mean patch has a bright border (`156.4`) and bright center (`166.0`), with completely distinct `eigvec` and `weights` matrices.
- **Country Bank Switcher (`0x811B7018` → `0x811E3614..0x811E3938`)**: Tracks active bank IDs in `0x80A3A2C0[1..3]` (`0x811B7458`). Bank 1 accepts only `id ∈ {0, 2}`, Bank 2 accepts `id ∈ {0, 3}`, Bank 3 accepts `id ∈ {0, 7}`. Any other positive ID logs `"invalid classifier id"` (`0x8110FF98`) and loads the single compiled EU bank set.

### 4.2 All 7 Supplementary Sign 16-bit Classifier Banks (`0x81220B14`, Cases `0..7`) `[VERIFIED]`

Common parameters across all 7 supplementary banks: `N_in = 288 (12×24)`, `dtype = int16`, `pca_mode = 'w'`, `pca_shift = 23`, `degree = 2`, `pc_mode = 1`, `thresh = 0.5f`, `S_x = 32`, `scores_out = 0x80A566F8`.

| Switch Case(s) | Runtime Active (EU)? | `N_eig` / `dim_poly` | $K$ | `(S_w0, S_w1, S_w2)` | `eigvec` (size) | `mean` (`0x240` B) | `whiten` | `weights` (size) | `class_id_lut` |
|---|---|---:|---:|---|---|---|---|---|---|
| **0 & 3** | **YES** (`0x811DEBA4`, `*0x809A5A60=3`) | 40 / 861 | **9** | `(2^15, 2^17, 2^17)` | `0x810D13A8` (`0x5A00`) | `0x8110B490` | `0x8110EA80` | `0x810F31A8` (`0x3C90`) | `0x8110F8A8` |
| **1** | No (uncalled) | 40 / 861 | **11** | `(2^15, 2^17, 2^17)` | `0x810CB9A8` (`0x5A00`) | `0x8110B010` | `0x8110EA30` | `0x810DC7A8` (`0x4A00`) | `0x8110F298` |
| **2** | No (uncalled) | 32 / 561 | **6** | `(2^15, 2^17, 2^17)` | `0x810E11A8` (`0x4800`) | `0x8110B250` | `0x8110EED0` | `0x810FE270` (`0x1A50`) | `0x8110FF08` |
| **4** | No (uncalled) | 32 / 561 | **10** | `(2^16, 2^16, 2^17)` | `0x810EA1A8` (`0x4800`) | `0x8110B910` | `0x8110EF50` | `0x810F6E38` (`0x2BD8`) | `0x8110F808` |
| **5** | No (uncalled) | 40 / 861 | **6** | `(2^15, 2^16, 2^17)` | `0x810D6DA8` (`0x5A00`) | `0x8110BB50` | `0x8110EAD0` | `0x810F9A10` (`0x285C`) | `0x8110FF20` |
| **6** | No (uncalled) | 32 / 561 | **6** | `(2^16, 2^17, 2^17)` | `0x810EE9A8` (`0x4800`) | `0x8110BD90` | `0x8110EF90` | `0x810FFCC0` (`0x1A50`) | `0x8110FF38` |
| **7** | No (uncalled) | 32 / 561 | **3** | `(2^16, 2^16, 2^17)` | `0x810E59A8` (`0x4800`) | `0x8110B6D0` | `0x8110EF10` | `0x81104018` (`0x0D28`) | `0x81110198` |

> **Reconciliation with Wave 1 (`[VERIFIED]`)**: Wave 1's 13 "class blocks" (`blocks 1–7` = the 7 `eigvec` matrices + `0x240`-stride `mean` templates + `whiten` arrays; `blocks 8–13` = the first 6 `weights` matrices + `class_id_lut`s) are 100% accounted for above. The apparent `18528`-byte gap after `0x810F9A10` (`Case 5 W`, `0x285C` B → `0x810FC26C`) is simply an 8 KiB (`0x2000` B) table at `0x810FC270..0x810FE270` preceding `Case 2 W` (`0x810FE270`).

### 4.3 Zero-Gap Byte Tiling of `Sec 15` (`0x81000000..0x81101710`) `[VERIFIED]`

| Address Range | Size (hex) | Contents |
|---|---:|---|
| `0x81000000..0x81014563` | `0x14564` | Main Bank 1 `weights` (`1225 × 17 × i32`, 4 B pad) |
| `0x81014568..0x81028ACB` | `0x14564` | Main Bank 2 `weights` (`1225 × 17 × i32`) |
| `0x81028ACC..0x81039A67` | `0x10F9C` | `SRFS` autocode table (`0x8119D0E4`) |
| `0x81039A68..0x8104A65F` | `0x10BF8` | Main Bank 4 `weights` (`1225 × 14 × i32`) |
| `0x8104A660..0x8105B257` | `0x10BF8` | Main Bank 5 `weights` (`1225 × 14 × i32`) |
| `0x8105B258..0x810AC6D7` | `0x51480` | Main Banks 6, 4, 5, 3, 1, 2 `eigvec` (`6 × 0xD8C0` B, **0 B gaps**) |
| `0x810AC6D8..0x810B7B77` | `0x0B4A0` | Main Bank 0 `eigvec` (`40 × 289 × i32`) |
| `0x810B7B78..0x810BEE4F` | `0x072D8` | Main Bank 3 `weights` (`1225 × 6 × i32`) |
| `0x810BEE50..0x810C59EF` | `0x06BA0` | Main Bank 0 `weights` (`861 × 8 × i32`) |
| `0x810C59F0..0x810CB9A3` | `0x05FB4` | Main Bank 6 `weights` (`1225 × 5 × i32`, 4 B pad) |
| `0x810CB9A8..0x810DC7A7` | `0x10E00` | Suppl Cases 1, 0/3, 5 `eigvec` (`3 × 0x5A00` B, **0 B gaps**) |
| `0x810DC7A8..0x810E11A7` | `0x04A00` | Suppl Case 1 `weights` (`861 × 11 × i16` + 2 B pad) |
| `0x810E11A8..0x810F31A7` | `0x12000` | Suppl Cases 2, 7, 4, 6 `eigvec` (`4 × 0x4800` B, **0 B gaps**) |
| `0x810F31A8..0x810FC26B` | `0x090C4` | Suppl Cases 0/3 (`0x3C90`), 4 (`0x2BD8`), 5 (`0x285C`) `weights` |
| `0x810FC270..0x810FE26F` | `0x02000` | 8 KiB lookup table (non-classifier) |
| `0x810FE270..0x8110170F` | `0x034A0` | Suppl Cases 2 (`0x1A50`) & 6 (`0x1A50`) `weights` → abuts Country Table at `0x81101710`! |
| `0x81104018..0x81104D3F` | `0x00D28` | Suppl Case 7 `weights` (`561 × 3 × i16` + pad) |
| `0x81105BC0..0x811101A3` | — | Main means (`0x81105BC0..0x81107B73`), Master Main StVO (`0x8110ADB8`, `150×u32`), Suppl means (`0x8110B010..0x8110BFCE`), Circular mask (`0x8110D0D8`), Master Suppl StVO (`0x8110D818`, `56×u32`), Main/Suppl whiten vectors (`0x8110DD10..0x8110EFCF`), Bank `class_id_lut`s (`0x8110EDC0..0x811101A3`) |

---

## 5. End-to-End Trace: Classifier Index → `0x2010 +0x090` (`0x80A52B3C`, `8 × 0x6C` B) `[VERIFIED]`

```
17×17 Normalized Patch ──▶ Bank 0 (PCA>>22, PC K=8) ──▶ outer ∈ 0..7 (sentinel 8)
                                │ (0x81220C28 router; IA crop for outer 1,2)
                                ▼
                           Inner Bank 1..6 (PCA>>22, PC K=17/17/6/14/14/5)
                                │ class_id_lut[c]
                                ▼
                           global_idx ∈ 0..149 (sentinel 149)
                                │
                                ▼
             5-Frame Histogram Tracker (0x811B59F4, validates 0<=inner<150, 0<=outer<=8)
                                │ writes winning (outer, inner, conf) into track B11[0..3]
                                ▼
             SR_BuildResultTable (0x811B4FD8) ──▶ 0x8081E820 ──▶ 0x80A52B3C (0x2010 +0x090)
               ├─ E+0x00 = track_id (*track[0])
               ├─ E+0x04 = confirmed_flag (track[+0x0C48] == 2)
               ├─ E+0x08 = status_bitmask (bit 0: E+0x30>0; bits 5/6: track[+0x358C]==1 or 2)
               ├─ E+0x20 = 0x811F11EC(outer, inner) ──▶ 0x811F1070 ──▶ 0x8110ADB8[inner] (6-digit StVO)
               ├─ E+0x2C = main_conf_f32 (*+B11[3])
               ├─ E+0x30 = 0x811D3760(track[+0x286C]) ──▶ 100000 (all 59 valid suppl) / 100990 / <=0
               ├─ E+0x3C = 0x811D39A0(E+0x30, country_iso, track[+0x2870]) ──▶ gated suppl conf_f32
               └─ E+0x68 = track[+0x0B78]
```

### 5.1 StVO Speed Value Extractor (`0x811F0DB0`) `[VERIFIED]`

Cycle-exact C64x+ emulation of `0x811F0DB0(stvo_code)` across all 150 entries of `0x8110ADB8` proves:
- Static/LED speed limits `274505..274690` / `274506..274691`: returns exact numeric limit (`5..190`; active banks cover **`10, 20, 30, 40, 45, 50, 60, 70, 80, 90, 100, 110, 120, 130`**). Note how M32R also reads `E+0x20 % 1000` (`505..691` for speed, `000/001` for overtake, `200/300` for end-restriction).
- All end-of-speed and end-all-restrictions (`278200/1`, `278300/1`, `278505..278691`, `282000/1`): returns **`999`**.
- All overtaking bans (`276000/1`, `277000/1`), end-overtaking (`280000/1`, `280100/1`, `281000/1`), zone signs (`270100`, `270200`), blue mandatory (`209xxx..222xxx`), rejects (`274990/1`, `278990/1`, `209990`), and sentinel (`999990`): returns **`-1`**.

### 5.2 Supplementary Sign Normalization (`0x811D3760`) & Country Gating (`0x811D39A0`) `[VERIFIED]`

1. **`0x811D3760(raw_suppl_stvo)` → `E+0x30`**:
   - If `raw <= 0`: returns `raw` unchanged (`0` or `-1` = no supplementary sign).
   - If `raw` is any of **59 recognized StVO supplementary codes** (all 56 entries of `0x8110D818`, including `100990`, plus 3 adjacent codes): returns **`100000`** (generic "additional sign present" — matching Ford Focus Mk3.5 IPC's single conditional-plate icon).
   - Otherwise (any unrecognized positive code): returns **`100990`** (reject).
2. **`0x811D39A0(suppl_code, country_iso, raw_conf)` → `E+0x3C`**:
   Maps `suppl_code` to a 1-bit category flag `B4` and `country_iso` (ISO 3166-1 numeric) to an allowed bitmask `B5`, returning `raw_conf` if `(B4 & B5) != 0` else `0.0f`:
   - **Sign bit assignments**: `bit 0 = 100010`, `bit 1 = 100020`, `bit 4 = 100600`, `bit 5 = 100601`, `bit 6 = 104030`, `bit 7 = 104230`, `bit 8 = 104231`, `bit 9 = 104233`, `bit 11 = 104810`, `bit 12 = 104811`, `bit 13 = 104812`, `bit 14 = 104913`, `bit 15 = 105235`, `bit 16 = 105236`, **`bit 19 = 100000`**, **`bit 20 = 100990`**.
   - **Country bitmasks (`B5`)**:

| ISO | Country | Mask (`B5`) | Allowed StVO Codes (before `0x811D3760` collapse) | Allows Collapsed `100000` (bit 19)? |
|---:|---|---|---|---|
| `40` | Austria (AT) | `0x0001A002` | `100020, 104812, 105235, 105236` | No (`E+0x3C = 0.0f`) |
| `56` | Belgium (BE) | `0x00008002` | `100020, 105235` | No (`E+0x3C = 0.0f`) |
| `250` | France (FR) | `0x0000A002` | `100020, 104812, 105235` | No (`E+0x3C = 0.0f`) |
| `276` | Germany (DE) | `0x0001A042` | `100020, 104030, 104812, 105235, 105236` | No (`E+0x3C = 0.0f`) |
| `380` | Italy (IT) | `0x00082000` | `100000, 104812` | **Yes** (`E+0x3C = raw_conf`) |
| `442` | Luxembourg (LU) | `0x0000A002` | `100020, 104812, 105235` | No (`E+0x3C = 0.0f`) |
| `620` | Portugal (PT) | `0x00000003` | `100010, 100020` | No (`E+0x3C = 0.0f`) |
| `724` | Spain (ES) | `0x00000003` | `100010, 100020` | No (`E+0x3C = 0.0f`) |
| *Other* | Default (GB, NL, CH, US, etc.) | `0xFFFFFFFF` | All mapped bits | **Yes** (`E+0x3C = raw_conf`) |

*(Note: Even when `E+0x3C` is gated to `0.0f`, `E+0x30` still holds `100000` and `E+0x08` bit 0 is still set whenever `E+0x30 > 0` at `0x811B5396..0x811B53B4`.)*

---

## 6. Complete Semantic Class ID Tables `[VERIFIED]`

### 6.1 Main Bank 0 — Outer Stage-1 Classifier (`K = 8`, LUT `0x8110FC10`)

| Raw `c` | LUT Output (`outer`) | Fallback StVO (`0x811F1070`) | Routed Inner Bank (`0x81220C28`) | Semantic Role |
|---:|---:|---:|---|---|
| 0 | 0 | `801000` | Inner Bank 3 | Static end-of-restriction |
| 1 | 1 | `802000` | Inner Bank 1 (IA crop) | Static speed limit / overtaking ban (cluster A) |
| 2 | 2 | `803000` | Inner Bank 2 (IA crop) | Static speed limit / overtaking ban (cluster B) |
| 3 | 3 | `804000` | Inner Bank 6 | LED/VMS end-of-restriction |
| 4 | 4 | `805000` | Inner Bank 4 | LED/VMS speed / overtaking (dark border) |
| 5 | 5 | `806000` | Inner Bank 5 | LED/VMS speed / overtaking (bright border) |
| 6 | 6 | `807000` | None | Unmapped outer class 6 |
| 7 | 7 | `800990` | None | **Reject / Background** (`rej_radius × 0.33`) |

### 6.2 Main Banks 1 & 2 — Static Speed Limit & Overtaking (`K = 17`, LUTs `0x8110EDC0` & `0x8110EE08`)

| Raw `c` | Global `idx` | StVO (`0x8110ADB8`) | `0x811F0DB0` Val | Semantic Sign (Static) |
|---:|---:|---:|---:|---|
| 0 | 1 | `274510` | 10 | Speed limit 10 (km/h or mph per country) |
| 1 | 3 | `274520` | 20 | Speed limit 20 |
| 2 | 5 | `274530` | 30 | Speed limit 30 |
| 3 | 7 | `274540` | 40 | Speed limit 40 |
| 4 | 8 | `274545` | 45 | Speed limit 45 |
| 5 | 9 | `274550` | 50 | Speed limit 50 |
| 6 | 11 | `274560` | 60 | Speed limit 60 |
| 7 | 13 | `274570` | 70 | Speed limit 70 |
| 8 | 15 | `274580` | 80 | Speed limit 80 |
| 9 | 17 | `274590` | 90 | Speed limit 90 |
| 10 | 19 | `274600` | 100 | Speed limit 100 |
| 11 | 20 | `274610` | 110 | Speed limit 110 |
| 12 | 21 | `274620` | 120 | Speed limit 120 |
| 13 | 22 | `274630` | 130 | Speed limit 130 |
| 14 | 29 | `276000` | -1 | No overtaking (all vehicles, StVO 276) |
| 15 | 30 | `277000` | -1 | No overtaking for HGVs (StVO 277) |
| 16 | 31 | `274990` | -1 | **Reject / Background** (`rej_radius × 0.33`) |

*(Note: Speed units km/h vs mph are not encoded in the classifier bank; UK/mph interpretation is applied downstream from the country table `0x81101710` and M32R/IPC settings.)*

### 6.3 Main Banks 4 & 5 — LED / VMS Speed Limit & Overtaking (`K = 14`, LUTs `0x8110F100` & `0x8110F138`)

| Raw `c` | Global `idx` | StVO (`0x8110ADB8`) | `0x811F0DB0` Val | Semantic Sign (LED / VMS) |
|---:|---:|---:|---:|---|
| 0 | 37 | `274531` | 30 | LED Speed limit 30 |
| 1 | 39 | `274541` | 40 | LED Speed limit 40 |
| 2 | 41 | `274551` | 50 | LED Speed limit 50 |
| 3 | 43 | `274561` | 60 | LED Speed limit 60 |
| 4 | 45 | `274571` | 70 | LED Speed limit 70 |
| 5 | 47 | `274581` | 80 | LED Speed limit 80 |
| 6 | 49 | `274591` | 90 | LED Speed limit 90 |
| 7 | 51 | `274601` | 100 | LED Speed limit 100 |
| 8 | 52 | `274611` | 110 | LED Speed limit 110 |
| 9 | 53 | `274621` | 120 | LED Speed limit 120 |
| 10 | 54 | `274631` | 130 | LED Speed limit 130 |
| 11 | 61 | `276001` | -1 | LED No overtaking (StVO 276) |
| 12 | 62 | `277001` | -1 | LED No overtaking HGV (StVO 277) |
| 13 | 63 | `274991` | -1 | **LED Reject / Background** (`rej_radius × 0.33`) |

### 6.4 Main Bank 3 (Static End-of-Restriction, `K = 6`, LUT `0x8110FEF0`) & Bank 6 (LED End-of-Restriction, `K = 5`, LUT `0x81110058`)

| Raw `c` | Bank 3 `idx` / StVO (`0x811F0DB0`) | Bank 3 Semantic (Static) | Bank 6 `idx` / StVO (`0x811F0DB0`) | Bank 6 Semantic (LED/VMS) |
|---:|---|---|---|---|
| 0 | `130` / `278200` (`999`) | End of speed limit (generic 2-digit, StVO 278) | `133` / `278201` (`999`) | LED End of speed limit (generic 2-digit) |
| 1 | `131` / `278300` (`999`) | End of speed limit (generic 3-digit, StVO 278) | `134` / `278301` (`999`) | LED End of speed limit (generic 3-digit) |
| 2 | `132` / `280100` (`-1`) | End of no-overtaking (generic, StVO 280) | `135` / `280101` (`-1`) | LED End of no-overtaking |
| 3 | `95` / `282000` (`999`) | End of all restrictions (StVO 282) | `128` / `282001` (`999`) | LED End of all restrictions |
| 4 | `148` / `270200` (`-1`) | End of zone (StVO 270.2 / 274.2) | `129` / `278991` (`-1`) | **LED End Reject / Background** (`×0.33`) |
| 5 | `96` / `278990` (`-1`) | **Static End Reject / Background** (`×0.33`) | — | — |

### 6.5 Active Supplementary Sign Bank — Cases 0 & 3 (`K = 9`, LUT `0x8110F8A8`, Active in EU Build)

| Raw `c` | Suppl Table `idx` | StVO (`0x8110D818`) | Semantic Supplementary Sign `[HYPOTHESIS: VZ-Katalog labels]` | Normalized `E+0x30` (`0x811D3760`) |
|---:|---:|---:|---|---:|
| 0 | 2 | `100020` | Arrow right / exit lane (`VZ 1000-20`) | `100000` |
| 1 | 38 | `104812` | HGV / trucks (`VZ 1048-12`) | `100000` |
| 2 | 52 | `105235` | Wet road / *"Bei Nässe"* (`VZ 1052-35` / `1053-35`) | `100000` |
| 3 | 53 | `105236` | Snow / ice (`VZ 1052-36`) | `100000` |
| 4 | 30 | `104030` | Time restriction (`VZ 1040-30`) | `100000` |
| 5 | 12 | `100600` | Hazard / slippery subplate (`VZ 1006-xx`) | `100000` |
| 6 | 13 | `100601` | Hazard / subplate variant 1 | `100000` |
| 7 | 14 | `100602` | Hazard / subplate variant 2 | `100000` |
| 8 | 55 | `100990` | **Reject / Background** | `100000` (if non-zero raw) |

Other compiled (inactive in EU) supplementary bank LUTs (`[VERIFIED]`):
- **Case 1 (`K=11`, `0x8110F298`)**: `[2,13,14,15,38,39,40,52,53,4,55]` → `[100020, 100601, 100602, 100603, 104812, 104813, 104814, 105235, 105236, 100130, 100990]`
- **Case 2 (`K=6`, `0x8110FF08`)**: `[2,52,13,14,28,55]` → `[100020, 105235, 100601, 100602, 100650, 100990]`
- **Case 4 (`K=10`, `0x8110F808`)**: `[2,3,38,50,52,12,13,14,28,55]` → `[100020, 100021, 104812, 105230, 105235, 100600, 100601, 100602, 100650, 100990]`
- **Case 5 (`K=6`, `0x8110FF20`)**: `[38,53,13,14,15,55]` → `[104812, 105236, 100601, 100602, 100603, 100990]`
- **Case 6 (`K=6`, `0x8110FF38`)**: `[2,38,52,13,28,55]` → `[100020, 104812, 105235, 100601, 100650, 100990]`
- **Case 7 (`K=3`, `0x81110198`)**: `[0,3,55]` → `[100010, 100021, 100990]`

### 6.6 Master Reference Tables (Full Range Summary) `[VERIFIED]`

Complete entry-by-entry arrays are stored in [`dsp_sr_classes.json`](file:///D:/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/dsp_sr_classes.json) under `class_id_map.main_master_stvo_table` (`150` entries) and `class_id_map.suppl_master_stvo_table` (`56` entries):

- **Main Sign Master Table (`0x8110ADB8`, `150 × u32`)**:
  - `0..28`: Static speed limits `274505..274600` (step 5) & `274610..274690` (step 10)
  - `29..31`: `276000` (No Overtaking), `277000` (No Overtaking HGV), `274990` (Static Speed Reject)
  - `32..60`: LED/VMS speed limits `274506..274601` (step 5) & `274611..274691` (step 10)
  - `61..63`: `276001` (LED No Overtaking), `277001` (LED No Overtaking HGV), `274991` (LED Speed Reject)
  - `64..92`: Static end-of-speed `278505..278690`
  - `93..96`: `280000` (End No-Overtaking), `281000` (End No-Overtaking HGV), `282000` (End All), `278990` (Static End Reject)
  - `97..125`: LED/VMS end-of-speed `278506..278691`
  - `126..129`: `280001`, `281001`, `282001`, `278991` (LED End Reject)
  - `130..135`: Generic end signs — static `278200, 278300, 280100`; LED `278201, 278301, 280101`
  - `136..146`: Blue mandatory signs — `209100, 209200, 209300, 211100, 211200, 214100, 214200, 215000, 222100, 222200, 209990`
  - `147..149`: `270100` (Zone Start), `270200` (Zone End), `999990` (Invalid/Sentinel)
- **Supplementary Sign Master Table (`0x8110D818`, `56 × u32`)**:
  - `0..5`: Arrows & distance (`100010, 100011, 100020, 100021, 100130, 100131`)
  - `6..11`: Distance/length variants (`100430..100435`)
  - `12..29`: Hazard/subplate/road-condition (`100600..100603, 100628..100639, 100650, 100730`)
  - `30..33`: Time restrictions (`104030, 104230, 104231, 104233`)
  - `34..49`: Vehicle/HGV/trailer classes (`104611, 104612, 104810..104819, 104910..104913`)
  - `50..54`: Weather & misc (`105230, 105231, 105235, 105236, 106030`)
  - `55`: Reject/Background (`100990`)
