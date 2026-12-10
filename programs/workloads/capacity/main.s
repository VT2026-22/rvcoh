	.file	"main.c"
	.option nopic
	.option norelax
	.attribute arch, "rv32i2p1_m2p0_a2p1_zmmul1p0_zaamo1p0_zalrsc1p0"
	.attribute unaligned_access, 0
	.attribute stack_align, 16
	.text
.Ltext0:
	.cfi_sections	.debug_frame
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
	mv	t5,a0
.LM3:
.LM4:
	li	a5,2
	bgt	a1,a5,.L9
.LM5:
	lui	a5,%hi(param_elems)
	lw	a4,%lo(param_elems)(a5)
.LM6:
	li	a5,4096
	addi	a5,a5,-2048
	bgt	a4,a5,.L10
.LM7:
.LVL1:
.LM8:
.LM9:
.LM10:
	lui	a5,%hi(param_elems)
	lw	a0,%lo(param_elems)(a5)
.LVL2:
.LM11:
.LM12:
	lui	a5,%hi(param_passes)
	lw	t6,%lo(param_passes)(a5)
.LVL3:
.LM13:
.LM14:
.LBB2:
.LM15:
.LM16:
	ble	t6,zero,.L3
	slli	t3,t5,14
.LBE2:
.LM17:
	li	t4,8192
	add	t4,t3,t4
	lui	a5,%hi(region)
	addi	a5,a5,%lo(region)
	add	t4,t4,a5
.LM18:
	add	t3,t3,a5
	slli	a6,a0,2
	add	a6,a6,t3
.LBB5:
.LM19:
	li	a7,0
.LBE5:
.LM20:
	li	a2,0
.LBB6:
.LM21:
	slli	t1,t5,2
	lui	a5,%hi(progress)
	addi	a5,a5,%lo(progress)
	add	t1,t1,a5
	j	.L4
.LVL4:
.L5:
.LBB3:
.LM22:
.LM23:
	lw	a4,0(a5)
.LM24:
	lw	a1,0(a3)
.LM25:
	add	a4,a4,a1
.LM26:
	add	a2,a2,a4
.LVL5:
.LM27:
.LM28:
	addi	a5,a5,4
	addi	a3,a3,4
	bne	a5,a6,.L5
.L8:
.LM29:
.LBE3:
.LM30:
.LM31:
	addi	a7,a7,1
.LVL6:
.LM32:
	sw	a7,0(t1)
.LM33:
.LVL7:
.LM34:
	beq	a7,t6,.L6
.LVL8:
.L4:
.LBB4:
.LM35:
	mv	a3,t4
	mv	a5,t3
	bgt	a0,zero,.L5
	j	.L8
.LVL9:
.L6:
.LM36:
.LBE4:
.LBE6:
.LM37:
.LM38:
	li	a0,2
.LVL10:
.LM39:
	bne	a2,zero,.L1
.LVL11:
.L3:
.LM40:
	slli	a5,t5,2
	lui	a4,%hi(progress)
	addi	a4,a4,%lo(progress)
	add	a5,a5,a4
	lw	a0,0(a5)
.LM41:
	sub	a0,a0,t6
	snez	a0,a0
	slli	a0,a0,1
	ret
.LVL12:
.L9:
.LM42:
	li	a0,1
.LVL13:
.LM43:
	ret
.LVL14:
.L10:
.LM44:
	li	a0,1
.LVL15:
.L1:
.LM45:
	ret
	.cfi_endproc
.LFE3:
	.size	main, .-main
	.globl	progress
	.section	.bss.progress,"aw",@nobits
	.align	6
	.type	progress, @object
	.size	progress, 8
progress:
	.zero	8
	.globl	region
	.section	.bss.region,"aw",@nobits
	.align	6
	.type	region, @object
	.size	region, 32768
region:
	.zero	32768
	.globl	param_passes
	.section	.data.param_passes,"aw"
	.align	2
	.type	param_passes, @object
	.size	param_passes, 4
param_passes:
	.word	8
	.globl	param_elems
	.section	.data.param_elems,"aw"
	.align	2
	.type	param_elems, @object
	.size	param_elems, 4
