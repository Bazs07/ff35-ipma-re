/*
 * tpf_core.h -- TSR plausibility filter (TPF), platform-independent core.
 *
 * Target: Ford Focus Mk3.5 IPMA (Continental CSF2F0), DSP F1FT-14F397-BE
 *         (TI DM6437, C64x+). The same file is compiled by TI cl6x (cave
 *         build) and by host gcc (bit-exact test shim against the Python
 *         reference model in ../model/tpf_model.py).
 *
 * Contract (do-no-harm):
 *   - Input : the 0x36C-byte SR result table (219 x u32) that the stock code
 *             passes to the publisher 0x811BDCC0 (A4 = 0x8080E820).
 *             [0] = record count (0..8); record i = words 1+27*i .. 27+27*i
 *             (0x6C B); words 217/218 (+0x364/+0x368) trailing status.
 *   - Output: a copy of the input in which some sign records are REMOVED
 *             (count lowered, survivors compacted in original order, freed
 *             slots zeroed exactly like the stock memset leaves unused slots).
 *             Surviving records are bit-identical copies. Nothing is ever
 *             added or modified -> the filter can only DROP or DELAY.
 *   - Fail-open: invalid count (>8) -> output = exact input copy.
 *                invalid/absent v_ego -> speed rule R1 skipped.
 *                track id <= 0 or class not handled -> record passes.
 *
 * Integer-only: no float ops, no division/modulo -> no RTS calls, no B14.
 */
#ifndef TPF_CORE_H
#define TPF_CORE_H

#include <stdint.h>

#define TPF_TBL_WORDS     219u     /* 0x36C / 4                       */
#define TPF_REC_WORDS     27u      /* 0x6C / 4                        */
#define TPF_MAX_RECS      8u
#define TPF_W_ID          0u       /* E+0x00 track id (s32, >0 used)  */
#define TPF_W_CONFIRMED   1u       /* E+0x04 confirmed flag           */
#define TPF_W_CODE        8u       /* E+0x20 6-digit StVO code        */
#define TPF_W_SUPPL       12u      /* E+0x30 normalized suppl code    */
#define TPF_SUPPL_PRESENT 100000   /* 0x811D3760 output for valid plate */

#define TPF_HIST_N        16u
#define TPF_GAP_MAX       3u       /* calls a track may be absent      */
#define TPF_N_RESTRICT    2u       /* streak needed: restrictive sign  */
#define TPF_N_PERMISSIVE  3u       /* streak needed: permissive sign   */
#define TPF_R1_MAX_LIMIT  40       /* R1 only for limits 5..40 km/h    */
#define TPF_VEGO_MAX_BITS 0x42A6999Au /* 83.3f m/s, stock 0x811E2AEC  */

#define TPF_MAGIC         0x54504631u /* "TPF1" */
#define TPF_VERSION       0x00010000u

enum {
    TPF_CLS_OTHER = 0,
    TPF_CLS_SPEED = 1,       /* 274505..274691 (x%5 in {0,1})         */
    TPF_CLS_END_SPEED = 2,   /* 278505..278691, 278200/1, 278300/1     */
    TPF_CLS_END_ALL = 3,     /* 282000/1                               */
    TPF_CLS_NO_OVT = 4,      /* 276000/1, 277000/1                     */
    TPF_CLS_END_OVT = 5      /* 280000/1, 280100/1, 281000/1           */
};

typedef struct {
    int32_t  id;      /* DSP track id, 0 = empty slot */
    int32_t  code;    /* last StVO code seen on this track */
    uint32_t last;    /* call index of last sighting */
    uint32_t streak;  /* consecutive sightings with the same code */
} tpf_hist_t;

typedef struct {
    uint32_t   magic;
    uint32_t   magic_inv;
    uint32_t   now;          /* call counter */
    int32_t    last_limit;   /* last passed unconditional limit, 0 = unknown */
    tpf_hist_t hist[TPF_HIST_N];
} tpf_state_t;               /* 16 + 256 = 272 B */

