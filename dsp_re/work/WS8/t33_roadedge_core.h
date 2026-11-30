#ifndef T33_ROADEDGE_CORE_H
#define T33_ROADEDGE_CORE_H

#include <stdint.h>

/*
 * T3.3 Road-Edge Fallback Core Algorithm (shared between TI C64x+ DSP & Host GCC testpad)
 *
 * Design invariants:
 *   - Zero floating-point arithmetic (zero TI RTS helper dependencies on C64x+).
 *   - Zero runtime integer division helpers (uses precomputed Q18 row scales + inline udiv32).
 *   - Zero dynamic allocation, zero static writable globals in 0x81xxxxxx.
 *   - Strict safety guardrails:
 *       1. Never overwrites a live stock painted lane boundary.
 *       2. Inactive during camera blockage or construction/ambiguous suppression.
 *       3. Validates raw_img_ptr against verified 7-buffer CCDC DDR2 ring [0x80000E00..0x804D29FF].
 *       4. Requires >= 10 geometrically & polarity-consistent asphalt->shoulder step rows.
 *       5. Enforces realistic lane width [1.80 m .. 4.80 m], lateral bounds, heading bounds.
 *       6. Emits MarkerType = 7 (road-edge), side conf = 60.0f (level 2 in M32R 3A948),
 *          combined quality = 0.60f (strictly below stock painted 90..100 / 1.0f).
 */

/* Verified 35-word (0x8C B) IPMA DSP -> M32R lane output structure (WS6 §3, 0x80A52610) */
typedef struct {
    uint32_t lat_offset_f32;       /* +0x00 [0]  float: (d_right - d_left)/2, m       */
    uint32_t heading_f32;          /* +0x04 [1]  float: Lane heading angle, rad       */
    uint32_t heading_sideA_f32;    /* +0x08 [2]  float: Left boundary heading, rad    */
    uint32_t heading_sideB_f32;    /* +0x0C [3]  float: Right boundary heading, rad   */
    uint32_t pitch_f32;            /* +0x10 [4]  float: Camera pitch angle, rad       */
    uint32_t curv_c0_f32;          /* +0x14 [5]  float: Lane curvature C0, 1/m        */
    uint32_t curv_sideA_f32;       /* +0x18 [6]  float: Left curvature C0, 1/m        */
    uint32_t curv_sideB_f32;       /* +0x1C [7]  float: Right curvature C0, 1/m       */
    uint32_t curv_rate_c1_f32;     /* +0x20 [8]  float: Combined curvature rate, 1/m2 */
    uint32_t curv_rate_sideA_f32;  /* +0x24 [9]  float: Left curvature rate, 1/m2     */
    uint32_t curv_rate_sideB_f32;  /* +0x28 [10] float: Right curvature rate, 1/m2    */
    uint32_t lane_width_f32;       /* +0x2C [11] float: d_left + d_right, m           */
    uint32_t view_range_sideA_f32; /* +0x30 [12] float: Left lookahead, m             */
    uint32_t view_range_sideB_f32; /* +0x34 [13] float: Right lookahead, m            */
    uint32_t comb_quality_f32;     /* +0x38 [14] float: Combined quality 0.0..1.0     */
    uint32_t conf_left_f32;        /* +0x3C [15] float: Left confidence 0..100        */
    uint32_t conf_right_f32;       /* +0x40 [16] float: Right confidence 0..100       */
    uint32_t lat_vel_f32;          /* +0x44 [17] float: d(lat_offset)/dt, m/s         */
    uint32_t lane_valid;           /* +0x48 [18] 0/1 any boundary valid               */
    uint32_t lane_crossing;        /* +0x4C [19] 0=none, 1=left, 2=right              */
    uint32_t adj_left_valid;       /* +0x50 [20] Adjacent left lane valid 0/1         */
    uint32_t adj_right_valid;      /* +0x54 [21] Adjacent right lane valid 0/1        */
    uint32_t adj_left_width_f32;   /* +0x58 [22] float: Adjacent left lane width, m   */
    uint32_t adj_right_width_f32;  /* +0x5C [23] float: Adjacent right lane width, m  */
    uint32_t color_left;           /* +0x60 [24] 1 = white                            */
    uint32_t color_right;          /* +0x64 [25] 1 = white                            */
    uint32_t left_valid;           /* +0x68 [26] Left boundary valid 0/1              */
    uint32_t right_valid;          /* +0x6C [27] Right boundary valid 0/1             */
    uint32_t type_left;            /* +0x70 [28] Marker type {0..7, 9=virtual}        */
    uint32_t type_right;           /* +0x74 [29] Marker type {0..7, 9=virtual}        */
    uint32_t suppress_state;       /* +0x78 [30] 0 or 2 (construction/ambiguous)      */
    uint32_t blockage_state;       /* +0x7C [31] 0=clear, 1=partial, 2=blocked, 3     */
    uint32_t extra_a_f32;          /* +0x80 [32] LaneDetectionOutput[13]              */
    uint32_t extra_b_f32;          /* +0x84 [33] LaneDetectionOutput[12]              */
    uint32_t reserved_pad;         /* +0x88 [34] Unwritten by 0x811E5514              */
} ipma_lane_out_t;

