/*
 * T3.3 Road-Edge Fallback DSP Entry Point (F1FT-14F397-BE, TI DM6437 C64x+)
 *
 * Linked at: 0x81221200 (verified-free DDR2 code cave < 0x81400000 stage-1 ceiling)
 * Hook site: 0x811E5EB8 (CALLP.S2 0x811E5514, B3 -> CALLP.S2 0x81221200, B3)
 *
 * Verified ABI & addresses (WS6/WS7):
 *   - 0x811E5514(A4, B4, A6, B6): stock 35-word lane output packer
 *   - *(const uint16_t* const*)0x8091BAEC: live 752x480 CCDC raw image ptr
 *   - CCDC 7-buffer DDR2 ring: 0x80000E00 .. 0x804D29FF (max frame start 0x80422600)
 *   - 0x80A70000 (64 B): verified-free DDR2 debug block
 *   - 0x8121BA10(A4, B4, A6): stock BCACHE_wbInv(ptr, len, wait)
 */

#include <stdint.h>
#include "t33_roadedge_core.h"

typedef void (*orig_packer_fn_t)(ipma_lane_out_t *out, uint32_t *cal, uint32_t *extra, int32_t err);
typedef void (*bcache_wbinv_fn_t)(void *blockPtr, uint32_t byteCnt, uint32_t wait);

#define ORIG_PACKER_ADDR   ((orig_packer_fn_t)0x811E5514u)
#define BCACHE_WBINV_ADDR  ((bcache_wbinv_fn_t)0x8121BA10u)
#define T33_DBG_ADDR       ((t33_debug_t *)0x80A70000u)
#define LD_INPUT_IMG_REG   (*(const volatile uint32_t *)0x8091BAECu)

#pragma CODE_SECTION(t33_roadedge_hook, ".t33_entry")
void t33_roadedge_hook(ipma_lane_out_t *out, uint32_t *cal, uint32_t *extra, int32_t err)
{
    uint32_t raw_addr;
    uint32_t ptr_ok;

    /* 1. Run stock 35-word lane output packer first with ALL 4 arguments untouched */
    ORIG_PACKER_ADDR(out, cal, extra, err);

    /* 2. Read live raw image pointer from LaneDetectionInput::SetImage slot (0x8091BAEC) */
    raw_addr = LD_INPUT_IMG_REG;

    /* 3. Strict CCDC DDR2 ring bounds & 2-byte alignment check */
    ptr_ok = ((raw_addr >= T33_CCDC_RING_START) &&
              (raw_addr <= T33_CCDC_MAX_FRAME_PTR) &&
              ((raw_addr & 1u) == 0u)) ? 1u : 0u;

    /* 4. Execute T3.3 road-edge fallback with all safety gates */
    t33_roadedge_process(
        out,
        ptr_ok ? (const uint16_t *)raw_addr : (const uint16_t *)0,
        ptr_ok,
        raw_addr,
        (uint32_t)out,
        T33_DBG_ADDR);

    /* 5. Writeback + invalidate 64-byte debug block so HPI / DFI 0x02 sees fresh DDR2 */
    BCACHE_WBINV_ADDR((void *)0x80A70000u, 64u, 1u);
}
