/*
 * tpf_dsp.c -- TSR plausibility filter, DSP cave entry (F1FT-14F397-BE).
 *
 * Hook: the three stock calls of the SR-result publisher
 *     0x811F9F70  CALLP.S2 0x811BDCC0,B3   (stock 0x1F87AC13)
 *     0x811FA028  CALLP.S2 0x811BDCC0,B3   (stock 0x1F879413)
 *     0x811FA090  CALLP.S2 0x811BDCC0,B3   (stock 0x1F878813)
 * are redirected to tpf_publish_hook (linked at 0x81300000). All three pass
 *     A4 = 0x8080E820 (SR result table, 0x36C B)
 *     B4 = 0x8080EB8C (frame timestamp word)
 *     A6 = 0x8080EB90 (aux block)
 * 0x811BDCC0 copies the table it receives (memcpy 876 B) into the 0x17
 * provider buffer 0x80A52B3C that the 0x2010 packer sends to the host.
 * We hand it a FILTERED PRIVATE COPY instead; the DSP-internal table at
 * 0x8080E820 is never written, so the DSP's own tracker state is untouched.
 *
 * RAM (free DDR2, 0 refs in stock image, outside 0x81000000..0x813FFFFF):
 *     0x80C80000  filtered table copy (876 B)
 *     0x80C80400  tpf_state_t (272 B)
 *     0x80C80800  tpf_telem_t (64 B, written back with BCACHE_wbInv)
 */
#include <stdint.h>
#include "tpf_core.h"

typedef void (*publish_fn_t)(const uint32_t *tbl, const uint32_t *ts, void *aux);
typedef void (*bcache_wbinv_fn_t)(void *ptr, uint32_t len, uint32_t wait);

#define TPF_ORIG_PUBLISH  ((publish_fn_t)0x811BDCC0u)
#define TPF_BCACHE_WBINV  ((bcache_wbinv_fn_t)0x8121BA10u)
#define TPF_STOCK_TABLE   ((const uint32_t *)0x8080E820u)
#define TPF_VEGO_BITS     (*(const volatile uint32_t *)0x80A54B94u)
#define TPF_VEGO_VALID    (*(const volatile uint32_t *)0x80A54BB0u)
#define TPF_OUT_TABLE     ((uint32_t *)0x80C80000u)
#define TPF_STATE         ((tpf_state_t *)0x80C80400u)
#define TPF_TELEM         ((tpf_telem_t *)0x80C80800u)

#pragma FUNC_CANNOT_INLINE(tpf_run)
static void tpf_run(const uint32_t *tbl, const uint32_t *ts)
{
    tpf_telem_t *tm = TPF_TELEM;
    tpf_filter(tbl, TPF_OUT_TABLE, TPF_STATE, tm, TPF_VEGO_BITS, TPF_VEGO_VALID);
    tm->ts = (ts != 0) ? *ts : 0u;
    TPF_BCACHE_WBINV((void *)tm, (uint32_t)sizeof(tpf_telem_t), 1u);
}

#pragma CODE_SECTION(tpf_publish_hook, ".tpf_entry")
void tpf_publish_hook(const uint32_t *tbl, const uint32_t *ts, void *aux)
{
    const uint32_t *pub = tbl;
    if (tbl == TPF_STOCK_TABLE) {        /* only the known table; else fail-open */
        tpf_run(tbl, ts);
        pub = TPF_OUT_TABLE;
    }
    TPF_ORIG_PUBLISH(pub, ts, aux);
}
