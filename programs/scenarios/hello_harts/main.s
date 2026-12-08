	.file	"main.c"
	.option nopic
	.option norelax
	.attribute arch, "rv32i2p1_m2p0_a2p1_zmmul1p0_zaamo1p0_zalrsc1p0"
	.attribute unaligned_access, 0
	.attribute stack_align, 16
	.text
.Ltext0:
	.cfi_sections	.debug_frame
	.section	.rodata.main.str1.4,"aMS",@progbits,1
	.align	2
.LC0:
	.string	"Hello from Hart "
	.align	2
.LC1:
	.string	"OK\n"
	.align	2
.LC2:
	.string	"done"
	.section	.text.main,"ax",@progbits
	.align	2
	.globl	main
	.type	main, @function
main:
.LVL0:
.LFB3:
.LM1:
	.cfi_startproc
.LM2:
	addi	sp,sp,-32
	.cfi_def_cfa_offset 32
	sw	ra,28(sp)
	sw	s0,24(sp)
	.cfi_offset 1, -4
	.cfi_offset 8, -8
	mv	s0,a0
.LM3:
.LM4:
	lui	a0,%hi(.LC0)
.LVL1:
.LM5:
	addi	a0,a0,%lo(.LC0)
	call	print_str
.LVL2:
.LM6:
.LBB14:
.LBI14:
.LM7:
.LBB15:
.LM8:
.LBE15:
.LBE14:
.LM9:
	addi	a0,s0,48
.LVL3:
.LBB19:
.LBB18:
.LM10:
	sb	a0,15(sp)
.LM11:
.LVL4:
.LBB16:
.LBI16:
.LM12:
.LBB17:
.LM13:
.LM14:
	li	a0,1
.LVL5:
.LM15:
.LM16:
	addi	a1,sp,15
.LVL6:
.LM17:
.LM18:
	mv	a2,a0
.LM19:
.LM20:
	li	a7,64
.LM21:
 #APP
# 41 "programs/runtime/rvcoh.h" 1
	ecall
# 0 "" 2
.LM22:
.LVL7:
.LM23:
 #NO_APP
.LBE17:
.LBE16:
.LM24:
.LM25:
.LBE18:
.LBE19:
.LM26:
.LBB20:
.LBI20:
.LM27:
.LBB21:
.LM28:
.LM29:
	li	a5,10
	sb	a5,15(sp)
.LM30:
.LVL8:
.LBB22:
.LBI22:
.LM31:
.LBB23:
.LM32:
.LM33:
	mv	a0,a2
.LM34:
.LM35:
.LM36:
.LM37:
 #APP
# 41 "programs/runtime/rvcoh.h" 1
	ecall
# 0 "" 2
.LM38:
.LVL9:
.LM39:
 #NO_APP
.LBE23:
.LBE22:
.LM40:
.LM41:
.LBE21:
.LBE20:
.LM42:
.LBB24:
.LBI24:
.LM43:
.LBB25:
.LM44:
.LM45:
	mv	a0,a2
.LM46:
.LM47:
	lui	a1,%hi(.LC1)
	addi	a1,a1,%lo(.LC1)
.LM48:
.LM49:
	li	a2,3
.LM50:
.LM51:
 #APP
# 41 "programs/runtime/rvcoh.h" 1
	ecall
# 0 "" 2
.LM52:
.LVL10:
.LM53:
 #NO_APP
.LBE25:
.LBE24:
.LM54:
	beq	a0,a2,.L5
.LM55:
	li	a0,1
.L1:
.LM56:
	lw	ra,28(sp)
	.cfi_remember_state
	.cfi_restore 1
	lw	s0,24(sp)
	.cfi_restore 8
.LVL11:
.LM57:
	addi	sp,sp,32
	.cfi_def_cfa_offset 0
	jr	ra
.LVL12:
.L5:
	.cfi_restore_state
.LM58:
	lui	a0,%hi(.LC2)
	addi	a0,a0,%lo(.LC2)
	call	print_str
.LVL13:
.LM59:
.LM60:
	li	a0,0
	j	.L1
	.cfi_endproc
.LFE3:
	.size	main, .-main
	.text
.Letext0:
	.section	.debug_info,"",@progbits
