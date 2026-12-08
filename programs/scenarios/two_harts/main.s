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
	.string	"My Hart ID: "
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
.LM3:
	li	a5,2
	bne	a1,a5,.L3
.LM4:
	addi	sp,sp,-32
	.cfi_def_cfa_offset 32
	sw	ra,28(sp)
	sw	s0,24(sp)
	.cfi_offset 1, -4
	.cfi_offset 8, -8
	mv	s0,a0
.LM5:
.LM6:
	lui	a5,%hi(results)
	slli	a4,a0,2
	addi	a5,a5,%lo(results)
	add	a5,a5,a4
	lw	a5,0(a5)
.LM7:
	li	a0,1
.LVL1:
.LM8:
	beq	a5,zero,.L9
.LVL2:
.L1:
.LM9:
	lw	ra,28(sp)
	.cfi_remember_state
	.cfi_restore 1
	lw	s0,24(sp)
	.cfi_restore 8
.LVL3:
.LM10:
	addi	sp,sp,32
	.cfi_def_cfa_offset 0
	jr	ra
.LVL4:
.L9:
	.cfi_restore_state
.LM11:
	sw	s1,20(sp)
	sw	s2,16(sp)
.LM12:
.LM13:
	lui	a5,%hi(inputs)
	slli	a4,s0,2
	addi	a5,a5,%lo(inputs)
	add	a5,a5,a4
	lw	a5,0(a5)
.LM14:
	addi	a5,a5,5
	.cfi_offset 9, -12
	.cfi_offset 18, -16
	mv	s1,a5
.LVL5:
.LM15:
.LM16:
	lui	a5,%hi(results)
	addi	a5,a5,%lo(results)
	add	a5,a5,a4
	mv	s2,a5
	sw	s1,0(a5)
.LM17:
	lui	a0,%hi(.LC0)
	addi	a0,a0,%lo(.LC0)
	call	print_str
.LVL6:
.LM18:
.LBB12:
.LBI12:
.LM19:
.LBB13:
.LM20:
.LBE13:
.LBE12:
.LM21:
	addi	a0,s0,48
.LVL7:
.LBB17:
.LBB16:
.LM22:
	sb	a0,15(sp)
.LM23:
.LVL8:
.LBB14:
.LBI14:
.LM24:
.LBB15:
.LM25:
.LM26:
	li	a0,1
.LVL9:
.LM27:
.LM28:
	addi	a1,sp,15
.LVL10:
.LM29:
.LM30:
	mv	a2,a0
.LM31:
.LM32:
	li	a7,64
.LM33:
 #APP
# 41 "programs/runtime/rvcoh.h" 1
	ecall
# 0 "" 2
.LM34:
.LVL11:
.LM35:
 #NO_APP
.LBE15:
.LBE14:
.LM36:
.LM37:
.LBE16:
.LBE17:
.LM38:
.LBB18:
.LBI18:
.LM39:
.LBB19:
.LM40:
.LM41:
	li	a5,10
	sb	a5,15(sp)
.LM42:
.LVL12:
.LBB20:
.LBI20:
.LM43:
.LBB21:
.LM44:
.LM45:
	mv	a0,a2
.LM46:
.LM47:
.LM48:
.LM49:
 #APP
# 41 "programs/runtime/rvcoh.h" 1
	ecall
# 0 "" 2
.LM50:
.LVL13:
.LM51:
 #NO_APP
.LBE21:
.LBE20:
.LM52:
.LM53:
.LBE19:
.LBE18:
.LM54:
.LM55:
	lw	a0,0(s2)
.LM56:
	sub	a0,a0,s1
	snez	a0,a0
	lw	s1,20(sp)
	.cfi_restore 9
.LVL14:
.LM57:
	lw	s2,16(sp)
	.cfi_restore 18
	j	.L1
.LVL15:
.L3:
	.cfi_def_cfa_offset 0
	.cfi_restore 1
	.cfi_restore 8
.LM58:
	li	a0,1
