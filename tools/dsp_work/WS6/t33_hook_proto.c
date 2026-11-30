#include <stdint.h>

/*
 * Read-only prototype verifying TI C6000 CGT 8.3.12 (-mv6400+) build flow
 * and ABI compatibility with Ford Focus Mk3.5 IPMA DM6437 (F1FT-14F397-BE).
 *
 * Hook interface at 0x811E5EB8 (replaces standalone CALLP.S2 0x811E5514, B3).
 * NOT flashed or patched into any VBF -- compilation & disassembly test only.
 */

typedef struct {
    float    lat_offset_m;       /* +0x00 [0]  (d_right - d_left)/2, m       */
    float    heading_rad;        /* +0x04 [1]  Lane heading angle, rad       */
    float    heading_sideA_rad;  /* +0x08 [2]  Left boundary heading, rad    */
    float    heading_sideB_rad;  /* +0x0C [3]  Right boundary heading, rad   */
    float    pitch_rad;          /* +0x10 [4]  Camera pitch angle, rad       */
    float    curv_c0;            /* +0x14 [5]  Lane curvature C0, 1/m        */
    float    curv_sideA;         /* +0x18 [6]  Left curvature C0, 1/m        */
    float    curv_sideB;         /* +0x1C [7]  Right curvature C0, 1/m       */
    float    curv_rate_c1;       /* +0x20 [8]  Combined curvature rate, 1/m2 */
    float    curv_rate_sideA;    /* +0x24 [9]  Left curvature rate, 1/m2     */
    float    curv_rate_sideB;    /* +0x28 [10] Right curvature rate, 1/m2    */
    float    lane_width_m;       /* +0x2C [11] d_left + d_right, m           */
    float    view_range_sideA;   /* +0x30 [12] Left lookahead, m             */
    float    view_range_sideB;   /* +0x34 [13] Right lookahead, m            */
    float    comb_quality;       /* +0x38 [14] Combined quality 0.0..1.0     */
    float    conf_left;          /* +0x3C [15] Left confidence 0..100        */
    float    conf_right;         /* +0x40 [16] Right confidence 0..100       */
    float    lat_vel_mps;        /* +0x44 [17] d(lat_offset)/dt, m/s         */
    uint32_t lane_valid;         /* +0x48 [18] 0/1 any boundary valid        */
    uint32_t lane_crossing;      /* +0x4C [19] 0=none, 1=left, 2=right       */
    uint32_t adj_left_valid;     /* +0x50 [20] Adjacent left lane valid 0/1  */
    uint32_t adj_right_valid;    /* +0x54 [21] Adjacent right lane valid 0/1 */
    float    adj_left_width_m;   /* +0x58 [22] Adjacent left lane width, m   */
    float    adj_right_width_m;  /* +0x5C [23] Adjacent right lane width, m  */
    uint32_t color_left;         /* +0x60 [24] Hardcoded 1 (white)           */
    uint32_t color_right;        /* +0x64 [25] Hardcoded 1 (white)           */
    uint32_t left_valid;         /* +0x68 [26] Left boundary valid 0/1       */
    uint32_t right_valid;        /* +0x6C [27] Right boundary valid 0/1      */
    uint32_t type_left;          /* +0x70 [28] Marker type {0..7, 9=virtual} */
    uint32_t type_right;         /* +0x74 [29] Marker type {0..7, 9=virtual} */
    uint32_t suppress_state;     /* +0x78 [30] 0 or 2 (construction/ambig)   */
    uint32_t blockage_state;     /* +0x7C [31] 0=clear, 1=partial, 2=blk,3   */
    float    extra_a;            /* +0x80 [32] LaneDetectionOutput[13]       */
    float    extra_b;            /* +0x84 [33] LaneDetectionOutput[12]       */
    uint32_t reserved_pad;       /* +0x88 [34] Unwritten by 0x811E5514       */
} ipma_lane_out_t;

typedef void (*pack_lane_out_fn)(ipma_lane_out_t *out, uint32_t *cal, uint32_t *extra, int err);

#define STOCK_PACK_LANE_OUT ((pack_lane_out_fn)0x811E5514u)

/* Persistent state placed in free DDR2 RAM at 0x80A70000 */
static uint32_t g_hook_frames = 0u;
static uint32_t g_fallback_hits = 0u;

#pragma CODE_SECTION(t33_lane_hook, ".t33_entry")
void t33_lane_hook(ipma_lane_out_t *out, uint32_t *cal, uint32_t *extra, int err)
{
    /* 1. Run stock 35-word lane output packer first */
    STOCK_PACK_LANE_OUT(out, cal, extra, err);
    g_hook_frames++;

    /* 2. Pass-through if blockage active or both stock lines already strong (>= 15.0f) */
    if (out->blockage_state != 0u) {
        return;
    }

    /* IEEE-754 bit comparison for >= 15.0f (0x41700000) avoids RTS float helper deps */
    {
        uint32_t cl = *(const volatile uint32_t *)&out->conf_left;
        uint32_t cr = *(const volatile uint32_t *)&out->conf_right;
        if (cl >= 0x41700000u && cr >= 0x41700000u) {
            return;
        }
    }

    /* 3. Prototype placeholder: record missing-boundary event for T3.3 road-edge fallback */
    g_fallback_hits++;
}