.Ldebug_info0:
	.4byte	0x2a9
	.2byte	0x5
	.byte	0x1
	.byte	0x4
	.4byte	.Ldebug_abbrev0
	.uleb128 0xc
	.4byte	.LASF9
	.byte	0x1d
	.byte	0x3
	.4byte	0x31647
	.4byte	.LASF0
	.4byte	.LASF1
	.4byte	.LLRL14
	.4byte	0
	.4byte	.Ldebug_line0
	.uleb128 0x5
	.byte	0x8
	.byte	0x7
	.4byte	.LASF2
	.uleb128 0x5
	.byte	0x4
	.byte	0x7
	.4byte	.LASF3
	.uleb128 0xd
	.4byte	.LASF10
	.byte	0x2
	.byte	0x4a
	.byte	0x6
	.4byte	0x4b
	.uleb128 0xe
	.4byte	0x4b
	.byte	0
	.uleb128 0x6
	.4byte	0x57
	.uleb128 0x5
	.byte	0x1
	.byte	0x8
	.4byte	.LASF4
	.uleb128 0xf
	.4byte	0x50
	.uleb128 0x10
	.4byte	.LASF11
	.byte	0x1
	.byte	0x4
	.byte	0x5
	.4byte	0x226
	.4byte	.LFB3
	.4byte	.LFE3-.LFB3
	.uleb128 0x1
	.byte	0x9c
	.4byte	0x226
	.uleb128 0x7
	.4byte	.LASF5
	.byte	0xe
	.4byte	0x226
	.4byte	.LLST0
	.4byte	.LVUS0
	.uleb128 0x7
	.4byte	.LASF6
	.byte	0x1a
	.4byte	0x226
	.4byte	.LLST1
	.4byte	.LVUS1
	.uleb128 0x11
	.4byte	0x22d
	.4byte	.LBI14
	.byte	0x6
	.4byte	.LLRL2
	.byte	0x1
	.byte	0x8
	.byte	0x5
	.4byte	0x11b
	.uleb128 0x2
	.4byte	0x23b
	.4byte	.LLST3
	.4byte	.LVUS3
	.uleb128 0x1
	.4byte	0x244
	.uleb128 0x2
	.byte	0x91
	.sleb128 -17
	.uleb128 0x8
	.4byte	0x24f
	.4byte	.LBI16
	.byte	0xb
	.4byte	.LBB16
	.4byte	.LBE16-.LBB16
	.uleb128 0x2
	.4byte	0x25d
	.4byte	.LLST4
	.4byte	.LVUS4
	.uleb128 0x2
	.4byte	0x267
	.4byte	.LLST5
	.4byte	.LVUS5
	.uleb128 0x2
	.4byte	0x272
	.4byte	.LLST4
	.4byte	.LVUS4
	.uleb128 0x1
	.4byte	0x27d
	.uleb128 0x1
	.byte	0x5a
	.uleb128 0x1
	.4byte	0x287
	.uleb128 0x1
	.byte	0x5b
	.uleb128 0x1
	.4byte	0x291
	.uleb128 0x1
	.byte	0x5c
	.uleb128 0x1
	.4byte	0x29b
	.uleb128 0x1
	.byte	0x61
	.byte	0
	.byte	0
	.uleb128 0x9
	.4byte	0x22d
	.4byte	.LBI20
	.byte	0x1a
	.4byte	.LBB20
	.4byte	.LBE20-.LBB20
	.byte	0x9
	.byte	0x5
	.4byte	0x19f
	.uleb128 0x2
	.4byte	0x23b
	.4byte	.LLST7
	.4byte	.LVUS7
	.uleb128 0x1
	.4byte	0x244
	.uleb128 0x2
	.byte	0x91
	.sleb128 -17
	.uleb128 0x8
	.4byte	0x24f
	.4byte	.LBI22
	.byte	0x1e
	.4byte	.LBB22
	.4byte	.LBE22-.LBB22
	.uleb128 0x2
	.4byte	0x25d
	.4byte	.LLST8
	.4byte	.LVUS8
	.uleb128 0x2
	.4byte	0x267
	.4byte	.LLST9
	.4byte	.LVUS9
	.uleb128 0x2
	.4byte	0x272
	.4byte	.LLST8
	.4byte	.LVUS8
	.uleb128 0x1
	.4byte	0x27d
	.uleb128 0x1
	.byte	0x5a
	.uleb128 0x1
	.4byte	0x287
	.uleb128 0x1
	.byte	0x5b
	.uleb128 0x1
	.4byte	0x291
	.uleb128 0x1
	.byte	0x5c
	.uleb128 0x1
	.4byte	0x29b
	.uleb128 0x1
	.byte	0x61
	.byte	0
	.byte	0
	.uleb128 0x9
	.4byte	0x24f
	.4byte	.LBI24
	.byte	0x2a
	.4byte	.LBB24
	.4byte	.LBE24-.LBB24
	.byte	0xa
	.byte	0x9
	.4byte	0x1fb
	.uleb128 0x2
	.4byte	0x25d
	.4byte	.LLST11
	.4byte	.LVUS11
	.uleb128 0x2
	.4byte	0x267
	.4byte	.LLST12
	.4byte	.LVUS12
	.uleb128 0x2
	.4byte	0x272
	.4byte	.LLST13
	.4byte	.LVUS13
	.uleb128 0x1
	.4byte	0x27d
	.uleb128 0x1
	.byte	0x5a
	.uleb128 0x1
	.4byte	0x287
	.uleb128 0x1
	.byte	0x5b
	.uleb128 0x1
	.4byte	0x291
	.uleb128 0x1
	.byte	0x5c
	.uleb128 0x1
	.4byte	0x29b
	.uleb128 0x1
	.byte	0x61
	.byte	0
	.uleb128 0x12
	.4byte	.LVL2
	.4byte	0x39
	.4byte	0x212
	.uleb128 0xa
	.uleb128 0x1
	.byte	0x5a
	.uleb128 0x5
	.byte	0x3
	.4byte	.LC0
	.byte	0
	.uleb128 0x13
	.4byte	.LVL13
	.4byte	0x39
	.uleb128 0xa
	.uleb128 0x1
	.byte	0x5a
	.uleb128 0x5
	.byte	0x3
	.4byte	.LC2
	.byte	0
	.byte	0
	.uleb128 0x14
	.byte	0x4
	.byte	0x5
	.string	"int"
	.uleb128 0xb
	.4byte	.LASF7
	.byte	0x39
	.4byte	0x226
	.4byte	0x24f
	.uleb128 0x4
	.string	"c"
	.byte	0x39
	.byte	0x1f
	.4byte	0x226
	.uleb128 0x3
	.string	"ch"
	.byte	0x3b
	.byte	0xa
	.4byte	0x50
	.byte	0
	.uleb128 0xb
	.4byte	.LASF8
	.byte	0x23
	.4byte	0x226
	.4byte	0x2a6
	.uleb128 0x4
	.string	"fd"
	.byte	0x23
	.byte	0x21
	.4byte	0x226
	.uleb128 0x4
	.string	"buf"
	.byte	0x23
	.byte	0x31
	.4byte	0x2a6
	.uleb128 0x4
	.string	"len"
	.byte	0x23
	.byte	0x3a
	.4byte	0x226
	.uleb128 0x3
	.string	"a0"
	.byte	0x25
	.byte	0x12
	.4byte	0x226
	.uleb128 0x3
	.string	"a1"
	.byte	0x26
	.byte	0x1a
	.4byte	0x2a6
	.uleb128 0x3
	.string	"a2"
	.byte	0x27
	.byte	0x12
	.4byte	0x226
	.uleb128 0x3
	.string	"a7"
	.byte	0x28
	.byte	0x12
	.4byte	0x226
	.byte	0
	.uleb128 0x6
	.4byte	0x2ab
	.uleb128 0x15
	.byte	0
	.section	.debug_abbrev,"",@progbits