/* 64-byte live telemetry/debug block at DDR2 0x80A70000 (cache-flushed via BCACHE_wbInv) */
typedef struct {
    uint32_t magic;            /* [0]  0x54333321 ("T33!")                          */
    uint32_t frame_cnt;        /* [1]  Total hooked frames                          */
    uint32_t raw_img_ptr_lo;   /* [2]  Captured raw_img_ptr (low 32 bits)           */
    uint32_t out_ptr_lo;       /* [3]  Captured out_ptr (low 32 bits)               */
    uint32_t status_flags;     /* [4]  bits0..3 active/fb, 4..7 skip, 8..15 L, 16..23 R */
    uint32_t version;          /* [5]  0x00030300 (v3.3.0)                          */
    uint32_t fb_left_hits;     /* [6]  Cumulative left road-edge fallback frames    */
    uint32_t fb_right_hits;    /* [7]  Cumulative right road-edge fallback frames   */
    uint32_t last_d_left_q10;  /* [8]  Last detected left distance (Q10 m)          */
    uint32_t last_d_right_q10; /* [9]  Last detected right distance (Q10 m)         */
    uint32_t last_width_q10;   /* [10] Last resulting lane width (Q10 m)            */
    uint32_t last_asph_mean;   /* [11] Last asphalt center mean (10-bit LSB)        */
    uint32_t last_asph_mad;    /* [12] Last asphalt center MAD (10-bit LSB)         */
    uint32_t bad_ptr_cnt;      /* [13] Invalid/NULL raw_img_ptr counter             */
    uint32_t out_types_packed; /* [14] typeL | (typeR<<8) | (lane_valid<<16)        */
    uint32_t reserved;         /* [15] 0                                            */
} t33_debug_t;

/* Constants */
#define T33_MAGIC               0x54333321u
#define T33_VERSION             0x00030300u

#define T33_IMG_W               752
#define T33_IMG_H               480
#define T33_CX                  376
#define T33_Y_HOR               210
#define T33_FRAME_BYTES         0x000B0400u /* 752 * 480 * 2 */
#define T33_CCDC_RING_START     0x80000E00u
#define T33_CCDC_RING_END_EXCL  0x804D2A00u /* 7 buffers: 0x80000E00..0x804D29FF */
#define T33_CCDC_MAX_FRAME_PTR  (T33_CCDC_RING_END_EXCL - T33_FRAME_BYTES) /* 0x80422600 */

#define T33_N_ROWS              16
#define T33_MIN_INLIER_ROWS     10

#define T33_F32_ZERO            0x00000000u
#define T33_F32_CONF_MIN_STOCK  0x41700000u /* 15.0f (M32R 3A948 lowest valid tier) */
#define T33_F32_CONF_FALLBACK   0x42700000u /* 60.0f (moderate tier 2, < stock 90..100) */
#define T33_F32_QUAL_FALLBACK   0x3F19999Au /* 0.60f combined quality */
#define T33_MARKER_ROAD_EDGE    7u

/* Geometric safety limits in Q10 meters (1024 = 1.0 m) / Q10 radians */
#define T33_MIN_LANE_W_Q10      1843  /* 1.80 m */
#define T33_MAX_LANE_W_Q10      4915  /* 4.80 m */
#define T33_MIN_SIDE_D_Q10      717   /* 0.70 m */
#define T33_MAX_SIDE_D_Q10      2662  /* 2.60 m */
#define T33_MAX_HEADING_Q10     154   /* 0.15 rad (~8.6 deg) */
#define T33_INLIER_TOL_Q10      256   /* 0.25 m residual tolerance */

/* Skip reasons in debug->status_flags bits[7:4] */
#define T33_SKIP_NONE           0u
#define T33_SKIP_BOTH_OK        1u
#define T33_SKIP_BLOCK_SUPP     2u
#define T33_SKIP_BAD_IMG_PTR    3u
#define T33_SKIP_NO_EDGE        4u

/*
 * 16 scanlines: y_r = 268 + r*10 (dy_r = y_r - 210 = 58..208)
 * k_px_to_q10[r] = round(1.40 * 1024 * 256 / dy_r) = round(367001.6 / dy_r)
 *   -> d_q10 = (dx_px * k_px_to_q10[r]) >> 8
 * k_z_q10[r]     = round(1400 * 1024 / dy_r) = round(1433600 / dy_r)
 */