param_elems:
	.word	64
	.text
.Letext0:
	.section	.debug_info,"",@progbits
.Ldebug_info0:
	.4byte	0x1bf
	.2byte	0x5
	.byte	0x1
	.byte	0x4
	.4byte	.Ldebug_abbrev0
	.uleb128 0xb
	.4byte	.LASF15
	.byte	0x1d
	.byte	0x3
	.4byte	0x31647
	.4byte	.LASF0
	.4byte	.LASF1
	.4byte	.LLRL11
	.4byte	0
	.4byte	.Ldebug_line0
	.uleb128 0x5
	.byte	0x8
	.4byte	.LASF2
	.uleb128 0x5
	.byte	0x4
	.4byte	.LASF3
	.uleb128 0xc
	.byte	0x7
	.byte	0x4
	.4byte	0x31
	.byte	0x1
	.byte	0xf
	.byte	0x6
	.4byte	0x53
	.uleb128 0xd
	.4byte	.LASF4
	.byte	0x2
	.uleb128 0xe
	.4byte	.LASF5
	.2byte	0x800
	.byte	0
	.uleb128 0x6
	.4byte	.LASF6
	.byte	0x15
	.4byte	0x6a
	.uleb128 0x5
	.byte	0x3
	.4byte	param_elems
	.uleb128 0xf
	.byte	0x4
	.byte	0x5
	.string	"int"
	.uleb128 0x2
	.4byte	0x63
	.uleb128 0x6
	.4byte	.LASF7
	.byte	0x16
	.4byte	0x6a
	.uleb128 0x5
	.byte	0x3
	.4byte	param_passes
	.uleb128 0x7
	.4byte	0x6a
	.4byte	0x9a
	.uleb128 0x3
	.4byte	0x31
	.uleb128 0x3
	.4byte	0x31
	.uleb128 0x10
	.4byte	0x31
	.2byte	0x7ff
	.byte	0
	.uleb128 0x2
	.4byte	0x7f
	.uleb128 0x8
	.4byte	.LASF8
	.byte	0x19
	.byte	0x22
	.4byte	0x9a
	.byte	0x40
	.uleb128 0x5
	.byte	0x3
	.4byte	region
	.uleb128 0x11
	.4byte	.LASF16
	.byte	0x8
	.byte	0x1
	.byte	0x1b
	.byte	0x8
	.4byte	0xcc
	.uleb128 0x12
	.4byte	.LASF14
	.byte	0x1
	.byte	0x1c
	.byte	0x12
	.4byte	0xdb
	.byte	0
	.byte	0
	.uleb128 0x7
	.4byte	0x6a
	.4byte	0xdb
	.uleb128 0x3
	.4byte	0x31
	.byte	0
	.uleb128 0x2
	.4byte	0xcc
	.uleb128 0x8
	.4byte	.LASF9
	.byte	0x1e
	.byte	0x2a
	.4byte	0xb1
	.byte	0x40
	.uleb128 0x5
	.byte	0x3
	.4byte	progress
	.uleb128 0x13
	.4byte	.LASF17
	.byte	0x1
	.byte	0x20
	.byte	0x5
	.4byte	0x63
	.4byte	.LFB3
	.4byte	.LFE3-.LFB3
	.uleb128 0x1
	.byte	0x9c
	.4byte	0x1bc
	.uleb128 0x9
	.4byte	.LASF10
	.byte	0xe
	.4byte	0x63
	.4byte	.LLST0
	.4byte	.LVUS0
	.uleb128 0x9
	.4byte	.LASF11
	.byte	0x1a
	.4byte	0x63
	.4byte	.LLST1
	.4byte	.LVUS1
	.uleb128 0x1
	.string	"a"
	.byte	0x25
	.byte	0x13
	.4byte	0x1bc
	.4byte	.LLST2
	.4byte	.LVUS2
	.uleb128 0x1
	.string	"b"
	.byte	0x26
	.byte	0x13
	.4byte	0x1bc
	.4byte	.LLST3
	.4byte	.LVUS3
	.uleb128 0x4
	.4byte	.LASF12
	.byte	0x27
	.byte	0x9
	.4byte	0x63
	.4byte	.LLST4
	.4byte	.LVUS4
	.uleb128 0x4
	.4byte	.LASF13
	.byte	0x28
	.byte	0x9
	.4byte	0x63
	.4byte	.LLST5
	.4byte	.LVUS5
	.uleb128 0x1
	.string	"sum"
	.byte	0x29
	.byte	0x9
	.4byte	0x63
	.4byte	.LLST6
	.4byte	.LVUS6
	.uleb128 0xa
	.4byte	.LLRL7
	.uleb128 0x4
	.4byte	.LASF14
	.byte	0x2a
	.byte	0xe
	.4byte	0x63
	.4byte	.LLST8
	.4byte	.LVUS8
	.uleb128 0xa
	.4byte	.LLRL9
	.uleb128 0x1
	.string	"i"
	.byte	0x2b
	.byte	0x12
	.4byte	0x63
	.4byte	.LLST10
	.4byte	.LVUS10
	.byte	0
	.byte	0
	.byte	0
	.uleb128 0x14
	.byte	0x4
	.4byte	0x6a
	.byte	0
	.section	.debug_abbrev,"",@progbits