.Ldebug_abbrev0:
	.uleb128 0x1
	.uleb128 0x34
	.byte	0
	.uleb128 0x31
	.uleb128 0x13
	.uleb128 0x2
	.uleb128 0x18
	.byte	0
	.byte	0
	.uleb128 0x2
	.uleb128 0x5
	.byte	0
	.uleb128 0x31
	.uleb128 0x13
	.uleb128 0x2
	.uleb128 0x17
	.uleb128 0x2137
	.uleb128 0x17
	.byte	0
	.byte	0
	.uleb128 0x3
	.uleb128 0x34
	.byte	0
	.uleb128 0x3
	.uleb128 0x8
	.uleb128 0x3a
	.uleb128 0x21
	.sleb128 2
	.uleb128 0x3b
	.uleb128 0xb
	.uleb128 0x39
	.uleb128 0xb
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x4
	.uleb128 0x5
	.byte	0
	.uleb128 0x3
	.uleb128 0x8
	.uleb128 0x3a
	.uleb128 0x21
	.sleb128 2
	.uleb128 0x3b
	.uleb128 0xb
	.uleb128 0x39
	.uleb128 0xb
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x5
	.uleb128 0x24
	.byte	0
	.uleb128 0xb
	.uleb128 0xb
	.uleb128 0x3e
	.uleb128 0xb
	.uleb128 0x3
	.uleb128 0xe
	.byte	0
	.byte	0
	.uleb128 0x6
	.uleb128 0xf
	.byte	0
	.uleb128 0xb
	.uleb128 0x21
	.sleb128 4
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x7
	.uleb128 0x5
	.byte	0
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x3a
	.uleb128 0x21
	.sleb128 1
	.uleb128 0x3b
	.uleb128 0x21
	.sleb128 4
	.uleb128 0x39
	.uleb128 0xb
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x2
	.uleb128 0x17
	.uleb128 0x2137
	.uleb128 0x17
	.byte	0
	.byte	0
	.uleb128 0x8
	.uleb128 0x1d
	.byte	0x1
	.uleb128 0x31
	.uleb128 0x13
	.uleb128 0x52
	.uleb128 0x1
	.uleb128 0x2138
	.uleb128 0xb
	.uleb128 0x11
	.uleb128 0x1
	.uleb128 0x12
	.uleb128 0x6
	.uleb128 0x58
	.uleb128 0x21
	.sleb128 2
	.uleb128 0x59
	.uleb128 0x21
	.sleb128 60
	.uleb128 0x57
	.uleb128 0x21
	.sleb128 5
	.byte	0
	.byte	0
	.uleb128 0x9
	.uleb128 0x1d
	.byte	0x1
	.uleb128 0x31
	.uleb128 0x13
	.uleb128 0x52
	.uleb128 0x1
	.uleb128 0x2138
	.uleb128 0xb
	.uleb128 0x11
	.uleb128 0x1
	.uleb128 0x12
	.uleb128 0x6
	.uleb128 0x58
	.uleb128 0x21
	.sleb128 1
	.uleb128 0x59
	.uleb128 0xb
	.uleb128 0x57
	.uleb128 0xb
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0xa
	.uleb128 0x49
	.byte	0
	.uleb128 0x2
	.uleb128 0x18
	.uleb128 0x7e
	.uleb128 0x18
	.byte	0
	.byte	0
	.uleb128 0xb
	.uleb128 0x2e
	.byte	0x1
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x3a
	.uleb128 0x21
	.sleb128 2
	.uleb128 0x3b
	.uleb128 0xb
	.uleb128 0x39
	.uleb128 0x21
	.sleb128 19
	.uleb128 0x27
	.uleb128 0x19
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x20
	.uleb128 0x21
	.sleb128 3
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0xc
	.uleb128 0x11
	.byte	0x1
	.uleb128 0x25
	.uleb128 0xe
	.uleb128 0x13
	.uleb128 0xb
	.uleb128 0x90
	.uleb128 0xb
	.uleb128 0x91
	.uleb128 0x6
	.uleb128 0x3
	.uleb128 0x1f
	.uleb128 0x1b
	.uleb128 0x1f
	.uleb128 0x55
	.uleb128 0x17
	.uleb128 0x11
	.uleb128 0x1
	.uleb128 0x10
	.uleb128 0x17
	.byte	0
	.byte	0
	.uleb128 0xd
	.uleb128 0x2e
	.byte	0x1
	.uleb128 0x3f
	.uleb128 0x19
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x3a
	.uleb128 0xb
	.uleb128 0x3b
	.uleb128 0xb
	.uleb128 0x39
	.uleb128 0xb
	.uleb128 0x27
	.uleb128 0x19
	.uleb128 0x3c
	.uleb128 0x19
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0xe
	.uleb128 0x5
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0xf
	.uleb128 0x26
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x10
	.uleb128 0x2e
	.byte	0x1
	.uleb128 0x3f
	.uleb128 0x19
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x3a
	.uleb128 0xb
	.uleb128 0x3b
	.uleb128 0xb
	.uleb128 0x39
	.uleb128 0xb
	.uleb128 0x27
	.uleb128 0x19
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x11
	.uleb128 0x1
	.uleb128 0x12
	.uleb128 0x6
	.uleb128 0x40
	.uleb128 0x18
	.uleb128 0x7a
	.uleb128 0x19
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x11
	.uleb128 0x1d
	.byte	0x1
	.uleb128 0x31
	.uleb128 0x13
	.uleb128 0x52
	.uleb128 0x1
	.uleb128 0x2138
	.uleb128 0xb
	.uleb128 0x55
	.uleb128 0x17
	.uleb128 0x58
	.uleb128 0xb
	.uleb128 0x59
	.uleb128 0xb
	.uleb128 0x57
	.uleb128 0xb
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x12
	.uleb128 0x48
	.byte	0x1
	.uleb128 0x7d
	.uleb128 0x1
	.uleb128 0x7f
	.uleb128 0x13
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x13
	.uleb128 0x48
	.byte	0x1
	.uleb128 0x7d
	.uleb128 0x1
	.uleb128 0x7f
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x14
	.uleb128 0x24
	.byte	0
	.uleb128 0xb
	.uleb128 0xb
	.uleb128 0x3e
	.uleb128 0xb
	.uleb128 0x3
	.uleb128 0x8
	.byte	0
	.byte	0
	.uleb128 0x15
	.uleb128 0x26
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.section	.debug_loclists,"",@progbits
	.4byte	.Ldebug_loc3-.Ldebug_loc2
