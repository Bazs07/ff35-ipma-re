/*
 * Native Host C Test Harness for T3.3 Road-Edge Fallback Algorithm
 *
 * Build & run:
 *   gcc -Wall -Wextra -Werror -O2 -std=c99 test_t33_host.c -o test_t33_host.exe -lm
 *   ./test_t33_host.exe
 */

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "t33_roadedge_core.h"

static uint32_t f32_to_bits(float v)
{
    uint32_t u = 0u;
    memcpy(&u, &v, sizeof(u));
    return u;
}

static float bits_to_f32(uint32_t u)
{
    float v = 0.0f;
    memcpy(&v, &u, sizeof(v));
    return v;
}

/* Deterministic PRNG (xorshift32) for repeatable noise injection */
static uint32_t g_rng = 0x12345678u;
static int32_t rng_signed(int32_t amp)
{
    uint32_t x = g_rng;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    g_rng = x;
    if (amp <= 0) return 0;
    return (int32_t)(x % (uint32_t)(2 * amp + 1)) - amp;
}

static uint16_t clamp10(int32_t v)
{
    if (v < 0) return 0u;
    if (v > 1023) return 1023u;
    return (uint16_t)v;
}

/*
 * Render a synthetic 752x480 10-bit road image using the verified IPMA pinhole model:
 *   Z(y) = 1400 / (y - 210), X(x, y) = (x - 376) * 1.40 / (y - 210)
 *
 * d_left_m  : distance from ego center to left road edge (>0)
 * d_right_m : distance from ego center to right road edge (>0)
 * heading_rad: road yaw relative to car (+ = road goes left with Z)
 */
static void render_road_frame(
    uint16_t *img,
    float d_left_m,
    float d_right_m,
    float heading_rad,
    int32_t asphalt_val,
    int32_t left_shoulder_val,
    int32_t right_shoulder_val,
    int32_t noise_amp)
{
    int y, x;
    for (y = 0; y < T33_IMG_H; ++y) {
        uint16_t *row = img + y * T33_IMG_W;
        if (y <= T33_Y_HOR) {
            for (x = 0; x < T33_IMG_W; ++x) {
                row[x] = clamp10(420 + rng_signed(noise_amp));
            }
            continue;
        }
        float dy = (float)(y - T33_Y_HOR);
        float z_m = 1400.0f / dy;
        float x_left_m  = -(d_left_m + heading_rad * z_m);
        float x_right_m =  (d_right_m - heading_rad * z_m);
        for (x = 0; x < T33_IMG_W; ++x) {
            float xm = ((float)(x - T33_CX) * 1.40f) / dy;
            int32_t base = asphalt_val;
            if (xm < x_left_m) {
                base = left_shoulder_val;
            } else if (xm > x_right_m) {
                base = right_shoulder_val;
            }
            row[x] = clamp10(base + rng_signed(noise_amp));
        }
    }
}

static void init_stock_lane_out(
    ipma_lane_out_t *out,
    int left_ok,
    uint32_t type_l,
    float conf_l,
    int right_ok,
    uint32_t type_r,
    float conf_r,
    float lat_m,
    float width_m)
{
    memset(out, 0, sizeof(*out));
    out->lat_offset_f32 = f32_to_bits(lat_m);
    out->lane_width_f32 = f32_to_bits(width_m);
    out->conf_left_f32  = f32_to_bits(conf_l);
    out->conf_right_f32 = f32_to_bits(conf_r);
    out->comb_quality_f32 = f32_to_bits(
        (left_ok && right_ok) ? ((conf_l + conf_r) / 200.0f)
                              : (left_ok ? (conf_l / 100.0f)
                                         : (right_ok ? (conf_r / 100.0f) : 0.0f)));
    out->left_valid  = left_ok ? 1u : 0u;
    out->right_valid = right_ok ? 1u : 0u;
    out->lane_valid  = (left_ok || right_ok) ? 1u : 0u;
    out->type_left   = type_l;
    out->type_right  = type_r;
    out->color_left  = 1u;
    out->color_right = 1u;
    out->view_range_sideA_f32 = f32_to_bits(left_ok ? 40.0f : 0.0f);
    out->view_range_sideB_f32 = f32_to_bits(right_ok ? 40.0f : 0.0f);
}

