/*
 * T3.0 DSP Smoke-Test Prototype (WS7 Static Spec Verification ONLY — NOT patched into VBF)
 *
 * Hook callsite: 0x811E5EB8 in 0x811E5E40 (LD wrapper)
 *   Caller loads 4 args right before callsite (0x811E5EB0..0x811E5EB6):
 *     A4 = A15 (arg0: Lane output struct ptr, typically 0x80A52610)
 *     B4 = B11 (arg1)
 *     A6 = B13 (arg2)
 *     B6 = A10 (arg3: LD_Step return code, always 0 on this path)
 *   Stock word @ 0x811E5EB8 (file offset 0xE05C8 in inflated DSP bin):
 *     0x1FFECE92  ->  CALLP.S2 0x811E5514, B3
 *   Patched word @ 0x811E5EB8:
 *     0x10766C12  ->  CALLP.S2 0x81221200, B3
 *
 * Target signature block in verified-free DDR2 RAM (0x80A6A4A0..0x80DFFFFF):
 *   0x80A70000: u32 magic      = 0x54333021 ("!03T" / "T30!")
 *   0x80A70004: u32 frame_cnt  = 1, 2, 3... (~15 Hz, every LD_Step==0 frame)
 *   0x80A70008: u32 raw_img    = *(uint32_t*)0x8091BAEC (LaneDetectionInput raw_img_ptr)
 *   0x80A7000C: u32 out_ptr    = arg0 (A4) captured from callsite (expected 0x80A52610)
 *   0x80A70010: u32 ld_valid   = *(uint32_t*)0x80A52610 (output word 0: valid flag)
 *
 * Cache coherence: DDR2 is cacheable (MAR128..159 = 1). M32R HPI DFI 0x02 reads
 * physical DDR2 directly, bypassing DSP L1D/L2 caches. Therefore we call stock
 * BCACHE_wbInv(0x80A70000, 64, 1) at 0x8121BA10 after updating the signature block.
 */

#include <stdint.h>

typedef void (*orig_packer_fn_t)(uint32_t a4, uint32_t b4, uint32_t a6, uint32_t b6);
typedef void (*bcache_wbinv_fn_t)(void *blockPtr, uint32_t byteCnt, uint32_t wait);

#define ORIG_PACKER_ADDR   ((orig_packer_fn_t)0x811E5514u)
#define BCACHE_WBINV_ADDR  ((bcache_wbinv_fn_t)0x8121BA10u)

#define T30_MAGIC          0x54333021u
#define T30_SIG_BASE       ((volatile uint32_t *)0x80A70000u)
#define LD_INPUT_IMG_PTR   (*(const volatile uint32_t *)0x8091BAECu)
#define LD_OUT_VALID_FLAG  (*(const volatile uint32_t *)0x80A52610u)

#pragma CODE_SECTION(t30_smoke_hook, ".t30_hook")
void t30_smoke_hook(uint32_t a4, uint32_t b4, uint32_t a6, uint32_t b6)
{
    uint32_t cnt;

    /* 1. Execute original stock Lane Detection output packer untouched with all 4 args */
    ORIG_PACKER_ADDR(a4, b4, a6, b6);

    /* 2. Write T3.0 signature + deterministic heartbeat counter to free DDR2 0x80A70000 */
    cnt = (T30_SIG_BASE[0] == T30_MAGIC) ? (T30_SIG_BASE[1] + 1u) : 1u;
    T30_SIG_BASE[0] = T30_MAGIC;
    T30_SIG_BASE[1] = cnt;
    T30_SIG_BASE[2] = LD_INPUT_IMG_PTR;
    T30_SIG_BASE[3] = a4;
    T30_SIG_BASE[4] = LD_OUT_VALID_FLAG;

    /* 3. Writeback + invalidate 64-byte cache line so M32R HPI DFI 0x02 sees fresh DDR2 */
    BCACHE_WBINV_ADDR((void *)0x80A70000u, 64u, 1u);
}