.LVL16:
.LM59:
	ret
	.cfi_endproc
.LFE3:
	.size	main, .-main
	.globl	results
	.section	.bss.results,"aw",@nobits
	.align	2
	.type	results, @object
	.size	results, 8
results:
	.zero	8
	.globl	inputs
	.section	.data.inputs,"aw"
	.align	2
	.type	inputs, @object
	.size	inputs, 8
inputs:
	.word	7
	.word	11
	.text
.Letext0:
	.section	.debug_info,"",@progbits
.Ldebug_info0:
	.4byte	0x285
	.2byte	0x5
	.byte	0x1
	.byte	0x4
	.4byte	.Ldebug_abbrev0
	.uleb128 0xc
	.4byte	.LASF12
	.byte	0x1d
	.byte	0x3
	.4byte	0x31647
	.4byte	.LASF0
	.4byte	.LASF1
	.4byte	.LLRL12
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
	.4byte	0x55
	.4byte	0x49
	.uleb128 0xe
	.4byte	0x32
	.byte	0x1
	.byte	0
	.uleb128 0x6
	.4byte	0x39
	.uleb128 0xf
	.byte	0x4
	.byte	0x5
	.string	"int"
	.uleb128 0x6
	.4byte	0x4e
	.uleb128 0x7
	.4byte	.LASF4
	.byte	0x4
	.4byte	0x49
	.uleb128 0x5
	.byte	0x3
	.4byte	inputs
	.uleb128 0x7
	.4byte	.LASF5
	.byte	0x5
	.4byte	0x49
	.uleb128 0x5
	.byte	0x3
	.4byte	results
	.uleb128 0x10
	.4byte	.LASF13
	.byte	0x2
	.byte	0x4a
	.byte	0x6
	.4byte	0x8c
	.uleb128 0x11
	.4byte	0x8c
	.byte	0
	.uleb128 0x8
	.4byte	0x98
	.uleb128 0x5
	.byte	0x1
	.byte	0x8
	.4byte	.LASF6
	.uleb128 0x12
	.4byte	0x91
	.uleb128 0x13
	.4byte	.LASF14
	.byte	0x1
	.byte	0x7
	.byte	0x5
	.4byte	0x4e
	.4byte	.LFB3
	.4byte	.LFE3-.LFB3
	.uleb128 0x1
	.byte	0x9c
	.4byte	0x209
	.uleb128 0x9
	.4byte	.LASF7
	.byte	0xe
	.4byte	0x4e
	.4byte	.LLST0
	.4byte	.LVUS0
	.uleb128 0x9
	.4byte	.LASF8
	.byte	0x1a
	.4byte	0x4e
	.4byte	.LLST1
	.4byte	.LVUS1
	.uleb128 0x14
	.4byte	.LASF9
	.byte	0x1
	.byte	0xf
	.byte	0x9
	.4byte	0x4e
	.4byte	.LLST2
	.4byte	.LVUS2
	.uleb128 0x15
	.4byte	0x209
	.4byte	.LBI12
	.byte	0x12
	.4byte	.LLRL3
	.byte	0x1
	.byte	0x12
	.byte	0x5
	.4byte	0x170
	.uleb128 0x2
	.4byte	0x217
	.4byte	.LLST4
	.4byte	.LVUS4
	.uleb128 0x1
	.4byte	0x220
	.uleb128 0x2
	.byte	0x91
	.sleb128 -17
	.uleb128 0xa
	.4byte	0x22b
	.4byte	.LBI14
	.byte	0x17
	.4byte	.LBB14
	.4byte	.LBE14-.LBB14
	.uleb128 0x2
	.4byte	0x239
	.4byte	.LLST5
	.4byte	.LVUS5
	.uleb128 0x2
	.4byte	0x243
	.4byte	.LLST6
	.4byte	.LVUS6
	.uleb128 0x2
	.4byte	0x24e
	.4byte	.LLST5
	.4byte	.LVUS5
	.uleb128 0x1
	.4byte	0x259
	.uleb128 0x1
	.byte	0x5a
	.uleb128 0x1
	.4byte	0x263
	.uleb128 0x1
	.byte	0x5b
	.uleb128 0x1
	.4byte	0x26d
	.uleb128 0x1
	.byte	0x5c
	.uleb128 0x1
	.4byte	0x277
	.uleb128 0x1
	.byte	0x61
	.byte	0
	.byte	0
	.uleb128 0x16
	.4byte	0x209
	.4byte	.LBI18
	.byte	0x26
	.4byte	.LBB18
	.4byte	.LBE18-.LBB18
	.byte	0x1
	.byte	0x13
	.byte	0x5
	.4byte	0x1f5
	.uleb128 0x2
	.4byte	0x217
	.4byte	.LLST8
	.4byte	.LVUS8
	.uleb128 0x1
	.4byte	0x220
	.uleb128 0x2
	.byte	0x91
	.sleb128 -17
	.uleb128 0xa
	.4byte	0x22b
	.4byte	.LBI20
	.byte	0x2a
	.4byte	.LBB20
	.4byte	.LBE20-.LBB20
	.uleb128 0x2
	.4byte	0x239
	.4byte	.LLST9
	.4byte	.LVUS9
	.uleb128 0x2
	.4byte	0x243
	.4byte	.LLST10
	.4byte	.LVUS10
	.uleb128 0x2
	.4byte	0x24e
	.4byte	.LLST9
	.4byte	.LVUS9
	.uleb128 0x1
	.4byte	0x259
	.uleb128 0x1
	.byte	0x5a
	.uleb128 0x1
	.4byte	0x263
	.uleb128 0x1
	.byte	0x5b
	.uleb128 0x1
	.4byte	0x26d
	.uleb128 0x1
	.byte	0x5c
	.uleb128 0x1
	.4byte	0x277
	.uleb128 0x1
	.byte	0x61
	.byte	0
	.byte	0
	.uleb128 0x17
	.4byte	.LVL6
	.4byte	0x7a
	.uleb128 0x18
	.uleb128 0x1
	.byte	0x5a
	.uleb128 0x5
	.byte	0x3
	.4byte	.LC0
	.byte	0
	.byte	0
	.uleb128 0xb
	.4byte	.LASF10
	.byte	0x39
	.4byte	0x4e
	.4byte	0x22b
	.uleb128 0x4
	.string	"c"
	.byte	0x39
	.byte	0x1f
	.4byte	0x4e
	.uleb128 0x3
	.string	"ch"
	.byte	0x3b
	.byte	0xa
	.4byte	0x91
	.byte	0
	.uleb128 0xb
	.4byte	.LASF11
	.byte	0x23
	.4byte	0x4e
	.4byte	0x282
	.uleb128 0x4
	.string	"fd"
	.byte	0x23
	.byte	0x21
	.4byte	0x4e
	.uleb128 0x4
	.string	"buf"
	.byte	0x23
	.byte	0x31
	.4byte	0x282
	.uleb128 0x4
	.string	"len"
	.byte	0x23
	.byte	0x3a
	.4byte	0x4e
	.uleb128 0x3
	.string	"a0"
	.byte	0x25
	.byte	0x12
	.4byte	0x4e
	.uleb128 0x3
	.string	"a1"
	.byte	0x26
	.byte	0x1a
	.4byte	0x282
	.uleb128 0x3
	.string	"a2"
	.byte	0x27
	.byte	0x12
	.4byte	0x4e
	.uleb128 0x3
	.string	"a7"
	.byte	0x28
	.byte	0x12
	.4byte	0x4e
	.byte	0
	.uleb128 0x8
	.4byte	0x287
	.uleb128 0x19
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
	.uleb128 0x35
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x7
	.uleb128 0x34
	.byte	0
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x3a
	.uleb128 0x21
	.sleb128 1
	.uleb128 0x3b
	.uleb128 0xb
	.uleb128 0x39
	.uleb128 0x21
	.sleb128 14
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x3f
	.uleb128 0x19
	.uleb128 0x2
	.uleb128 0x18
	.byte	0
	.byte	0
	.uleb128 0x8
	.uleb128 0xf
	.byte	0
	.uleb128 0xb
	.uleb128 0x21
	.sleb128 4
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x9
	.uleb128 0x5
	.byte	0
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x3a
	.uleb128 0x21
	.sleb128 1
	.uleb128 0x3b
	.uleb128 0x21
	.sleb128 7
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
	.uleb128 0xa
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
	.uleb128 0x1
	.byte	0x1
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0xe
	.uleb128 0x21
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x2f
	.uleb128 0xb
	.byte	0
	.byte	0
	.uleb128 0xf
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
	.uleb128 0x3c
	.uleb128 0x19
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x11
	.uleb128 0x5
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x12
	.uleb128 0x26
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x13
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
	.uleb128 0x14
	.uleb128 0x34
	.byte	0
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x3a
	.uleb128 0xb
	.uleb128 0x3b
	.uleb128 0xb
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
	.uleb128 0x15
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
	.uleb128 0x16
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
	.uleb128 0xb
	.uleb128 0x59
	.uleb128 0xb
	.uleb128 0x57
	.uleb128 0xb
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x17
	.uleb128 0x48
	.byte	0x1
	.uleb128 0x7d
	.uleb128 0x1
	.uleb128 0x7f
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x18
	.uleb128 0x49
	.byte	0
	.uleb128 0x2
	.uleb128 0x18
	.uleb128 0x7e
	.uleb128 0x18
	.byte	0
	.byte	0
	.uleb128 0x19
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
	.uleb128 0x7
	.uleb128 0x7
	.uleb128 0x9
	.uleb128 0x9
	.uleb128 0xa
	.uleb128 0xa
	.uleb128 0x39
	.uleb128 0x39
	.uleb128 0x3a
	.uleb128 0x3a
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
	.uleb128 .LVL3-.LVL0
	.uleb128 0x1
	.byte	0x58
	.byte	0x4
	.uleb128 .LVL3-.LVL0
	.uleb128 .LVL4-.LVL0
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
	.uleb128 .LVL4-.LVL0
	.uleb128 .LVL15-.LVL0
	.uleb128 0x1
	.byte	0x58
	.byte	0x4
	.uleb128 .LVL15-.LVL0
	.uleb128 .LVL16-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL16-.LVL0
	.uleb128 .LFE3-.LVL0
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
	.byte	0