.Ldebug_abbrev0:
	.uleb128 0x1
	.uleb128 0x34
	.byte	0
	.uleb128 0x3
	.uleb128 0x8
	.uleb128 0x3a
	.uleb128 0x21
	.sleb128 1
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
	.uleb128 0x2
	.uleb128 0x35
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x3
	.uleb128 0x21
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x2f
	.uleb128 0x21
	.sleb128 1
	.byte	0
	.byte	0
	.uleb128 0x4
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
	.uleb128 0xb
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x2
	.uleb128 0x17
	.uleb128 0x2137
	.uleb128 0x17
	.byte	0
	.byte	0
	.uleb128 0x5
	.uleb128 0x24
	.byte	0
	.uleb128 0xb
	.uleb128 0xb
	.uleb128 0x3e
	.uleb128 0x21
	.sleb128 7
	.uleb128 0x3
	.uleb128 0xe
	.byte	0
	.byte	0
	.uleb128 0x6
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
	.uleb128 0x7
	.uleb128 0x1
	.byte	0x1
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x8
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
	.uleb128 0xb
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x3f
	.uleb128 0x19
	.uleb128 0x88
	.uleb128 0xb
	.uleb128 0x2
	.uleb128 0x18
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
	.sleb128 32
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
	.uleb128 0xb
	.byte	0x1
	.uleb128 0x55
	.uleb128 0x17
	.byte	0
	.byte	0
	.uleb128 0xb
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
	.uleb128 0xc
	.uleb128 0x4
	.byte	0x1
	.uleb128 0x3e
	.uleb128 0xb
	.uleb128 0xb
	.uleb128 0xb
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x3a
	.uleb128 0xb
	.uleb128 0x3b
	.uleb128 0xb
	.uleb128 0x39
	.uleb128 0xb
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0xd
	.uleb128 0x28
	.byte	0
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x1c
	.uleb128 0xb
	.byte	0
	.byte	0
	.uleb128 0xe
	.uleb128 0x28
	.byte	0
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x1c
	.uleb128 0x5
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
	.uleb128 0x21
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x2f
	.uleb128 0x5
	.byte	0
	.byte	0
	.uleb128 0x11
	.uleb128 0x13
	.byte	0x1
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0xb
	.uleb128 0xb
	.uleb128 0x3a
	.uleb128 0xb
	.uleb128 0x3b
	.uleb128 0xb
	.uleb128 0x39
	.uleb128 0xb
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x12
	.uleb128 0xd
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
	.uleb128 0x38
	.uleb128 0xb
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
	.uleb128 0xf
	.byte	0
	.uleb128 0xb
	.uleb128 0xb
	.uleb128 0x49
	.uleb128 0x13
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
	.uleb128 0xa
	.uleb128 0xa
	.uleb128 0x29
	.uleb128 0x29
	.uleb128 0x2a
	.uleb128 0x2a
	.uleb128 0x2b
	.uleb128 0x2b
	.uleb128 0x2c
	.uleb128 0x2c
	.uleb128 0