typedef struct {
    uint32_t magic;          /* +0x00 "TPF1" */
    uint32_t calls;          /* +0x04 */
    uint32_t in_recs;        /* +0x08 total records seen */
    uint32_t out_recs;       /* +0x0C total records published */
    uint32_t drop_r1;        /* +0x10 speed-plausibility drops */
    uint32_t drop_r2;        /* +0x14 stability (delay) drops */
    uint32_t failopen;       /* +0x18 invalid-table pass-throughs */
    int32_t  last_limit;     /* +0x1C */
    uint32_t v_bits;         /* +0x20 v_ego f32 bits as read */
    uint32_t v_valid;        /* +0x24 v_ego valid word as read */
    uint32_t last_in;        /* +0x28 */
    uint32_t last_out;       /* +0x2C */
    int32_t  last_drop_code; /* +0x30 */
    uint32_t unconfirmed;    /* +0x34 records with E+0x04 != 1 */
    uint32_t version;        /* +0x38 */
    uint32_t ts;             /* +0x3C stock frame timestamp *(0x8080EB8C) */
} tpf_telem_t;               /* 64 B */

/* R1 thresholds: v_ego (m/s, IEEE-754 bits) above which a limit L is
 * implausible: v_kmh > 2*L + 50.  Index = L/5 - 1, L = 5..40.
 * Bits generated and cross-checked by model/tpf_model.py (r1_table()). */
static const uint32_t tpf_r1_thr_bits[8] = {
    0x41855555u, /* L= 5:  60 km/h = 16.666666 m/s */
    0x419B8E39u, /* L=10:  70 km/h = 19.444445 m/s */
    0x41B1C71Cu, /* L=15:  80 km/h = 22.222221 m/s */
    0x41C80000u, /* L=20:  90 km/h = 25.000000 m/s */
    0x41DE38E4u, /* L=25: 100 km/h = 27.777779 m/s */
    0x41F471C7u, /* L=30: 110 km/h = 30.555555 m/s */
    0x42055555u, /* L=35: 120 km/h = 33.333332 m/s */
    0x421071C7u  /* L=40: 130 km/h = 36.111111 m/s */
};

/* floor(d/5) for 0 <= d <= 200, exact (no RTS divide). */
static inline int32_t tpf_div5(int32_t d) { return (d * 13108) >> 16; }

static inline uint32_t tpf_classify(int32_t code, int32_t *limit)
{
    int32_t d, r;
    *limit = 0;
    if (code >= 274505 && code <= 274691) {
        d = code - 274500;
        r = d - 5 * tpf_div5(d);
        if (r == 0) { *limit = d;     return TPF_CLS_SPEED; }
        if (r == 1) { *limit = d - 1; return TPF_CLS_SPEED; }
        return TPF_CLS_OTHER;
    }
    if (code >= 278505 && code <= 278691) {
        d = code - 278500;
        r = d - 5 * tpf_div5(d);
        if (r == 0 || r == 1) return TPF_CLS_END_SPEED;
        return TPF_CLS_OTHER;
    }
    if (code == 278200 || code == 278201 || code == 278300 || code == 278301)
        return TPF_CLS_END_SPEED;
    if (code == 282000 || code == 282001)
        return TPF_CLS_END_ALL;
    if (code == 276000 || code == 276001 || code == 277000 || code == 277001)
        return TPF_CLS_NO_OVT;
    if (code == 280000 || code == 280001 || code == 280100 || code == 280101 ||
        code == 281000 || code == 281001)
        return TPF_CLS_END_OVT;
    return TPF_CLS_OTHER;
}

/* Find or allocate the history entry of a track and update its streak. */
static inline uint32_t tpf_touch(tpf_state_t *st, int32_t id, int32_t code)
{
    uint32_t e, victim = TPF_HIST_N, oldest_age = 0, age;
    tpf_hist_t *h;
    for (e = 0; e < TPF_HIST_N; e++) {
        if (st->hist[e].id == id) { victim = e; break; }
    }
    if (victim == TPF_HIST_N) {
        for (e = 0; e < TPF_HIST_N; e++) {
            if (st->hist[e].id == 0) { victim = e; break; }
        }
    }
    if (victim == TPF_HIST_N) {
        victim = 0;
        for (e = 0; e < TPF_HIST_N; e++) {
            age = st->now - st->hist[e].last;
            if (age > oldest_age) { oldest_age = age; victim = e; }
        }
        st->hist[victim].id = 0;            /* force re-init below */
    }
    h = &st->hist[victim];
    if (h->id != id || h->code != code || (st->now - h->last) > TPF_GAP_MAX) {
        h->id = id;
        h->code = code;
        h->streak = 1u;
    } else if (h->last != st->now) {
        if (h->streak < 0xFFFFu) h->streak++;
    }
    h->last = st->now;
    return h->streak;
}