.LVUS1:
	.uleb128 0
	.uleb128 0x8
	.uleb128 0x8
	.uleb128 0xa
	.uleb128 0xa
	.uleb128 0x11
	.uleb128 0x11
	.uleb128 0x39
	.uleb128 0x39
	.uleb128 0
.LLST1:
	.byte	0x6
	.4byte	.LVL0
	.byte	0x4
	.uleb128 .LVL0-.LVL0
	.uleb128 .LVL2-.LVL0
	.uleb128 0x1
	.byte	0x5b
	.byte	0x4
	.uleb128 .LVL2-.LVL0
	.uleb128 .LVL4-.LVL0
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
	.byte	0x4
	.uleb128 .LVL4-.LVL0
	.uleb128 .LVL6-1-.LVL0
	.uleb128 0x1
	.byte	0x5b
	.byte	0x4
	.uleb128 .LVL6-1-.LVL0
	.uleb128 .LVL15-.LVL0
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
	.byte	0x4
	.uleb128 .LVL15-.LVL0
	.uleb128 .LFE3-.LVL0
	.uleb128 0x1
	.byte	0x5b
	.byte	0
.LVUS2:
	.uleb128 0xe
	.uleb128 0x38
.LLST2:
	.byte	0x8
	.4byte	.LVL5
	.uleb128 .LVL14-.LVL5
	.uleb128 0x1
	.byte	0x59
	.byte	0
