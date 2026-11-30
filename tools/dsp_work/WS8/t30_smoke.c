/*
 * T3.0 DSP Smoke-Test Hook (F1FT-14F397-BE, TI DM6437 C64x+)
 *
 * Linked at: 0x81221200 (verified-free DDR2 code cave, < 0x81400000 stage-1 ceiling)
 * Hook site: 0x811E5EB8 (replaces standalone CALLP.S2 0x811E5514, B3)
 *   Stock word:   0x1FFECE92  (CALLP.S2 0x811E5514, B3)
 *   Patched word: 0x10766C12  (CALLP.S2 0x81221200, B3)
 *
 * 64-byte Smoke Structure in verified-free DDR2 RAM at 0x80A70000:
 *   [0]  +0x00: 0x54333021 ("T30!" magic)
 *   [1]  +0x04: ++frame_cnt (starts at 1, increments ~15 Hz on LD_Step==0)
 *   [2]  +0x08: *(uint32_t*)0x8091BAEC (live CCDC raw_img_ptr from LaneDetectionInput::SetImage)
 *   [3]  +0x0C: out_ptr (captured arg0 A4, expected 0x80A52610)
 *   [4]  +0x10: lane_flags packed from out_ptr:
 *                 bit 0     = out[18] lane_valid
 *                 bit 1     = out[26] left_valid
 *                 bit 2     = out[27] right_valid
 *                 bits 5:4  = out[31] blockage_state (0..3)
 *                 bits 11:8 = out[28] type_left (0..9)
 *                 bits 15:12= out[29] type_right (0..9)
 *   [5]  +0x14: 0x00030000 (T3.0 version tag)
 *   [6..15]   : 0x00000000 (zeroed)
 *
 * Cache coherence: DDR2 is cacheable (MAR128..159 = 1). Calls stock
 * BCACHE_wbInv((void*)0x80A70000, 64, 1) at 0x8121BA10 so M32R HPI / DFI 0x02
 * reads fresh physical DDR2 immediately.
 */

#include <stdint.h>

typedef void (*orig_packer_fn_t)(uint32_t a4, uint32_t b4, uint32_t a6, uint32_t b6);
typedef void (*bcache_wbinv_fn_t)(void *blockPtr, uint32_t byteCnt, uint32_t wait);

#define ORIG_PACKER_ADDR   ((orig_packer_fn_t)0x811E5514u)
#define BCACHE_WBINV_ADDR  ((bcache_wbinv_fn_t)0x8121BA10u)

#define T30_MAGIC          0x54333021u
#define T30_VERSION        0x00030000u
#define T30_SIG_BASE       ((volatile uint32_t *)0x80A70000u)
#define LD_INPUT_IMG_PTR   (*(const volatile uint32_t *)0x8091BAECu)

#pragma CODE_SECTION(t30_smoke_hook, ".t30_entry")
void t30_smoke_hook(uint32_t a4, uint32_t b4, uint32_t a6, uint32_t b6)
{
    volatile uint32_t *sig = T30_SIG_BASE;
    uint32_t cnt;
    uint32_t flags = 0u;

    /* 1. Call stock 35-word lane output packer untouched with all 4 ABI args */
    ORIG_PACKER_ADDR(a4, b4, a6, b6);

    /* 2. Pack live lane valid/type/blockage flags from out_ptr */
    if (a4 >= 0x80000000u) {
        const volatile uint32_t *out = (const volatile uint32_t *)a4;
        uint32_t lane_valid  = out[18] & 1u;
        uint32_t left_valid  = out[26] & 1u;
        uint32_t right_valid = out[27] & 1u;
        uint32_t type_left   = out[28] & 0xFu;
        uint32_t type_right  = out[29] & 0xFu;
        uint32_t blockage    = out[31] & 3u;
        flags = lane_valid
              | (left_valid  << 1)
              | (right_valid << 2)
              | (blockage    << 4)
              | (type_left   << 8)
              | (type_right  << 12);
    }

    /* 3. Write 64-byte smoke signature block at 0x80A70000..0x80A7003F */
    cnt = (sig[0] == T30_MAGIC) ? (sig[1] + 1u) : 1u;
    sig[0]  = T30_MAGIC;
    sig[1]  = cnt;
    sig[2]  = LD_INPUT_IMG_PTR;
    sig[3]  = a4;
    sig[4]  = flags;
    sig[5]  = T30_VERSION;
    sig[6]  = 0u;
    sig[7]  = 0u;
    sig[8]  = 0u;
    sig[9]  = 0u;
    sig[10] = 0u;
    sig[11] = 0u;
    sig[12] = 0u;
    sig[13] = 0u;
    sig[14] = 0u;
    sig[15] = 0u;

    /* 4. Flush + invalidate 64-byte cache line for HPI / DFI 0x02 visibility */
    BCACHE_WBINV_ADDR((void *)0x80A70000u, 64u, 1u);
}
