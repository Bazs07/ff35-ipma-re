-e t30_smoke_hook

MEMORY
{
    CAVE : origin = 0x81221200, length = 0x0000EE00
}

SECTIONS
{
    .t30_entry : > CAVE
    .text      : > CAVE
    .const     : > CAVE
}