static const int16_t k_t33_row_y[T33_N_ROWS] = {
    268, 278, 288, 298, 308, 318, 328, 338,
    348, 358, 368, 378, 388, 398, 408, 418
};

static const int16_t k_t33_px_to_q10_s8[T33_N_ROWS] = {
    6328, 5397, 4705, 4170, 3745, 3398, 3110, 2867,
    2659, 2480, 2323, 2185, 2062, 1952, 1854, 1764
};

static const int16_t k_t33_z_q10[T33_N_ROWS] = {
    24717, 21082, 18379, 16291, 14629, 13274, 12149, 11200,
    10388,  9686,  9073,  8533,  8054,  7626,  7240,  6892
};

/* Inline restoring unsigned 32-bit divider (zero RTS symbol dependency) */
static inline uint32_t t33_udiv32(uint32_t num, uint32_t den)
{
    uint32_t q = 0u;
    uint32_t r = 0u;
    int i;
    if (den == 0u) {
        return 0u;
    }
    for (i = 31; i >= 0; --i) {
        r = (r << 1) | ((num >> (uint32_t)i) & 1u);
        if (r >= den) {
            r -= den;
            q |= (1u << (uint32_t)i);
        }
    }
    return q;
}

static inline int32_t t33_sdiv32(int32_t num, int32_t den)
{
    uint32_t neg = 0u;
    uint32_t un, ud, uq;
    if (den == 0) {
        return 0;
    }
    if (num < 0) {
        neg ^= 1u;
        un = 0u - (uint32_t)num;
    } else {
        un = (uint32_t)num;
    }
    if (den < 0) {
        neg ^= 1u;
        ud = 0u - (uint32_t)den;
    } else {
        ud = (uint32_t)den;
    }
    uq = t33_udiv32(un, ud);
    return neg ? (int32_t)(0u - uq) : (int32_t)uq;
}

/* Exact Q10 signed fixed-point -> IEEE-754 binary32 bit pattern (zero RTS float deps) */
static inline uint32_t t33_q10_to_f32_bits(int32_t q10)
{
    uint32_t sign = 0u;
    uint32_t mag;
    int msb = 0;
    uint32_t tmp;
    uint32_t exp;
    uint32_t mant;

    if (q10 == 0) {
        return 0u;
    }
    if (q10 < 0) {
        sign = 0x80000000u;
        mag = 0u - (uint32_t)q10;
    } else {
        mag = (uint32_t)q10;
    }

    tmp = mag;
    while (tmp > 1u) {
        tmp >>= 1;
        msb++;
    }

    exp = (uint32_t)(127 + msb - 10);
    if (msb <= 23) {
        mant = (mag << (uint32_t)(23 - msb)) & 0x007FFFFFu;
    } else {
        mant = (mag >> (uint32_t)(msb - 23)) & 0x007FFFFFu;
    }
    return sign | (exp << 23) | mant;
}

/* Exact IEEE-754 binary32 bit pattern -> Q10 signed fixed-point (zero RTS float deps) */
static inline int32_t t33_f32_bits_to_q10(uint32_t bits)
{
    uint32_t sign = bits & 0x80000000u;
    int32_t exp = (int32_t)((bits >> 23) & 0xFFu) - 127;
    uint32_t mant;
    int32_t shift;
    uint32_t mag;

    if (exp < -10) {
        return 0;
    }
    if (exp > 19) {
        return sign ? -0x3FFFFFFF : 0x3FFFFFFF;
    }
    mant = (bits & 0x007FFFFFu) | 0x00800000u;
    shift = 13 - exp;
    if (shift >= 0) {
        mag = mant >> (uint32_t)shift;
    } else {
        mag = mant << (uint32_t)(-shift);
    }
    return sign ? (int32_t)(0u - mag) : (int32_t)mag;
}

static inline int32_t t33_iabs(int32_t v)
{
    return (v < 0) ? -v : v;
}

static inline int32_t t33_stock_side_ok(uint32_t valid, uint32_t conf_f32, uint32_t type)
{
    /* IEEE-754 positive float bit order matches numeric order: conf >= 15.0f */
    if (valid == 0u) {
        return 0;
    }
    if (type == 0u || type == 9u) {
        return 0;
    }
    if ((conf_f32 & 0x80000000u) != 0u) {
        return 0;
    }
    return (conf_f32 >= T33_F32_CONF_MIN_STOCK) ? 1 : 0;
}