.LLST0:
	.byte	0x6
	.4byte	.LVL0
	.byte	0x4
	.uleb128 .LVL0-.LVL0
	.uleb128 .LVL2-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL2-.LVL0
	.uleb128 .LVL12-.LVL0
	.uleb128 0x1
	.byte	0x6e
	.byte	0x4
	.uleb128 .LVL12-.LVL0
	.uleb128 .LVL13-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL13-.LVL0
	.uleb128 .LVL14-.LVL0
	.uleb128 0x1
	.byte	0x6e
	.byte	0x4
	.uleb128 .LVL14-.LVL0
	.uleb128 .LVL15-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL15-.LVL0
	.uleb128 .LFE3-.LVL0
	.uleb128 0x1
	.byte	0x6e
	.byte	0
.LVUS1:
	.uleb128 0
	.uleb128 0x15
	.uleb128 0x15
	.uleb128 0x29
	.uleb128 0x29
	.uleb128 0x2c
	.uleb128 0x2c
	.uleb128 0
.LLST1:
	.byte	0x6
	.4byte	.LVL0
	.byte	0x4
	.uleb128 .LVL0-.LVL0
	.uleb128 .LVL4-.LVL0
	.uleb128 0x1
	.byte	0x5b
	.byte	0x4
	.uleb128 .LVL4-.LVL0
	.uleb128 .LVL12-.LVL0
	.uleb128 0xa
	.byte	0xa3
	.uleb128 0x3
	.byte	0xa5
	.uleb128 0xb
	.uleb128 0x2b
	.byte	0xa8
	.uleb128 0x31
	.byte	0xa8
	.uleb128 0
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL12-.LVL0
	.uleb128 .LVL15-.LVL0
	.uleb128 0x1
	.byte	0x5b
	.byte	0x4
	.uleb128 .LVL15-.LVL0
	.uleb128 .LFE3-.LVL0
	.uleb128 0xa
	.byte	0xa3
	.uleb128 0x3
	.byte	0xa5
	.uleb128 0xb
	.uleb128 0x2b
	.byte	0xa8
	.uleb128 0x31
	.byte	0xa8
	.uleb128 0
	.byte	0x9f
	.byte	0
.LVUS2:
	.uleb128 0x7
	.uleb128 0xa
	.uleb128 0xa
	.uleb128 0x29
.LLST2:
	.byte	0x6
	.4byte	.LVL1
	.byte	0x4
	.uleb128 .LVL1-.LVL1
	.uleb128 .LVL2-.LVL1
	.uleb128 0xb
	.byte	0x7a
	.sleb128 0
	.byte	0x3e
	.byte	0x24
	.byte	0x3
	.4byte	region
	.byte	0x22
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL2-.LVL1
	.uleb128 .LVL12-.LVL1
	.uleb128 0xb
	.byte	0x8e
	.sleb128 0
	.byte	0x3e
	.byte	0x24
	.byte	0x3
	.4byte	region
	.byte	0x22
	.byte	0x9f
	.byte	0
.LVUS3:
	.uleb128 0x8
	.uleb128 0xa
	.uleb128 0xa
	.uleb128 0x29
.LLST3:
	.byte	0x6
	.4byte	.LVL1
	.byte	0x4
	.uleb128 .LVL1-.LVL1
	.uleb128 .LVL2-.LVL1
	.uleb128 0xb
	.byte	0x7a
	.sleb128 0
	.byte	0x3e
	.byte	0x24
	.byte	0x3
	.4byte	region+8192
	.byte	0x22
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL2-.LVL1
	.uleb128 .LVL12-.LVL1
	.uleb128 0xb
	.byte	0x8e
	.sleb128 0
	.byte	0x3e
	.byte	0x24
	.byte	0x3
	.4byte	region+8192
	.byte	0x22
	.byte	0x9f
	.byte	0
.LVUS4:
	.uleb128 0xa
	.uleb128 0x26