static int g_pass = 0;
static int g_fail = 0;

#define CHECK(cond, msg) do { \
    if (!(cond)) { \
        fprintf(stderr, "  [FAIL] %s (line %d)\n", (msg), __LINE__); \
        g_fail++; \
        return; \
    } \
} while (0)

static void test_fixed_point_f32(void)
{
    const float vals[] = { 0.0f, 1.0f, -1.0f, 3.5f, -1.75f, 0.125f, 15.0f, 60.0f, 24.125f };
    size_t i;
    printf("[T01] Q10 <-> IEEE-754 binary32 conversion accuracy...\n");
    for (i = 0; i < sizeof(vals) / sizeof(vals[0]); ++i) {
        int32_t q = (int32_t)lrintf(vals[i] * 1024.0f);
        uint32_t bits = t33_q10_to_f32_bits(q);
        float back = bits_to_f32(bits);
        int32_t q_back = t33_f32_bits_to_q10(f32_to_bits(vals[i]));
        CHECK(fabsf(back - vals[i]) < 0.002f, "q10_to_f32_bits accuracy");
        CHECK(abs(q_back - q) <= 1, "f32_bits_to_q10 accuracy");
    }
    printf("  [PASS] All Q10 <-> f32 bit conversions exact.\n");
    g_pass++;
}

static void test_both_stock_active_passthrough(uint16_t *img)
{
    ipma_lane_out_t out, snap;
    t33_debug_t dbg;
    printf("[T02] Clean highway (both stock painted lanes active) -> strict pass-through...\n");
    memset(&dbg, 0, sizeof(dbg));
    render_road_frame(img, 1.75f, 1.75f, 0.0f, 220, 420, 420, 8);
    init_stock_lane_out(&out, 1, 1u, 95.0f, 1, 2u, 92.0f, 0.05f, 3.50f);
    snap = out;

    t33_roadedge_process(&out, img, 1u, 0x80000E00u, 0x80A52610u, &dbg);

    CHECK(memcmp(&out, &snap, sizeof(out)) == 0, "Stock output must be 100% untouched");
    CHECK(dbg.magic == T33_MAGIC, "Debug magic T33!");
    CHECK(((dbg.status_flags >> 4) & 0xFu) == T33_SKIP_BOTH_OK, "skip_reason == BOTH_OK");
    CHECK(dbg.fb_left_hits == 0u && dbg.fb_right_hits == 0u, "Zero fallback hits");
    printf("  [PASS] Both stock lanes untouched, skip_reason=BOTH_OK.\n");
    g_pass++;
}