typedef struct {
    int32_t valid;
    int32_t inliers;
    int32_t d0_q10;         /* Lateral distance at z=0 (ego axle), Q10 m (positive magnitude) */
    int32_t heading_q10;    /* Road-edge slope dd/dz (signed Q10 rad, + = curves left)        */
    int32_t max_z_q10;      /* Furthest inlier lookahead distance, Q10 m                      */
} t33_edge_fit_t;

/*
 * Robust fixed-point line fit over candidate (z_q10, d_q10, sign) detections.
 * Enforces:
 *   - >= 10 inlier rows within +/- 0.25 m residual
 *   - >= 80% polarity consistency (same contrast sign: bright shoulder OR dark shoulder)
 *   - d0 in [0.70 m .. 2.60 m], |heading| <= 0.15 rad
 */
static void t33_fit_edge_side(
    const int32_t *d_arr,
    const int8_t  *sgn_arr,
    int32_t        is_right,
    t33_edge_fit_t *fit)
{
    int32_t raw_cnt = 0;
    int32_t pos_cnt = 0;
    int32_t neg_cnt = 0;
    int8_t  dom_sgn;
    int32_t sum_d = 0;
    int32_t sum_z = 0;
    int32_t mean_d, mean_z;
    int32_t num_s = 0, den_s = 0;
    int32_t slope_q10 = 0;
    int32_t d0_q10;
    int32_t inliers = 0;
    int32_t max_z = 0;
    int r;

    fit->valid = 0;
    fit->inliers = 0;
    fit->d0_q10 = 0;
    fit->heading_q10 = 0;
    fit->max_z_q10 = 0;

    for (r = 0; r < T33_N_ROWS; ++r) {
        if (sgn_arr[r] > 0) {
            pos_cnt++;
            raw_cnt++;
        } else if (sgn_arr[r] < 0) {
            neg_cnt++;
            raw_cnt++;
        }
    }
    if (raw_cnt < T33_MIN_INLIER_ROWS) {
        return;
    }

    /* Polarity consistency: dominant contrast direction must have >= 10 rows & >= 80% share */
    dom_sgn = (pos_cnt >= neg_cnt) ? (int8_t)1 : (int8_t)-1;
    {
        int32_t dom_cnt = (pos_cnt >= neg_cnt) ? pos_cnt : neg_cnt;
        if (dom_cnt < T33_MIN_INLIER_ROWS || (dom_cnt * 5) < (raw_cnt * 4)) {
            return;
        }
    }

    /* Pass 1: mean (z, d) over dominant-polarity rows */
    raw_cnt = 0;
    for (r = 0; r < T33_N_ROWS; ++r) {
        if (sgn_arr[r] == dom_sgn) {
            sum_d += d_arr[r];
            sum_z += (int32_t)k_t33_z_q10[r];
            raw_cnt++;
        }
    }
    mean_d = t33_sdiv32(sum_d, raw_cnt);
    mean_z = t33_sdiv32(sum_z, raw_cnt);

    /* Pass 1 OLS slope dd/dz (scaled down by >> 4 to keep products well inside signed 32-bit) */
    for (r = 0; r < T33_N_ROWS; ++r) {
        if (sgn_arr[r] == dom_sgn) {
            int32_t dz = ((int32_t)k_t33_z_q10[r] - mean_z) >> 4;
            int32_t dd = (d_arr[r] - mean_d) >> 2;
            num_s += dz * dd;
            den_s += dz * dz;
        }
    }
    if (den_s > 64) {
        /* slope_q10 = (dd/dz)*1024; since num_s = sum((dz/16)*(dd/4)), ratio = 4 * dd/dz -> *256 */
        slope_q10 = t33_sdiv32(num_s * 256, den_s);
    }

    /* Clamp initial slope before inlier voting */
    if (slope_q10 > 300) slope_q10 = 300;
    if (slope_q10 < -300) slope_q10 = -300;

    /* Pass 2: count inliers and refit strictly on inliers */
    {
        int32_t in_sum_d = 0;
        int32_t in_sum_z = 0;
        for (r = 0; r < T33_N_ROWS; ++r) {
            if (sgn_arr[r] == dom_sgn) {
                int32_t dz = (int32_t)k_t33_z_q10[r] - mean_z;
                int32_t pred = mean_d + ((slope_q10 * (dz >> 2)) >> 8);
                if (t33_iabs(d_arr[r] - pred) <= T33_INLIER_TOL_Q10) {
                    inliers++;
                    in_sum_d += d_arr[r];
                    in_sum_z += (int32_t)k_t33_z_q10[r];
                    if ((int32_t)k_t33_z_q10[r] > max_z) {
                        max_z = (int32_t)k_t33_z_q10[r];
                    }
                }
            }
        }
        fit->inliers = inliers;
        if (inliers < T33_MIN_INLIER_ROWS) {
            return;
        }

        mean_d = t33_sdiv32(in_sum_d, inliers);
        mean_z = t33_sdiv32(in_sum_z, inliers);
        num_s = 0;
        den_s = 0;
        for (r = 0; r < T33_N_ROWS; ++r) {
            if (sgn_arr[r] == dom_sgn) {
                int32_t dz_full = (int32_t)k_t33_z_q10[r] - mean_z;
                int32_t pred = mean_d + ((slope_q10 * (dz_full >> 2)) >> 8);
                if (t33_iabs(d_arr[r] - pred) <= T33_INLIER_TOL_Q10) {
                    int32_t dz = dz_full >> 4;
                    int32_t dd = (d_arr[r] - mean_d) >> 2;
                    num_s += dz * dd;
                    den_s += dz * dz;
                }
            }
        }
        if (den_s > 64) {
            slope_q10 = t33_sdiv32(num_s * 256, den_s);
        }
    }

    /* Project back to ego reference plane z = 0: d0 = mean_d - slope * mean_z */
    d0_q10 = mean_d - ((slope_q10 * (mean_z >> 2)) >> 8);

    /* Hard geometric validity bounds */
    if (d0_q10 < T33_MIN_SIDE_D_Q10 || d0_q10 > T33_MAX_SIDE_D_Q10) {
        return;
    }
    if (t33_iabs(slope_q10) > T33_MAX_HEADING_Q10) {
        return;
    }

    fit->valid = 1;
    fit->d0_q10 = d0_q10;
    /* Right edge moving outward (+dd/dz) corresponds to negative heading; left outward -> +heading */
    fit->heading_q10 = is_right ? -slope_q10 : slope_q10;
    fit->max_z_q10 = max_z;
}