.Ldebug_loc2:
	.2byte	0x5
	.byte	0x4
	.byte	0
	.4byte	0
.Ldebug_loc0:
.LVUS0:
	.uleb128 0
	.uleb128 0x4
	.uleb128 0x4
	.uleb128 0x38
	.uleb128 0x38
	.uleb128 0x39
	.uleb128 0x39
	.uleb128 0
.LLST0:
	.byte	0x6
	.4byte	.LVL0
	.byte	0x4
	.uleb128 .LVL0-.LVL0
	.uleb128 .LVL1-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL1-.LVL0
	.uleb128 .LVL11-.LVL0
	.uleb128 0x1
	.byte	0x58
	.byte	0x4
	.uleb128 .LVL11-.LVL0
	.uleb128 .LVL12-.LVL0
	.uleb128 0xa
	.byte	0xa3
	.uleb128 0x3
	.byte	0xa5
	.uleb128 0xa
	.uleb128 0x2b
	.byte	0xa8
	.uleb128 0x32
	.byte	0xa8
	.uleb128 0
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL12-.LVL0
	.uleb128 .LFE3-.LVL0
	.uleb128 0x1
	.byte	0x58
	.byte	0
.LVUS1:
	.uleb128 0
	.uleb128 0x5
	.uleb128 0x5
	.uleb128 0