static void test_missing_right_bright_gravel(uint16_t *img)
{
    ipma_lane_out_t out;
    t33_debug_t dbg;
    float w, lat, c_r, c_l, q;
    printf("[T03] Faded right marking + bright gravel shoulder (dL=1.75m stock, dR=1.85m gravel)...\n");
    memset(&dbg, 0, sizeof(dbg));
    g_rng = 0xA5A51234u;
    render_road_frame(img, 1.75f, 1.85f, 0.0f, 210, 215, 430, 10);
    /* Stock only found left (dL=1.75m -> stock virtual width 3.50, lat=0.0) */
    init_stock_lane_out(&out, 1, 1u, 92.0f, 0, 9u, 0.0f, 0.0f, 3.50f);

    t33_roadedge_process(&out, img, 1u, 0x800B1200u, 0x80A52610u, &dbg);

    w   = bits_to_f32(out.lane_width_f32);
    lat = bits_to_f32(out.lat_offset_f32);
    c_l = bits_to_f32(out.conf_left_f32);
    c_r = bits_to_f32(out.conf_right_f32);
    q   = bits_to_f32(out.comb_quality_f32);

    /* Left painted line MUST be preserved untouched */
    CHECK(out.left_valid == 1u && out.type_left == 1u, "Live stock left lane preserved");
    CHECK(fabsf(c_l - 92.0f) < 0.01f, "Live stock left confidence preserved");
    /* Right fallback MUST be injected as type 7 with moderate confidence */
    CHECK(out.right_valid == 1u && out.type_right == 7u, "Right road-edge type=7");
    CHECK(fabsf(c_r - 60.0f) < 0.01f, "Right fallback conf=60.0f");
    CHECK(fabsf(q - 0.60f) < 0.01f, "Combined quality=0.60f");
    CHECK(fabsf(w - 3.60f) < 0.15f, "Lane width ~3.60 m");
    CHECK(fabsf(lat - 0.05f) < 0.10f, "Lat offset ~+0.05 m");
    CHECK(((dbg.status_flags >> 16) & 0xFFu) >= 10u, "Right inliers >= 10");
    CHECK(dbg.fb_right_hits == 1u && dbg.fb_left_hits == 0u, "Exactly 1 right fallback hit");
    printf("  [PASS] Right road-edge injected: width=%.2fm lat=%.2fm inliers=%u (left stock untouched).\n",
           w, lat, (dbg.status_flags >> 16) & 0xFFu);
    g_pass++;
}

static void test_missing_left_dark_grass(uint16_t *img)
{
    ipma_lane_out_t out;
    t33_debug_t dbg;
    float w, c_l, c_r;
    printf("[T04] Faded left marking + darker grass shoulder (dL=1.70m grass, dR=1.75m stock)...\n");
    memset(&dbg, 0, sizeof(dbg));
    g_rng = 0x55AA4321u;
    render_road_frame(img, 1.70f, 1.75f, 0.0f, 340, 150, 345, 10);
    init_stock_lane_out(&out, 0, 9u, 0.0f, 1, 2u, 88.0f, 0.0f, 3.50f);

    t33_roadedge_process(&out, img, 1u, 0x80161600u, 0x80A52610u, &dbg);

    w   = bits_to_f32(out.lane_width_f32);
    c_l = bits_to_f32(out.conf_left_f32);
    c_r = bits_to_f32(out.conf_right_f32);

    CHECK(out.right_valid == 1u && out.type_right == 2u, "Live stock right lane preserved");
    CHECK(fabsf(c_r - 88.0f) < 0.01f, "Live stock right conf preserved");
    CHECK(out.left_valid == 1u && out.type_left == 7u, "Left road-edge type=7");
    CHECK(fabsf(c_l - 60.0f) < 0.01f, "Left fallback conf=60.0f");
    CHECK(fabsf(w - 3.45f) < 0.15f, "Lane width ~3.45 m");
    CHECK(((dbg.status_flags >> 8) & 0xFFu) >= 10u, "Left inliers >= 10");
    CHECK(dbg.fb_left_hits == 1u && dbg.fb_right_hits == 0u, "Exactly 1 left fallback hit");
    printf("  [PASS] Left dark-grass edge injected: width=%.2fm inliers=%u (right stock untouched).\n",
           w, (dbg.status_flags >> 8) & 0xFFu);
    g_pass++;
}