.LLST4:
	.byte	0x8
	.4byte	.LVL2
	.uleb128 .LVL10-.LVL2
	.uleb128 0x1
	.byte	0x5a
	.byte	0
.LVUS5:
	.uleb128 0xc
	.uleb128 0x29
.LLST5:
	.byte	0x8
	.4byte	.LVL3
	.uleb128 .LVL12-.LVL3
	.uleb128 0x1
	.byte	0x6f
	.byte	0
.LVUS6:
	.uleb128 0xf
	.uleb128 0x15
	.uleb128 0x15
	.uleb128 0x1a
	.uleb128 0x1b
	.uleb128 0x27
.LLST6:
	.byte	0x6
	.4byte	.LVL3
	.byte	0x4
	.uleb128 .LVL3-.LVL3
	.uleb128 .LVL4-.LVL3
	.uleb128 0x2
	.byte	0x30
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL4-.LVL3
	.uleb128 .LVL5-.LVL3
	.uleb128 0x1
	.byte	0x5c
	.byte	0x4
	.uleb128 .LVL5-.LVL3
	.uleb128 .LVL11-.LVL3
	.uleb128 0x1
	.byte	0x5c
	.byte	0
.LVUS8:
	.uleb128 0xf
	.uleb128 0x15
	.uleb128 0x15
	.uleb128 0x1f
	.uleb128 0x1f
	.uleb128 0x21
	.uleb128 0x21
	.uleb128 0x27
.LLST8:
	.byte	0x6
	.4byte	.LVL3
	.byte	0x4
	.uleb128 .LVL3-.LVL3
	.uleb128 .LVL4-.LVL3
	.uleb128 0x2
	.byte	0x30
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL4-.LVL3
	.uleb128 .LVL6-.LVL3
	.uleb128 0x1
	.byte	0x61
	.byte	0x4
	.uleb128 .LVL6-.LVL3
	.uleb128 .LVL7-.LVL3
	.uleb128 0x3
	.byte	0x81
	.sleb128 -1
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL7-.LVL3
	.uleb128 .LVL11-.LVL3
	.uleb128 0x1
	.byte	0x61
	.byte	0
.LVUS10:
	.uleb128 0x22
	.uleb128 0x23
.LLST10:
	.byte	0x8
	.4byte	.LVL8
	.uleb128 .LVL9-.LVL8
	.uleb128 0x2
	.byte	0x30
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
.LLRL7:
	.byte	0x5
	.4byte	.LBB2
	.byte	0x4
	.uleb128 .LBB2-.LBB2
	.uleb128 .LBE2-.LBB2
	.byte	0x4
	.uleb128 .LBB5-.LBB2
	.uleb128 .LBE5-.LBB2
	.byte	0x4
	.uleb128 .LBB6-.LBB2
	.uleb128 .LBE6-.LBB2
	.byte	0
.LLRL9:
	.byte	0x5
	.4byte	.LBB3
	.byte	0x4
	.uleb128 .LBB3-.LBB3
	.uleb128 .LBE3-.LBB3
	.byte	0x4
	.uleb128 .LBB4-.LBB3
	.uleb128 .LBE4-.LBB3
	.byte	0
.LLRL11:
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
	.uleb128 0x2
	.4byte	.LASF1
	.4byte	.LASF18
	.byte	0x2
	.uleb128 0x1
	.uleb128 0x1f
	.uleb128 0x2
	.uleb128 0xb
	.uleb128 0x2
	.4byte	.LASF0
	.byte	0
	.4byte	.LASF19
	.byte	0x1