.LLST1:
	.byte	0x6
	.4byte	.LVL0
	.byte	0x4
	.uleb128 .LVL0-.LVL0
	.uleb128 .LVL2-1-.LVL0
	.uleb128 0x1
	.byte	0x5b
	.byte	0x4
	.uleb128 .LVL2-1-.LVL0
	.uleb128 .LFE3-.LVL0
	.uleb128 0xa
	.byte	0xa3
	.uleb128 0x3
	.byte	0xa5
	.uleb128 0xb
	.uleb128 0x2b
	.byte	0xa8
	.uleb128 0x32
	.byte	0xa8
	.uleb128 0
	.byte	0x9f
	.byte	0
.LVUS3:
	.uleb128 0x6
	.uleb128 0x9
	.uleb128 0x9
	.uleb128 0xe
	.uleb128 0xe
	.uleb128 0x18
.LLST3:
	.byte	0x6
	.4byte	.LVL2
	.byte	0x4
	.uleb128 .LVL2-.LVL2
	.uleb128 .LVL3-.LVL2
	.uleb128 0x3
	.byte	0x78
	.sleb128 48
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL3-.LVL2
	.uleb128 .LVL5-.LVL2
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL5-.LVL2
	.uleb128 .LVL7-.LVL2
	.uleb128 0x3
	.byte	0x78
	.sleb128 48
	.byte	0x9f
	.byte	0
.LVUS4:
	.uleb128 0xb
	.uleb128 0x16
.LLST4:
	.byte	0x8
	.4byte	.LVL4
	.uleb128 .LVL7-.LVL4
	.uleb128 0x2
	.byte	0x31
	.byte	0x9f
	.byte	0
.LVUS5:
	.uleb128 0xb
	.uleb128 0x10
	.uleb128 0x10
	.uleb128 0x16