static void test_both_missing_unpainted_rural_road(uint16_t *img)
{
    ipma_lane_out_t out;
    t33_debug_t dbg;
    float w, lat, q;
    printf("[T05] Unpainted rural road (both stock lost, dL=1.40m, dR=2.20m -> off-center)...\n");
    memset(&dbg, 0, sizeof(dbg));
    g_rng = 0xCAFEBABEu;
    render_road_frame(img, 1.40f, 2.20f, 0.02f, 220, 420, 410, 12);
    init_stock_lane_out(&out, 0, 0u, 0.0f, 0, 0u, 0.0f, 0.0f, 0.0f);

    t33_roadedge_process(&out, img, 1u, 0x80211A00u, 0x80A52610u, &dbg);

    w   = bits_to_f32(out.lane_width_f32);
    lat = bits_to_f32(out.lat_offset_f32);
    q   = bits_to_f32(out.comb_quality_f32);

    CHECK(out.lane_valid == 1u && out.left_valid == 1u && out.right_valid == 1u, "Both road-edges valid");
    CHECK(out.type_left == 7u && out.type_right == 7u, "Both types == 7");
    CHECK(fabsf(q - 0.60f) < 0.01f, "comb_quality == 0.60f");
    CHECK(fabsf(w - 3.60f) < 0.20f, "Lane width ~3.60 m");
    CHECK(fabsf(lat - 0.40f) < 0.15f, "Lat offset ~+0.40 m");
    CHECK(((dbg.status_flags >> 8) & 0xFFu) >= 10u && ((dbg.status_flags >> 16) & 0xFFu) >= 10u,
          "Both sides >= 10 inliers");
    printf("  [PASS] Dual road-edge recovery: width=%.2fm lat=%.2fm L_in=%u R_in=%u.\n",
           w, lat, (dbg.status_flags >> 8) & 0xFFu, (dbg.status_flags >> 16) & 0xFFu);
    g_pass++;
}

static void test_night_noise_and_dark_rejection(uint16_t *img)
{
    ipma_lane_out_t out;
    t33_debug_t dbg;
    int i;
    printf("[T06] Night darkness & extreme random noise -> 0 false positives...\n");

    /* 6a: Pitch dark frame */
    memset(&dbg, 0, sizeof(dbg));
    for (i = 0; i < T33_IMG_W * T33_IMG_H; ++i) {
        img[i] = clamp10(6 + rng_signed(4));
    }
    init_stock_lane_out(&out, 0, 0u, 0.0f, 0, 0u, 0.0f, 0.0f, 0.0f);
    t33_roadedge_process(&out, img, 1u, 0x802C1E00u, 0x80A52610u, &dbg);
    CHECK(out.lane_valid == 0u && out.left_valid == 0u && out.right_valid == 0u, "Dark frame rejected");

    /* 6b: High-noise random clutter frame */
    g_rng = 0xDEADBEEFu;
    for (i = 0; i < T33_IMG_W * T33_IMG_H; ++i) {
        img[i] = (uint16_t)(rng_signed(500) + 512) & 0x03FFu;
    }
    init_stock_lane_out(&out, 0, 0u, 0.0f, 0, 0u, 0.0f, 0.0f, 0.0f);
    t33_roadedge_process(&out, img, 1u, 0x802C1E00u, 0x80A52610u, &dbg);
    CHECK(out.lane_valid == 0u && out.left_valid == 0u && out.right_valid == 0u, "Noise frame rejected");
    CHECK(dbg.fb_left_hits == 0u && dbg.fb_right_hits == 0u, "Zero false fallback hits");
    printf("  [PASS] Dark & heavy-noise frames cleanly rejected.\n");
    g_pass++;
}

static void test_null_and_oob_pointer_safety(void)
{
    ipma_lane_out_t out;
    t33_debug_t dbg;
    printf("[T07] NULL / out-of-range raw_img_ptr guardrails...\n");
    memset(&dbg, 0, sizeof(dbg));
    init_stock_lane_out(&out, 0, 0u, 0.0f, 0, 0u, 0.0f, 0.0f, 0.0f);

    t33_roadedge_process(&out, (const uint16_t *)0, 0u, 0x00000000u, 0x80A52610u, &dbg);
    CHECK(out.lane_valid == 0u, "NULL ptr leaves output untouched");
    CHECK(((dbg.status_flags >> 4) & 0xFu) == T33_SKIP_BAD_IMG_PTR, "skip_reason == BAD_IMG_PTR");
    CHECK(dbg.bad_ptr_cnt == 1u, "bad_ptr_cnt == 1");

    /* Also test OOB flag with non-zero raw_img_ptr */
    t33_roadedge_process(&out, (const uint16_t *)0, 0u, 0x80900000u, 0x80A52610u, &dbg);
    CHECK(dbg.bad_ptr_cnt == 2u, "bad_ptr_cnt == 2 for OOB ptr");
    printf("  [PASS] NULL & OOB pointer guards verified.\n");
    g_pass++;
}

