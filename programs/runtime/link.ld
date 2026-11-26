/*
 * link.ld - where each part of a C program goes in the rvcoh address space.
 *
 *   IMEM 0x0000_0000 : instructions only (.text). The hart fetches from here.
 *   DMEM 0x8000_0000 : all data (.rodata .data .bss) and the per-core stacks.
 *                      Every load/store goes through the L1 data cache.
 *
 * The real sizes of IMEM and DMEM come from the simulator config
 * (imem.size, dmem.size), not from this file. LENGTH below is only an upper
 * bound; the ELF loader checks that every segment fits the configured size.
 *
 * Stacks are NOT placed here: at reset the simulator sets each hart's sp to
 * the top of its own stack at the end of DMEM (see docs/platform.md).
 */

OUTPUT_ARCH("riscv")
ENTRY(_start)

MEMORY
{
    IMEM (rx)  : ORIGIN = 0x00000000, LENGTH = 0x80000000
    DMEM (rw)  : ORIGIN = 0x80000000, LENGTH = 0x80000000
}

SECTIONS
{
    /* Code. crt0's _start goes first so that it sits at address 0x0. */
    .text : {
        KEEP(*(.text.start))
        *(.text .text.*)
    } > IMEM

    /* Read-only data (string literals, const tables) lives in DMEM, because
       the hart can only load data from DMEM. */
    .rodata : {
        *(.rodata .rodata.* .srodata .srodata.*)
    } > DMEM

    /* Initialized global variables. */
    .data : {
        *(.data .data.* .sdata .sdata.*)
    } > DMEM

    /* Zero-initialized global variables. The ELF loader fills them with 0;
       crt0 does not clear them (all harts run crt0 at the same time). */
    .bss (NOLOAD) : {
        *(.bss .bss.* .sbss .sbss.* COMMON)
    } > DMEM

    /* First free DMEM address after all program data. */
    _end = .;

    /* Sections we never use on this bare-metal platform. */
    /DISCARD/ : {
        *(.comment)
        *(.note .note.*)
        *(.eh_frame .eh_frame_hdr)
        *(.riscv.attributes)
    }
}
