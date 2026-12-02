-e tpf_publish_hook

MEMORY
{
    CAVE : origin = 0x81300000, length = 0x00004000
}

SECTIONS
{
    GROUP > CAVE
    {
        .tpf_entry
        .text
        .const
    }
}