static inline void tpf_init_if_needed(tpf_state_t *st, tpf_telem_t *tm)
{
    uint32_t e;
    if (st->magic != TPF_MAGIC || st->magic_inv != ~TPF_MAGIC) {
        st->magic = TPF_MAGIC;
        st->magic_inv = ~TPF_MAGIC;
        st->now = 0u;
        st->last_limit = 0;
        for (e = 0; e < TPF_HIST_N; e++) {
            st->hist[e].id = 0; st->hist[e].code = 0;
            st->hist[e].last = 0u; st->hist[e].streak = 0u;
        }
    }
    if (tm->magic != TPF_MAGIC || tm->version != TPF_VERSION) {
        uint32_t *w = (uint32_t *)tm;
        for (e = 0; e < 16u; e++) w[e] = 0u;
        tm->magic = TPF_MAGIC;
        tm->version = TPF_VERSION;
    }
}

/*
 * Main entry. in/out: 219-word tables (must not alias). Returns the number
 * of published records.
 */
static inline uint32_t tpf_filter(const uint32_t *in, uint32_t *out,
                                  tpf_state_t *st, tpf_telem_t *tm,
                                  uint32_t v_bits, uint32_t v_valid)
{
    uint32_t k, i, j, n, cls, streak, need, keep_mask = 0u, unconf = 0u;
    int32_t id, code, suppl, limit, snap_limit, new_min = 0, reset = 0;
    int v_ok;
    const uint32_t *rec;

    tpf_init_if_needed(st, tm);
    tm->calls++;
    tm->v_bits = v_bits;
    tm->v_valid = v_valid;

    for (k = 0; k < TPF_TBL_WORDS; k++) out[k] = in[k];

    n = in[0];
    if (n > TPF_MAX_RECS) {          /* fail-open: publish untouched */
        tm->failopen++;
        tm->last_in = n;
        tm->last_out = n;
        return n;
    }

    st->now++;
    snap_limit = st->last_limit;
    v_ok = (v_valid == 1u) && ((v_bits & 0x80000000u) == 0u) &&
           (v_bits <= TPF_VEGO_MAX_BITS);

    for (i = 0; i < n; i++) {
        rec = in + 1u + TPF_REC_WORDS * i;
        id = (int32_t)rec[TPF_W_ID];
        code = (int32_t)rec[TPF_W_CODE];
        suppl = (int32_t)rec[TPF_W_SUPPL];
        if (rec[TPF_W_CONFIRMED] != 1u) unconf++;

        cls = tpf_classify(code, &limit);
        if (cls == TPF_CLS_OTHER || id <= 0) {   /* not handled: pass */
            keep_mask |= 1u << i;
            continue;
        }
        streak = tpf_touch(st, id, code);

        /* R1: low limit at implausibly high ego speed -> drop */
        if (cls == TPF_CLS_SPEED && v_ok && limit <= TPF_R1_MAX_LIMIT &&
            v_bits > tpf_r1_thr_bits[tpf_div5(limit) - 1]) {
            tm->drop_r1++;
            tm->last_drop_code = code;
            continue;
        }

        /* R2: stability gate, stricter for permissive signs */
        if (cls == TPF_CLS_NO_OVT ||
            (cls == TPF_CLS_SPEED && snap_limit > 0 && limit <= snap_limit))
            need = TPF_N_RESTRICT;
        else
            need = TPF_N_PERMISSIVE;
        if (streak < need) {
            tm->drop_r2++;
            tm->last_drop_code = code;
            continue;
        }

        keep_mask |= 1u << i;
        if (cls == TPF_CLS_SPEED && suppl != TPF_SUPPL_PRESENT) {
            if (new_min == 0 || limit < new_min) new_min = limit;
        }
        if (cls == TPF_CLS_END_SPEED || cls == TPF_CLS_END_ALL) reset = 1;
    }

    /* compact survivors in order; zero freed slots (stock-identical idle state) */
    j = 0;
    for (i = 0; i < n; i++) {
        if (keep_mask & (1u << i)) {
            if (j != i) {
                for (k = 0; k < TPF_REC_WORDS; k++)
                    out[1u + TPF_REC_WORDS * j + k] = in[1u + TPF_REC_WORDS * i + k];
            }
            j++;
        }
    }
    for (i = j; i < n; i++)
        for (k = 0; k < TPF_REC_WORDS; k++)
            out[1u + TPF_REC_WORDS * i + k] = 0u;
    out[0] = j;

    if (new_min != 0) st->last_limit = new_min;
    else if (reset) st->last_limit = 0;

    tm->in_recs += n;
    tm->out_recs += j;
    tm->last_in = n;
    tm->last_out = j;
    tm->unconfirmed += unconf;
    tm->last_limit = st->last_limit;
    return j;
}

#endif /* TPF_CORE_H */