.LVUS4:
	.uleb128 0x12
	.uleb128 0x15
	.uleb128 0x15
	.uleb128 0x1a
	.uleb128 0x1a
	.uleb128 0x24
.LLST4:
	.byte	0x6
	.4byte	.LVL6
	.byte	0x4
	.uleb128 .LVL6-.LVL6
	.uleb128 .LVL7-.LVL6
	.uleb128 0x3
	.byte	0x78
	.sleb128 48
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL7-.LVL6
	.uleb128 .LVL9-.LVL6
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL9-.LVL6
	.uleb128 .LVL11-.LVL6
	.uleb128 0x3
	.byte	0x78
	.sleb128 48
	.byte	0x9f
	.byte	0
.LVUS5:
	.uleb128 0x17
	.uleb128 0x22
.LLST5:
	.byte	0x8
	.4byte	.LVL8
	.uleb128 .LVL11-.LVL8
	.uleb128 0x2
	.byte	0x31
	.byte	0x9f
	.byte	0
.LVUS6:
	.uleb128 0x17
	.uleb128 0x1c
	.uleb128 0x1c
	.uleb128 0x22
.LLST6:
	.byte	0x6
	.4byte	.LVL8
	.byte	0x4
	.uleb128 .LVL8-.LVL8
	.uleb128 .LVL10-.LVL8
	.uleb128 0x3
	.byte	0x91
	.sleb128 -17
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL10-.LVL8
	.uleb128 .LVL11-.LVL8
	.uleb128 0x1
	.byte	0x5b
	.byte	0