/*
 * Core T3.3 road-edge fallback step.
 * `img` MUST already be validated (non-NULL; on DSP also within CCDC ring bounds).
 * Updates `out` ONLY for missing side(s) if all safety gates pass.
 */
static void t33_roadedge_process(
    ipma_lane_out_t *out,
    const uint16_t  *img,
    uint32_t         img_ptr_valid,
    uint32_t         raw_img_ptr_lo,
    uint32_t         out_ptr_lo,
    t33_debug_t     *dbg)
{
    int32_t stock_l_ok;
    int32_t stock_r_ok;
    uint32_t skip_reason = T33_SKIP_NONE;
    uint32_t fb_l = 0u;
    uint32_t fb_r = 0u;
    int32_t d_left_rows[T33_N_ROWS];
    int32_t d_right_rows[T33_N_ROWS];
    int8_t  sgn_left[T33_N_ROWS];
    int8_t  sgn_right[T33_N_ROWS];
    t33_edge_fit_t fit_l;
    t33_edge_fit_t fit_r;
    int32_t asph_mean_acc = 0;
    int32_t asph_mad_acc = 0;
    int32_t asph_rows_ok = 0;
    int r;

    /* Initialize / increment persistent telemetry block */
    if (dbg->magic != T33_MAGIC) {
        dbg->magic = T33_MAGIC;
        dbg->frame_cnt = 1u;
        dbg->fb_left_hits = 0u;
        dbg->fb_right_hits = 0u;
        dbg->bad_ptr_cnt = 0u;
        dbg->last_d_left_q10 = 0u;
        dbg->last_d_right_q10 = 0u;
        dbg->last_width_q10 = 0u;
        dbg->last_asph_mean = 0u;
        dbg->last_asph_mad = 0u;
    } else {
        dbg->frame_cnt++;
    }
    dbg->raw_img_ptr_lo = raw_img_ptr_lo;
    dbg->out_ptr_lo = out_ptr_lo;
    dbg->version = T33_VERSION;
    dbg->reserved = 0u;

    fit_l.valid = 0; fit_l.inliers = 0; fit_l.d0_q10 = 0; fit_l.heading_q10 = 0; fit_l.max_z_q10 = 0;
    fit_r.valid = 0; fit_r.inliers = 0; fit_r.d0_q10 = 0; fit_r.heading_q10 = 0; fit_r.max_z_q10 = 0;

    if (out == (ipma_lane_out_t *)0) {
        dbg->bad_ptr_cnt++;
        dbg->status_flags = (T33_SKIP_BAD_IMG_PTR << 4);
        dbg->out_types_packed = 0u;
        return;
    }

    stock_l_ok = t33_stock_side_ok(out->left_valid, out->conf_left_f32, out->type_left);
    stock_r_ok = t33_stock_side_ok(out->right_valid, out->conf_right_f32, out->type_right);

    /* Gate 1: Both stock painted lanes already valid -> strictly pass-through */
    if (stock_l_ok && stock_r_ok) {
        skip_reason = T33_SKIP_BOTH_OK;
        goto finish_telemetry;
    }

    /* Gate 2: Blockage or construction/ambiguous suppression active -> abort */
    if (out->blockage_state != 0u || out->suppress_state != 0u) {
        skip_reason = T33_SKIP_BLOCK_SUPP;
        goto finish_telemetry;
    }

    /* Gate 3: Raw image pointer validation */
    if (!img_ptr_valid || img == (const uint16_t *)0) {
        dbg->bad_ptr_cnt++;
        skip_reason = T33_SKIP_BAD_IMG_PTR;
        goto finish_telemetry;
    }

    /* Scan 16 horizontal rows in road ROI (y = 268..418, step 10) */
    for (r = 0; r < T33_N_ROWS; ++r) {
        const uint16_t *row = img + ((int32_t)k_t33_row_y[r] * T33_IMG_W);
        int32_t dy = (int32_t)k_t33_row_y[r] - T33_Y_HOR;
        int32_t half_core = (dy * 3) >> 3;
        int32_t sum = 0;
        int32_t mad_sum = 0;
        int32_t mean;
        int32_t mad;
        int32_t min_step;
        int32_t asph_tol;
        int32_t min_dx;
        int32_t max_dx;
        int32_t x;
        int32_t cnt = 0;

        d_left_rows[r] = 0;
        d_right_rows[r] = 0;
        sgn_left[r] = 0;
        sgn_right[r] = 0;

        if (half_core < 24) half_core = 24;
        if (half_core > 64) half_core = 64;

        /* Asphalt reference mean & MAD in ego-center corridor (step 4) */
        for (x = T33_CX - half_core; x <= T33_CX + half_core; x += 4) {
            sum += (int32_t)(row[x] & 0x0FFFu);
            cnt++;
        }
        if (cnt <= 0) {
            continue;
        }
        mean = t33_sdiv32(sum, cnt);
        for (x = T33_CX - half_core; x <= T33_CX + half_core; x += 4) {
            mad_sum += t33_iabs((int32_t)(row[x] & 0x0FFFu) - mean);
        }
        mad = t33_sdiv32(mad_sum, cnt);

        asph_mean_acc += mean;
        asph_mad_acc += mad;
        asph_rows_ok++;

        /* Darkness / extreme-noise rejection gate */
        if (mean < 16 || mad > 85) {
            continue;
        }

        min_step = mad * 3;
        if (min_step < 36) min_step = 36;
        asph_tol = mad * 2;
        if (asph_tol < 45) asph_tol = 45;

        /* Lateral search bounds: ~0.70 m .. ~2.60 m */
        min_dx = dy >> 1;               /* 0.70 m */
        max_dx = (dy * 15) >> 3;        /* ~2.62 m */
        if (min_dx < 24) min_dx = 24;
        if (max_dx > (T33_CX - 28)) max_dx = T33_CX - 28;

        /* Left road-edge scan (ONLY if stock left boundary is missing) */
        if (!stock_l_ok) {
            int32_t best_score = 0;
            int32_t best_x = 0;
            int8_t  best_sgn = 0;
            int32_t x_start = T33_CX - min_dx;
            int32_t x_end   = T33_CX - max_dx;

            for (x = x_start; x >= x_end; x -= 2) {
                int32_t in_sum = 0, out_sum = 0, far_sum = 0;
                int32_t k;
                int32_t in_avg, out_avg, far_avg, diff, far_diff;

                for (k = 2; k <= 16; k += 2) {
                    in_sum  += (int32_t)(row[x + k] & 0x0FFFu);
                    out_sum += (int32_t)(row[x - k] & 0x0FFFu);
                }
                for (k = 12; k <= 26; k += 2) {
                    far_sum += (int32_t)(row[x - k] & 0x0FFFu);
                }
                in_avg  = in_sum  >> 3;
                out_avg = out_sum >> 3;
                far_avg = far_sum >> 3;

                /* Inner side must stay consistent with road asphalt */
                if (t33_iabs(in_avg - mean) > asph_tol) {
                    continue;
                }
                diff = out_avg - in_avg;
                far_diff = far_avg - mean;
                if (t33_iabs(diff) >= min_step) {
                    /* Sustained step check: outer-far window must share polarity & >= 75% step */
                    int32_t same_pol = ((diff > 0 && far_diff > 0) || (diff < 0 && far_diff < 0));
                    if (same_pol && (t33_iabs(far_diff) * 4 >= min_step * 3)) {
                        int32_t score = t33_iabs(diff);
                        if (score > best_score) {
                            best_score = score;
                            best_x = x;
                            best_sgn = (diff > 0) ? (int8_t)1 : (int8_t)-1;
                        }
                    }
                }
            }
            if (best_sgn != 0) {
                int32_t dx = T33_CX - best_x;
                d_left_rows[r] = (dx * (int32_t)k_t33_px_to_q10_s8[r]) >> 8;
                sgn_left[r] = best_sgn;
            }
        }

        /* Right road-edge scan (ONLY if stock right boundary is missing) */
        if (!stock_r_ok) {
            int32_t best_score = 0;
            int32_t best_x = 0;
            int8_t  best_sgn = 0;
            int32_t x_start = T33_CX + min_dx;
            int32_t x_end   = T33_CX + max_dx;

            for (x = x_start; x <= x_end; x += 2) {
                int32_t in_sum = 0, out_sum = 0, far_sum = 0;
                int32_t k;
                int32_t in_avg, out_avg, far_avg, diff, far_diff;

                for (k = 2; k <= 16; k += 2) {
                    in_sum  += (int32_t)(row[x - k] & 0x0FFFu);
                    out_sum += (int32_t)(row[x + k] & 0x0FFFu);
                }
                for (k = 12; k <= 26; k += 2) {
                    far_sum += (int32_t)(row[x + k] & 0x0FFFu);
                }
                in_avg  = in_sum  >> 3;
                out_avg = out_sum >> 3;
                far_avg = far_sum >> 3;

                if (t33_iabs(in_avg - mean) > asph_tol) {
                    continue;
                }
                diff = out_avg - in_avg;
                far_diff = far_avg - mean;
                if (t33_iabs(diff) >= min_step) {
                    int32_t same_pol = ((diff > 0 && far_diff > 0) || (diff < 0 && far_diff < 0));
                    if (same_pol && (t33_iabs(far_diff) * 4 >= min_step * 3)) {
                        int32_t score = t33_iabs(diff);
                        if (score > best_score) {
                            best_score = score;
                            best_x = x;
                            best_sgn = (diff > 0) ? (int8_t)1 : (int8_t)-1;
                        }
                    }
                }
            }
            if (best_sgn != 0) {
                int32_t dx = best_x - T33_CX;
                d_right_rows[r] = (dx * (int32_t)k_t33_px_to_q10_s8[r]) >> 8;
                sgn_right[r] = best_sgn;
            }
        }
    }

    if (asph_rows_ok > 0) {
        dbg->last_asph_mean = (uint32_t)t33_sdiv32(asph_mean_acc, asph_rows_ok);
        dbg->last_asph_mad  = (uint32_t)t33_sdiv32(asph_mad_acc, asph_rows_ok);
    }

    if (!stock_l_ok) {
        t33_fit_edge_side(d_left_rows, sgn_left, 0, &fit_l);
    }
    if (!stock_r_ok) {
        t33_fit_edge_side(d_right_rows, sgn_right, 1, &fit_r);
    }

    /* Validate combined lane width [1.80 m .. 4.80 m] and apply fallback strictly to missing side(s) */
    {
        int32_t d_l_q10 = 0;
        int32_t d_r_q10 = 0;
        int32_t width_q10 = 0;
        int32_t stock_lat_q10 = t33_f32_bits_to_q10(out->lat_offset_f32);
        int32_t stock_w_q10   = t33_f32_bits_to_q10(out->lane_width_f32);

        if (stock_l_ok && !stock_r_ok && fit_r.valid) {
            /* Left is live stock painted line; reconstruct d_left from stock lat/width */
            d_l_q10 = (stock_w_q10 >> 1) - stock_lat_q10;
            d_r_q10 = fit_r.d0_q10;
            width_q10 = d_l_q10 + d_r_q10;
            if (d_l_q10 >= T33_MIN_SIDE_D_Q10 &&
                width_q10 >= T33_MIN_LANE_W_Q10 && width_q10 <= T33_MAX_LANE_W_Q10) {
                out->right_valid        = 1u;
                out->type_right         = T33_MARKER_ROAD_EDGE;
                out->conf_right_f32     = T33_F32_CONF_FALLBACK;
                out->heading_sideB_f32  = t33_q10_to_f32_bits(fit_r.heading_q10);
                out->curv_sideB_f32     = T33_F32_ZERO;
                out->curv_rate_sideB_f32= T33_F32_ZERO;
                out->view_range_sideB_f32 = t33_q10_to_f32_bits(fit_r.max_z_q10);
                out->lane_width_f32     = t33_q10_to_f32_bits(width_q10);
                out->lat_offset_f32     = t33_q10_to_f32_bits((d_r_q10 - d_l_q10) >> 1);
                out->comb_quality_f32   = T33_F32_QUAL_FALLBACK;
                out->lane_valid         = 1u;
                fb_r = 1u;
                dbg->fb_right_hits++;
            }
        } else if (!stock_l_ok && stock_r_ok && fit_l.valid) {
            /* Right is live stock painted line; reconstruct d_right from stock lat/width */
            d_l_q10 = fit_l.d0_q10;
            d_r_q10 = (stock_w_q10 >> 1) + stock_lat_q10;
            width_q10 = d_l_q10 + d_r_q10;
            if (d_r_q10 >= T33_MIN_SIDE_D_Q10 &&
                width_q10 >= T33_MIN_LANE_W_Q10 && width_q10 <= T33_MAX_LANE_W_Q10) {
                out->left_valid         = 1u;
                out->type_left          = T33_MARKER_ROAD_EDGE;
                out->conf_left_f32      = T33_F32_CONF_FALLBACK;
                out->heading_sideA_f32  = t33_q10_to_f32_bits(fit_l.heading_q10);
                out->curv_sideA_f32     = T33_F32_ZERO;
                out->curv_rate_sideA_f32= T33_F32_ZERO;
                out->view_range_sideA_f32 = t33_q10_to_f32_bits(fit_l.max_z_q10);
                out->lane_width_f32     = t33_q10_to_f32_bits(width_q10);
                out->lat_offset_f32     = t33_q10_to_f32_bits((d_r_q10 - d_l_q10) >> 1);
                out->comb_quality_f32   = T33_F32_QUAL_FALLBACK;
                out->lane_valid         = 1u;
                fb_l = 1u;
                dbg->fb_left_hits++;
            }
        } else if (!stock_l_ok && !stock_r_ok && fit_l.valid && fit_r.valid) {
            /* Both painted lines missing: require BOTH road-edges and valid total width */
            d_l_q10 = fit_l.d0_q10;
            d_r_q10 = fit_r.d0_q10;
            width_q10 = d_l_q10 + d_r_q10;
            if (width_q10 >= T33_MIN_LANE_W_Q10 && width_q10 <= T33_MAX_LANE_W_Q10) {
                int32_t comb_hdg = (fit_l.heading_q10 + fit_r.heading_q10) >> 1;
                out->left_valid         = 1u;
                out->right_valid        = 1u;
                out->type_left          = T33_MARKER_ROAD_EDGE;
                out->type_right         = T33_MARKER_ROAD_EDGE;
                out->conf_left_f32      = T33_F32_CONF_FALLBACK;
                out->conf_right_f32     = T33_F32_CONF_FALLBACK;
                out->heading_sideA_f32  = t33_q10_to_f32_bits(fit_l.heading_q10);
                out->heading_sideB_f32  = t33_q10_to_f32_bits(fit_r.heading_q10);
                out->heading_f32        = t33_q10_to_f32_bits(comb_hdg);
                out->curv_c0_f32        = T33_F32_ZERO;
                out->curv_sideA_f32     = T33_F32_ZERO;
                out->curv_sideB_f32     = T33_F32_ZERO;
                out->curv_rate_c1_f32   = T33_F32_ZERO;
                out->curv_rate_sideA_f32= T33_F32_ZERO;
                out->curv_rate_sideB_f32= T33_F32_ZERO;
                out->view_range_sideA_f32 = t33_q10_to_f32_bits(fit_l.max_z_q10);
                out->view_range_sideB_f32 = t33_q10_to_f32_bits(fit_r.max_z_q10);
                out->lane_width_f32     = t33_q10_to_f32_bits(width_q10);
                out->lat_offset_f32     = t33_q10_to_f32_bits((d_r_q10 - d_l_q10) >> 1);
                out->comb_quality_f32   = T33_F32_QUAL_FALLBACK;
                out->lane_valid         = 1u;
                fb_l = 1u;
                fb_r = 1u;
                dbg->fb_left_hits++;
                dbg->fb_right_hits++;
            }
        }

        if (fb_l || fb_r) {
            dbg->last_d_left_q10  = (uint32_t)d_l_q10;
            dbg->last_d_right_q10 = (uint32_t)d_r_q10;
            dbg->last_width_q10   = (uint32_t)width_q10;
        } else {
            skip_reason = T33_SKIP_NO_EDGE;
        }
    }

finish_telemetry:
    dbg->status_flags = (uint32_t)(stock_l_ok & 1)
                      | ((uint32_t)(stock_r_ok & 1) << 1)
                      | (fb_l << 2)
                      | (fb_r << 3)
                      | ((skip_reason & 0xFu) << 4)
                      | (((uint32_t)fit_l.inliers & 0xFFu) << 8)
                      | (((uint32_t)fit_r.inliers & 0xFFu) << 16);
    dbg->out_types_packed = (out->type_left & 0xFFu)
                          | ((out->type_right & 0xFFu) << 8)
                          | ((out->lane_valid & 1u) << 16);
}

#endif /* T33_ROADEDGE_CORE_H */