.LLST5:
	.byte	0x6
	.4byte	.LVL4
	.byte	0x4
	.uleb128 .LVL4-.LVL4
	.uleb128 .LVL6-.LVL4
	.uleb128 0x3
	.byte	0x91
	.sleb128 -17
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL6-.LVL4
	.uleb128 .LVL7-.LVL4
	.uleb128 0x1
	.byte	0x5b
	.byte	0
.LVUS7:
	.uleb128 0x1a
	.uleb128 0x28
.LLST7:
	.byte	0x8
	.4byte	.LVL7
	.uleb128 .LVL9-.LVL7
	.uleb128 0x2
	.byte	0x3a
	.byte	0x9f
	.byte	0
.LVUS8:
	.uleb128 0x1e
	.uleb128 0x26
.LLST8:
	.byte	0x8
	.4byte	.LVL8
	.uleb128 .LVL9-.LVL8
	.uleb128 0x2
	.byte	0x31
	.byte	0x9f
	.byte	0
.LVUS9:
	.uleb128 0x1e
	.uleb128 0x26
.LLST9:
	.byte	0x8
	.4byte	.LVL8
	.uleb128 .LVL9-.LVL8
	.uleb128 0x1
	.byte	0x5b
	.byte	0
.LVUS11:
	.uleb128 0x2a
	.uleb128 0x34
.LLST11:
	.byte	0x8
	.4byte	.LVL9
	.uleb128 .LVL10-.LVL9
	.uleb128 0x2
	.byte	0x31
	.byte	0x9f
	.byte	0
.LVUS12:
	.uleb128 0x2a
	.uleb128 0x34
.LLST12:
	.byte	0x8
	.4byte	.LVL9
	.uleb128 .LVL10-.LVL9
	.uleb128 0x6
	.byte	0x3
	.4byte	.LC1
	.byte	0x9f
	.byte	0
.LVUS13:
	.uleb128 0x2a
	.uleb128 0x34
.LLST13:
	.byte	0x8
	.4byte	.LVL9
	.uleb128 .LVL10-.LVL9
	.uleb128 0x2
	.byte	0x33
	.byte	0x9f
	.byte	0
.Ldebug_loc3:
	.section	.debug_aranges,"",@progbits
	.4byte	0x1c
	.2byte	0x2
	.4byte	.Ldebug_info0
	.byte	0x4
	.byte	0
	.2byte	0
	.2byte	0
	.4byte	.LFB3
	.4byte	.LFE3-.LFB3
	.4byte	0
	.4byte	0
	.section	.debug_rnglists,"",@progbits
.Ldebug_ranges0:
	.4byte	.Ldebug_ranges3-.Ldebug_ranges2
.Ldebug_ranges2:
	.2byte	0x5
	.byte	0x4
	.byte	0
	.4byte	0
.LLRL2:
	.byte	0x5
	.4byte	.LBB14
	.byte	0x4
	.uleb128 .LBB14-.LBB14
	.uleb128 .LBE14-.LBB14
	.byte	0x4
	.uleb128 .LBB19-.LBB14
	.uleb128 .LBE19-.LBB14
	.byte	0
.LLRL14:
	.byte	0x7
	.4byte	.LFB3
	.uleb128 .LFE3-.LFB3
	.byte	0
.Ldebug_ranges3:
	.section	.debug_line,"",@progbits
.Ldebug_line0:
	.4byte	.LELT0-.LSLT0
.LSLT0:
	.2byte	0x5
	.byte	0x4
	.byte	0
	.4byte	.LELTP0-.LASLTP0
.LASLTP0:
	.byte	0x1
	.byte	0x1
	.byte	0x1
	.byte	0xf6
	.byte	0xf2
	.byte	0xd
	.byte	0
	.byte	0x1
	.byte	0x1
	.byte	0x1
	.byte	0x1
	.byte	0
	.byte	0
	.byte	0
	.byte	0x1
	.byte	0
	.byte	0
	.byte	0x1
	.byte	0x1
	.uleb128 0x1
	.uleb128 0x1f
	.uleb128 0x3
	.4byte	.LASF1
	.4byte	.LASF12
	.4byte	.LASF13
	.byte	0x2
	.uleb128 0x1
	.uleb128 0x1f
	.uleb128 0x2
	.uleb128 0xb
	.uleb128 0x3
	.4byte	.LASF0
	.byte	0
	.4byte	.LASF14
	.byte	0x2
	.4byte	.LASF15
	.byte	0x1