static void test_blockage_and_suppress_gates(uint16_t *img)
{
    ipma_lane_out_t out;
    t33_debug_t dbg;
    printf("[T08] Camera blockage & construction suppression safety gates...\n");
    memset(&dbg, 0, sizeof(dbg));
    render_road_frame(img, 1.75f, 1.75f, 0.0f, 210, 430, 430, 8);

    init_stock_lane_out(&out, 0, 0u, 0.0f, 0, 0u, 0.0f, 0.0f, 0.0f);
    out.blockage_state = 1u;
    t33_roadedge_process(&out, img, 1u, 0x80000E00u, 0x80A52610u, &dbg);
    CHECK(out.lane_valid == 0u && ((dbg.status_flags >> 4) & 0xFu) == T33_SKIP_BLOCK_SUPP,
          "Blockage prevents fallback");

    init_stock_lane_out(&out, 0, 0u, 0.0f, 0, 0u, 0.0f, 0.0f, 0.0f);
    out.suppress_state = 2u;
    t33_roadedge_process(&out, img, 1u, 0x80000E00u, 0x80A52610u, &dbg);
    CHECK(out.lane_valid == 0u && ((dbg.status_flags >> 4) & 0xFu) == T33_SKIP_BLOCK_SUPP,
          "Suppress prevents fallback");
    printf("  [PASS] Blockage & suppress gates block fallback.\n");
    g_pass++;
}

static void test_unrealistic_lane_width_rejected(uint16_t *img)
{
    ipma_lane_out_t out;
    t33_debug_t dbg;
    printf("[T09] Unrealistic lane width rejection (<1.80m and >4.80m)...\n");

    /* Too narrow: 0.75m + 0.75m = 1.50m (< 1.80m) */
    memset(&dbg, 0, sizeof(dbg));
    render_road_frame(img, 0.75f, 0.75f, 0.0f, 210, 430, 430, 6);
    init_stock_lane_out(&out, 0, 0u, 0.0f, 0, 0u, 0.0f, 0.0f, 0.0f);
    t33_roadedge_process(&out, img, 1u, 0x80000E00u, 0x80A52610u, &dbg);
    CHECK(out.lane_valid == 0u, "Narrow 1.50m road rejected");

    /* Too wide: 2.50m + 2.50m = 5.00m (> 4.80m) */
    memset(&dbg, 0, sizeof(dbg));
    render_road_frame(img, 2.50f, 2.50f, 0.0f, 210, 430, 430, 6);
    init_stock_lane_out(&out, 0, 0u, 0.0f, 0, 0u, 0.0f, 0.0f, 0.0f);
    t33_roadedge_process(&out, img, 1u, 0x80000E00u, 0x80A52610u, &dbg);
    CHECK(out.lane_valid == 0u, "Wide 5.00m road rejected");
    printf("  [PASS] Out-of-range lane widths (1.50m, 5.00m) rejected.\n");
    g_pass++;
}

int main(void)
{
    uint16_t *img = (uint16_t *)calloc((size_t)(T33_IMG_W * T33_IMG_H), sizeof(uint16_t));
    if (!img) {
        fprintf(stderr, "OOM\n");
        return 1;
    }

    test_fixed_point_f32();
    test_both_stock_active_passthrough(img);
    test_missing_right_bright_gravel(img);
    test_missing_left_dark_grass(img);
    test_both_missing_unpainted_rural_road(img);
    test_night_noise_and_dark_rejection(img);
    test_null_and_oob_pointer_safety();
    test_blockage_and_suppress_gates(img);
    test_unrealistic_lane_width_rejected(img);

    free(img);
    printf("\n=== T3.3 HOST TEST SUMMARY: %d PASSED, %d FAILED ===\n", g_pass, g_fail);
    return (g_fail == 0) ? 0 : 1;
}
