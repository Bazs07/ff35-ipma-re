-e t33_lane_hook

MEMORY
{
    DDR2_HOOK_CODE : origin = 0x81221200, length = 0x0000EE00
    DDR2_HOOK_DATA : origin = 0x80A70000, length = 0x00010000
}

SECTIONS
{
    .t33_entry : > DDR2_HOOK_CODE
    .text      : > DDR2_HOOK_CODE
    .const     : > DDR2_HOOK_CODE
    .bss       : > DDR2_HOOK_DATA
    .far       : > DDR2_HOOK_DATA
    .neardata  : > DDR2_HOOK_DATA
    .fardata   : > DDR2_HOOK_DATA
    .data      : > DDR2_HOOK_DATA
}