.LELTP0:
	.byte	0
	.uleb128 0x5
	.byte	0x2
	.4byte	.LM1
	.byte	0x1b
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM2-.LM1
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM3-.LM2
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM4-.LM3
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM5-.LM4
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM6-.LM5
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM7-.LM6
	.byte	0x4
	.uleb128 0x2
	.byte	0x48
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM8-.LM7
	.byte	0x19
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM9-.LM8
	.byte	0x4
	.uleb128 0x1
	.byte	0x6
	.byte	0x3
	.sleb128 -51
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM10-.LM9
	.byte	0x4
	.uleb128 0x2
	.byte	0x4a
	.byte	0x5
	.uleb128 0xf
	.byte	0x9
	.2byte	.LM11-.LM10
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM12-.LM11
	.byte	0x3
	.sleb128 -25
	.byte	0x1
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM13-.LM12
	.byte	0x19
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM14-.LM13
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM15-.LM14
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM16-.LM15
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1a
	.byte	0x9
	.2byte	.LM17-.LM16
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM18-.LM17
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM19-.LM18
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM20-.LM19
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM21-.LM20
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM22-.LM21
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM23-.LM22
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM24-.LM23
	.byte	0x6
	.byte	0x2a
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM25-.LM24
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM26-.LM25
	.byte	0x4
	.uleb128 0x1
	.byte	0x6
	.byte	0x3
	.sleb128 -52
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM27-.LM26
	.byte	0x4
	.uleb128 0x2
	.byte	0x47
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM28-.LM27
	.byte	0x19
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM29-.LM28
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0xa
	.byte	0x9
	.2byte	.LM30-.LM29
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM31-.LM30
	.byte	0x3
	.sleb128 -25
	.byte	0x1
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM32-.LM31
	.byte	0x19
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM33-.LM32
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM34-.LM33
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM35-.LM34
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM36-.LM35
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM37-.LM36
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM38-.LM37
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM39-.LM38
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM40-.LM39
	.byte	0x6
	.byte	0x2a
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM41-.LM40
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM42-.LM41
	.byte	0x4
	.uleb128 0x1
	.byte	0x6
	.byte	0x3
	.sleb128 -51
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM43-.LM42
	.byte	0x4
	.uleb128 0x2
	.byte	0x30
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM44-.LM43
	.byte	0x19
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM45-.LM44
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM46-.LM45
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM47-.LM46
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1a
	.byte	0x9
	.2byte	.LM48-.LM47
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM49-.LM48
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM50-.LM49
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM51-.LM50
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM52-.LM51
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM53-.LM52
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM54-.LM53
	.byte	0x4
	.uleb128 0x1
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x3
	.sleb128 -32
	.byte	0x1
	.byte	0x5
	.uleb128 0x8
	.byte	0x9
	.2byte	.LM55-.LM54
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x18
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM56-.LM55
	.byte	0x1b
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM57-.LM56
	.byte	0x1
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM58-.LM57
	.byte	0x6
	.byte	0x15
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM59-.LM58
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM60-.LM59
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0xc
	.byte	0
	.uleb128 0x5
	.byte	0x2
	.4byte	.LFE3
	.byte	0
	.uleb128 0x1
	.byte	0x1
.LELT0:
	.section	.debug_str,"MS",@progbits,1
.LASF7:
	.string	"putchar"
.LASF3:
	.string	"unsigned int"
.LASF8:
	.string	"sys_write"
.LASF5:
	.string	"hartid"
.LASF4:
	.string	"char"
.LASF6:
	.string	"num_cores"
.LASF11:
	.string	"main"
.LASF2:
	.string	"long long unsigned int"
.LASF9:
	.string	"GNU C23 15.2.0 -mabi=ilp32 -mno-small-data-limit=0 -mno-relax -misa-spec=20191213 -march=rv32ima_zmmul_zaamo_zalrsc -g -O1 -ffreestanding -ffunction-sections -fdata-sections"
.LASF10:
	.string	"print_str"
	.section	.debug_line_str,"MS",@progbits,1
.LASF14:
	.string	"main.c"
.LASF1:
	.string	"."
.LASF0:
	.string	"programs/scenarios/hello_harts/main.c"
.LASF13:
	.string	"programs/scenarios/hello_harts"
.LASF15:
	.string	"rvcoh.h"
.LASF12:
	.string	"programs/runtime"
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC x86_64) 15.2.0"
	.section	.note.GNU-stack,"",@progbits
