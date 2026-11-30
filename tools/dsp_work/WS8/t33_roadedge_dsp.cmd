-e t33_roadedge_hook

MEMORY
{
    CAVE : origin = 0x81221200, length = 0x0000EE00
}

SECTIONS
{
    GROUP : > CAVE
    {
        .t33_entry
        .text
        .const
    }
}