.LELTP0:
	.byte	0
	.uleb128 0x5
	.byte	0x2
	.4byte	.LM1
	.byte	0x37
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
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x8
	.byte	0x9
	.2byte	.LM5-.LM4
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x2e
	.byte	0x9
	.2byte	.LM6-.LM5
	.byte	0x1
	.byte	0x5
	.uleb128 0x1f
	.byte	0x9
	.2byte	.LM7-.LM6
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x1a
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM8-.LM7
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM9-.LM8
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM10-.LM9
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM11-.LM10
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM12-.LM11
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM13-.LM12
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM14-.LM13
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM15-.LM14
	.byte	0x1
	.byte	0x5
	.uleb128 0xa
	.byte	0x9
	.2byte	.LM16-.LM15
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x1d
	.byte	0x9
	.2byte	.LM17-.LM16
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x13
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM18-.LM17
	.byte	0x16
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM19-.LM18
	.byte	0x1c
	.byte	0x5
	.uleb128 0xe
	.byte	0x9
	.2byte	.LM20-.LM19
	.byte	0x16
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM21-.LM20
	.byte	0x1c
	.byte	0x5
	.uleb128 0x1f
	.byte	0x9
	.2byte	.LM22-.LM21
	.byte	0x6
	.byte	0x15
	.byte	0x5
	.uleb128 0xd
	.byte	0x9
	.2byte	.LM23-.LM22
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x15
	.byte	0x9
	.2byte	.LM24-.LM23
	.byte	0x1
	.byte	0x5
	.uleb128 0x1c
	.byte	0x9
	.2byte	.LM25-.LM24
	.byte	0x1
	.byte	0x5
	.uleb128 0x19
	.byte	0x9
	.2byte	.LM26-.LM25
	.byte	0x1
	.byte	0x5
	.uleb128 0x11
	.byte	0x9
	.2byte	.LM27-.LM26
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x3
	.byte	0x6
	.byte	0x16
	.byte	0x5
	.uleb128 0x24
	.byte	0x9
	.2byte	.LM28-.LM27
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM29-.LM28
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM30-.LM29
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x1a
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM31-.LM30
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x26
	.byte	0x9
	.2byte	.LM32-.LM31
	.byte	0x1
	.byte	0x5
	.uleb128 0x1f
	.byte	0x9
	.2byte	.LM33-.LM32
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x2
	.byte	0x6
	.byte	0x13
	.byte	0x5
	.uleb128 0x27
	.byte	0x9
	.2byte	.LM34-.LM33
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x1d
	.byte	0x9
	.2byte	.LM35-.LM34
	.byte	0x18
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM36-.LM35
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM37-.LM36
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x1c
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM38-.LM37
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x4
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x3e
	.byte	0x9
	.2byte	.LM39-.LM38
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x1
	.byte	0x5
	.uleb128 0x3e
	.byte	0x9
	.2byte	.LM40-.LM39
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x26
	.byte	0x9
	.2byte	.LM41-.LM40
	.byte	0x1
	.byte	0x5
	.uleb128 0x16
	.byte	0x9
	.2byte	.LM42-.LM41
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x3
	.sleb128 -13
	.byte	0x1
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM43-.LM42
	.byte	0x1
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM44-.LM43
	.byte	0x1
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM45-.LM44
	.byte	0x25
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
.LASF3:
	.string	"unsigned int"
.LASF12:
	.string	"elems"
.LASF10:
	.string	"hartid"
.LASF7:
	.string	"param_passes"
.LASF13:
	.string	"passes"
.LASF6:
	.string	"param_elems"
.LASF2:
	.string	"long long unsigned int"
.LASF5:
	.string	"SLOT_INTS"
.LASF11:
	.string	"num_cores"
.LASF14:
	.string	"pass"
.LASF9:
	.string	"progress"
.LASF8:
	.string	"region"
.LASF17:
	.string	"main"
.LASF4:
	.string	"MAX_CORES"
.LASF16:
	.string	"progress_line"
.LASF15:
	.string	"GNU C23 15.2.0 -mabi=ilp32 -mno-small-data-limit=0 -mno-relax -misa-spec=20191213 -march=rv32ima_zmmul_zaamo_zalrsc -g -O1 -ffreestanding -ffunction-sections -fdata-sections"
	.section	.debug_line_str,"MS",@progbits,1
.LASF19:
	.string	"main.c"
.LASF0:
	.string	"programs/workloads/capacity/main.c"
.LASF1:
	.string	"."
.LASF18:
	.string	"programs/workloads/capacity"
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC x86_64) 15.2.0"
	.section	.note.GNU-stack,"",@progbits