.LVUS8:
	.uleb128 0x26
	.uleb128 0x34
.LLST8:
	.byte	0x8
	.4byte	.LVL11
	.uleb128 .LVL13-.LVL11
	.uleb128 0x2
	.byte	0x3a
	.byte	0x9f
	.byte	0
.LVUS9:
	.uleb128 0x2a
	.uleb128 0x32
.LLST9:
	.byte	0x8
	.4byte	.LVL12
	.uleb128 .LVL13-.LVL12
	.uleb128 0x2
	.byte	0x31
	.byte	0x9f
	.byte	0
.LVUS10:
	.uleb128 0x2a
	.uleb128 0x32
.LLST10:
	.byte	0x8
	.4byte	.LVL12
	.uleb128 .LVL13-.LVL12
	.uleb128 0x1
	.byte	0x5b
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
.LLRL3:
	.byte	0x5
	.4byte	.LBB12
	.byte	0x4
	.uleb128 .LBB12-.LBB12
	.uleb128 .LBE12-.LBB12
	.byte	0x4
	.uleb128 .LBB17-.LBB12
	.uleb128 .LBE17-.LBB12
	.byte	0
.LLRL12:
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
	.4byte	.LASF15
	.4byte	.LASF16
	.byte	0x2
	.uleb128 0x1
	.uleb128 0x1f
	.uleb128 0x2
	.uleb128 0xb
	.uleb128 0x3
	.4byte	.LASF0
	.byte	0
	.4byte	.LASF17
	.byte	0x2
	.4byte	.LASF18
	.byte	0x1
