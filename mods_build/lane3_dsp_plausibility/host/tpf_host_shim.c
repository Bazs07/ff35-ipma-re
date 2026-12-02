/* Host build of the unmodified tpf_core.h for bit-exact comparison with
 * model/tpf_model.py (gcc -Wall -Wextra -Werror -O2 -std=c99 -shared). */
#include <stdint.h>
#include "../src/tpf_core.h"

#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

EXPORT uint32_t tpf_host_filter(const uint32_t *in, uint32_t *out, uint32_t *state_words,
                                uint32_t *telem_words, uint32_t v_bits, uint32_t v_valid)
{
    return tpf_filter(in, out, (tpf_state_t *)state_words, (tpf_telem_t *)telem_words,
                      v_bits, v_valid);
}

EXPORT uint32_t tpf_host_sizes(void)
{
    return ((uint32_t)sizeof(tpf_state_t) << 16) | (uint32_t)sizeof(tpf_telem_t);
}

EXPORT uint32_t tpf_host_classify(int32_t code, int32_t *limit)
{
    return tpf_classify(code, limit);
}