.LELTP0:
	.byte	0
	.uleb128 0x5
	.byte	0x2
	.4byte	.LM1
	.byte	0x1e
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM2-.LM1
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM3-.LM2
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x8
	.byte	0x9
	.2byte	.LM4-.LM3
	.byte	0x16
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM5-.LM4
	.byte	0x6
	.byte	0x1b
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM6-.LM5
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM7-.LM6
	.byte	0x18
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM8-.LM7
	.byte	0x16
	.byte	0x5
	.uleb128 0x8
	.byte	0x9
	.2byte	.LM9-.LM8
	.byte	0x20
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM10-.LM9
	.byte	0x1
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM11-.LM10
	.byte	0x1
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM12-.LM11
	.byte	0x6
	.byte	0x11
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM13-.LM12
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1a
	.byte	0x9
	.2byte	.LM14-.LM13
	.byte	0x1
	.byte	0x5
	.uleb128 0x9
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
	.uleb128 0x15
	.byte	0x9
	.2byte	.LM17-.LM16
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM18-.LM17
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM19-.LM18
	.byte	0x4
	.uleb128 0x2
	.byte	0x3e
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM20-.LM19
	.byte	0x19
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM21-.LM20
	.byte	0x4
	.uleb128 0x1
	.byte	0x6
	.byte	0x3
	.sleb128 -41
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM22-.LM21
	.byte	0x4
	.uleb128 0x2
	.byte	0x40
	.byte	0x5
	.uleb128 0xf
	.byte	0x9
	.2byte	.LM23-.LM22
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM24-.LM23
	.byte	0x3
	.sleb128 -25
	.byte	0x1
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM25-.LM24
	.byte	0x19
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM26-.LM25
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM27-.LM26
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM28-.LM27
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1a
	.byte	0x9
	.2byte	.LM29-.LM28
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM30-.LM29
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM31-.LM30
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM32-.LM31
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM33-.LM32
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM34-.LM33
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM35-.LM34
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM36-.LM35
	.byte	0x6
	.byte	0x2a
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM37-.LM36
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM38-.LM37
	.byte	0x4
	.uleb128 0x1
	.byte	0x6
	.byte	0x3
	.sleb128 -42
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM39-.LM38
	.byte	0x4
	.uleb128 0x2
	.byte	0x3d
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM40-.LM39
	.byte	0x19
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM41-.LM40
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0xa
	.byte	0x9
	.2byte	.LM42-.LM41
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM43-.LM42
	.byte	0x3
	.sleb128 -25
	.byte	0x1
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
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM48-.LM47
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM49-.LM48
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM50-.LM49
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM51-.LM50
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM52-.LM51
	.byte	0x6
	.byte	0x2a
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
	.byte	0x6
	.byte	0x3
	.sleb128 -41
	.byte	0x1
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM55-.LM54
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM56-.LM55
	.byte	0x1
	.byte	0x5
	.uleb128 0x1c
	.byte	0x9
	.2byte	.LM57-.LM56
	.byte	0x1
	.byte	0x5
	.uleb128 0x1c
	.byte	0x9
	.2byte	.LM58-.LM57
	.byte	0xd
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM59-.LM58
	.byte	0x22
	.byte	0x5
	.uleb128 0x1
	.byte	0
	.uleb128 0x5
	.byte	0x2
	.4byte	.LFE3
	.byte	0
	.uleb128 0x1
	.byte	0x1
.LELT0:
	.section	.debug_str,"MS",@progbits,1
.LASF10:
	.string	"putchar"
.LASF3:
	.string	"unsigned int"
.LASF7:
	.string	"hartid"
.LASF5:
	.string	"results"
.LASF4:
	.string	"inputs"
.LASF9:
	.string	"expected"
.LASF11:
	.string	"sys_write"
.LASF6:
	.string	"char"
.LASF8:
	.string	"num_cores"
.LASF14:
	.string	"main"
.LASF2:
	.string	"long long unsigned int"
.LASF12:
	.string	"GNU C23 15.2.0 -mabi=ilp32 -mno-small-data-limit=0 -mno-relax -misa-spec=20191213 -march=rv32ima_zmmul_zaamo_zalrsc -g -O1 -ffreestanding -ffunction-sections -fdata-sections"
.LASF13:
	.string	"print_str"
	.section	.debug_line_str,"MS",@progbits,1
.LASF0:
	.string	"programs/scenarios/two_harts/main.c"
.LASF17:
	.string	"main.c"
.LASF1:
	.string	"."
.LASF16:
	.string	"programs/scenarios/two_harts"
.LASF18:
	.string	"rvcoh.h"
.LASF15:
	.string	"programs/runtime"
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC x86_64) 15.2.0"
	.section	.note.GNU-stack,"",@progbits
