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
.LFB5:
.LM1:
	.cfi_startproc
.LM2:
.LM3:
	lui	a5,%hi(param_rounds)
	lw	t1,%lo(param_rounds)(a5)
.LVL1:
.LM4:
.LM5:
	lui	a5,%hi(param_words)
	lw	a3,%lo(param_words)(a5)
.LVL2:
.LM6:
.LM7:
	addi	a1,a1,-2
.LVL3:
.LM8:
	bne	a1,zero,.L13
.LM9:
	slti	a5,a3,257
.LM10:
	beq	a5,zero,.L13
.LM11:
.LM12:
	beq	a0,zero,.L3
.LVL4:
.LBB11:
.LBB12:
.LBB13:
.LM13:
	ble	t1,zero,.L25
	li	t3,1000
	mul	t3,a3,t3
.LBB14:
.LM14:
	addi	a7,a3,-1
.LM15:
	mul	a7,a7,a3
.LM16:
	li	a5,2
	div	a7,a7,a5
	add	a7,a7,t3
.LBE14:
.LM17:
	li	a1,1
.LVL5:
.LBB18:
.LM18:
	lui	a0,%hi(flag)
.LVL6:
.LBB15:
.LM19:
	lui	a6,%hi(buffer)
	addi	a6,a6,%lo(buffer)
.LBE15:
.LM20:
	lui	t4,%hi(ack)
	j	.L9
.LVL7:
.L25:
.LM21:
.LBE18:
.LBE13:
.LM22:
	li	a0,0
.LVL8:
.LM23:
	ret
.LVL9:
.L3:
.LM24:
.LBE12:
.LBE11:
.LBB27:
.LBB28:
.LM25:
	ble	t1,zero,.L1
	addi	t3,t1,1
	li	a6,1000
.LM26:
	li	a1,1
.LBB29:
.LM27:
	lui	t1,%hi(buffer)
.LVL10:
.LM28:
	addi	t1,t1,%lo(buffer)
.LBE29:
.LM29:
	lui	t4,%hi(flag)
.LM30:
	lui	a7,%hi(ack)
.LVL11:
.L5:
.LBB30:
.LM31:
.LM32:
	mv	a5,a0
.LM33:
	ble	a3,zero,.L8
.LVL12:
.L6:
.LM34:
.LM35:
	add	a2,a5,a6
.LM36:
	slli	a4,a5,2
	add	a4,t1,a4
	sw	a2,0(a4)
.LM37:
	addi	a5,a5,1
.LVL13:
.LM38:
	bne	a3,a5,.L6
.LVL14:
.L8:
.LM39:
.LBE30:
.LM40:
.LM41:
	sw	a1,%lo(flag)(t4)
.LM42:
.L7:
.LM43:
.LM44:
.LM45:
	lw	a5,%lo(ack)(a7)
.LM46:
	bne	a5,a1,.L7
.LM47:
	addi	a1,a1,1
.LVL15:
.LM48:
	addi	a6,a6,1000
	bne	a1,t3,.L5
.LVL16:
.L1:
.LM49:
.LBE28:
.LBE27:
.LM50:
	ret
.LVL17:
.L17:
.LBB31:
.LBB25:
.LBB22:
.LBB19:
.LM51:
	li	a2,0
.LVL18:
.L10:
.LM52:
.LM53:
	bne	a2,a7,.L18
.LM54:
.LM55:
	sw	a1,%lo(ack)(t4)
.LBE19:
.LM56:
	addi	a1,a1,1
.LVL19:
.LM57:
	add	a7,a7,t3
	blt	t1,a1,.L26
.LVL20:
.L9:
.LBB20:
.LM58:
.LM59:
.LM60:
	lw	a5,%lo(flag)(a0)
.LM61:
	bne	a5,a1,.L9
.LVL21:
.LBB16:
.LM62:
	ble	a3,zero,.L17
.LBE16:
.LM63:
	li	a2,0
.LBB17:
.LM64:
	li	a5,0
.LVL22:
.L11:
.LM65:
.LM66:
	slli	a4,a5,2
	add	a4,a6,a4
	lw	a4,0(a4)
.LM67:
	add	a2,a2,a4
.LVL23:
.LM68:
	addi	a5,a5,1
.LVL24:
.LM69:
	bne	a3,a5,.L11
	j	.L10
.LVL25:
.L26:
.LM70:
.LBE17:
.LBE20:
.LBE22:
.LM71:
	li	a0,0
.LBB23:
	ret
.LVL26:
.L13:
.LM72:
.LBE23:
.LBE25:
.LBE31:
.LM73:
	li	a0,1
.LVL27:
.LM74:
	ret
.L18:
.LBB32:
.LBB26:
.LBB24:
.LBB21:
.LM75:
	li	a0,2
	ret
.LBE21:
.LBE24:
.LBE26:
.LBE32:
	.cfi_endproc
.LFE5:
	.size	main, .-main
	.globl	ack
	.section	.bss.ack,"aw",@nobits
	.align	6
	.type	ack, @object
	.size	ack, 64
ack:
	.zero	64
	.globl	flag
	.section	.bss.flag,"aw",@nobits
	.align	6
	.type	flag, @object
	.size	flag, 64
flag:
	.zero	64
	.globl	buffer
	.section	.bss.buffer,"aw",@nobits
	.align	6
	.type	buffer, @object
	.size	buffer, 1024
buffer:
	.zero	1024
	.globl	param_words
	.section	.data.param_words,"aw"
	.align	2
	.type	param_words, @object
	.size	param_words, 4
param_words:
	.word	32
	.globl	param_rounds
	.section	.data.param_rounds,"aw"
	.align	2
	.type	param_rounds, @object
	.size	param_rounds, 4
param_rounds:
	.word	8
	.text
.Letext0:
	.section	.debug_info,"",@progbits
.Ldebug_info0:
	.4byte	0x29a
	.2byte	0x5
	.byte	0x1
	.byte	0x4
	.4byte	.Ldebug_abbrev0
	.uleb128 0x10
	.4byte	.LASF15
	.byte	0x1d
	.byte	0x3
	.4byte	0x31647
	.4byte	.LASF0
	.4byte	.LASF1
	.4byte	.LLRL14
	.4byte	0
	.4byte	.Ldebug_line0
	.uleb128 0x6
	.byte	0x8
	.byte	0x7
	.4byte	.LASF2
	.uleb128 0x6
	.byte	0x4
	.byte	0x7
	.4byte	.LASF3
	.uleb128 0x11
	.byte	0x7
	.byte	0x4
	.4byte	0x32
	.byte	0x1
	.byte	0x10
	.byte	0x6
	.4byte	0x4f
	.uleb128 0x12
	.4byte	.LASF16
	.2byte	0x100
	.byte	0
	.uleb128 0x8
	.4byte	.LASF4
	.byte	0x13
	.4byte	0x66
	.uleb128 0x5
	.byte	0x3
	.4byte	param_rounds
	.uleb128 0x13
	.byte	0x4
	.byte	0x5
	.string	"int"
	.uleb128 0x9
	.4byte	0x5f
	.uleb128 0x8
	.4byte	.LASF5
	.byte	0x14
	.4byte	0x66
	.uleb128 0x5
	.byte	0x3
	.4byte	param_words
	.uleb128 0xa
	.4byte	0x66
	.4byte	0x8b
	.uleb128 0xb
	.4byte	0x32
	.byte	0xff
	.byte	0
	.uleb128 0x9
	.4byte	0x7b
	.uleb128 0xc
	.4byte	.LASF8
	.byte	0x16
	.byte	0x22
	.4byte	0x8b
	.byte	0x40
	.uleb128 0x5
	.byte	0x3
	.4byte	buffer
	.uleb128 0x14
	.4byte	.LASF17
	.byte	0x40
	.byte	0x1
	.byte	0x18
	.byte	0x8
	.4byte	0xca
	.uleb128 0x15
	.4byte	.LASF6
	.byte	0x1
	.byte	0x19
	.byte	0x12
	.4byte	0x66
	.byte	0
	.uleb128 0x16
	.string	"pad"
	.byte	0x1
	.byte	0x1a
	.byte	0xa
	.4byte	0xca
	.byte	0x4
	.byte	0
	.uleb128 0xa
	.4byte	0xda
	.4byte	0xda
	.uleb128 0xb
	.4byte	0x32
	.byte	0x3b
	.byte	0
	.uleb128 0x6
	.byte	0x1
	.byte	0x8
	.4byte	.LASF7
	.uleb128 0xc
	.4byte	.LASF9
	.byte	0x1c
	.byte	0x27
	.4byte	0xa2
	.byte	0x40
	.uleb128 0x5
	.byte	0x3
	.4byte	flag
	.uleb128 0x17
	.string	"ack"
	.byte	0x1
	.byte	0x1d
	.byte	0x27
	.4byte	0xa2
	.byte	0x40
	.uleb128 0x5
	.byte	0x3
	.4byte	ack
	.uleb128 0x18
	.4byte	.LASF18
	.byte	0x1
	.byte	0x3f
	.byte	0x5
	.4byte	0x5f
	.4byte	.LFB5
	.4byte	.LFE5-.LFB5
	.uleb128 0x1
	.byte	0x9c
	.4byte	0x216
	.uleb128 0xd
	.4byte	.LASF10
	.byte	0xe
	.4byte	0x5f
	.4byte	.LLST0
	.4byte	.LVUS0
	.uleb128 0xd
	.4byte	.LASF11
	.byte	0x1a
	.4byte	0x5f
	.4byte	.LLST1
	.4byte	.LVUS1
	.uleb128 0xe
	.4byte	.LASF12
	.byte	0x41
	.4byte	0x5f
	.4byte	.LLST2
	.4byte	.LVUS2
	.uleb128 0xe
	.4byte	.LASF13
	.byte	0x42
	.4byte	0x5f
	.4byte	.LLST3
	.4byte	.LVUS3
	.uleb128 0x19
	.4byte	0x216
	.4byte	.LLRL4
	.byte	0x1
	.byte	0x46
	.byte	0x33
	.4byte	0x1c8
	.uleb128 0x3
	.4byte	0x227
	.uleb128 0x3
	.4byte	0x232
	.uleb128 0x4
	.4byte	0x23d
	.4byte	.LLRL5
	.uleb128 0x1
	.4byte	0x23e
	.4byte	.LLST6
	.4byte	.LVUS6
	.uleb128 0x4
	.4byte	0x248
	.4byte	.LLRL7
	.uleb128 0x1
	.4byte	0x249
	.4byte	.LLST8
	.4byte	.LVUS8
	.uleb128 0x4
	.4byte	0x254
	.4byte	.LLRL9
	.uleb128 0x1
	.4byte	0x255
	.4byte	.LLST10
	.4byte	.LVUS10
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.uleb128 0x1a
	.4byte	0x262
	.4byte	.LBB27
	.4byte	.LBE27-.LBB27
	.byte	0x1
	.byte	0x46
	.byte	0x1a
	.uleb128 0x3
	.4byte	0x26f
	.uleb128 0x3
	.4byte	0x27a
	.uleb128 0x1b
	.4byte	0x285
	.4byte	.LBB28
	.4byte	.LBE28-.LBB28
	.uleb128 0x1
	.4byte	0x286
	.4byte	.LLST11
	.4byte	.LVUS11
	.uleb128 0x4
	.4byte	0x290
	.4byte	.LLRL12
	.uleb128 0x1
	.4byte	0x291
	.4byte	.LLST13
	.4byte	.LVUS13
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.uleb128 0x1c
	.4byte	.LASF19
	.byte	0x1
	.byte	0x2d
	.byte	0xc
	.4byte	0x5f
	.byte	0x1
	.4byte	0x262
	.uleb128 0x5
	.4byte	.LASF12
	.byte	0x2d
	.byte	0x18
	.4byte	0x5f
	.uleb128 0x5
	.4byte	.LASF13
	.byte	0x2d
	.byte	0x24
	.4byte	0x5f
	.uleb128 0x2
	.uleb128 0xf
	.4byte	.LASF14
	.byte	0x2f
	.4byte	0x5f
	.uleb128 0x2
	.uleb128 0x7
	.string	"sum"
	.byte	0x33
	.byte	0xd
	.4byte	0x5f
	.uleb128 0x2
	.uleb128 0x7
	.string	"i"
	.byte	0x34
	.byte	0x12
	.4byte	0x5f
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.uleb128 0x1d
	.4byte	.LASF20
	.byte	0x1
	.byte	0x1f
	.byte	0xc
	.4byte	0x5f
	.byte	0x1
	.uleb128 0x5
	.4byte	.LASF12
	.byte	0x1f
	.byte	0x18
	.4byte	0x5f
	.uleb128 0x5
	.4byte	.LASF13
	.byte	0x1f
	.byte	0x24
	.4byte	0x5f
	.uleb128 0x2
	.uleb128 0xf
	.4byte	.LASF14
	.byte	0x21
	.4byte	0x5f
	.uleb128 0x2
	.uleb128 0x7
	.string	"i"
	.byte	0x22
	.byte	0x12
	.4byte	0x5f
	.byte	0
	.byte	0
	.byte	0
	.byte	0
	.section	.debug_abbrev,"",@progbits
.Ldebug_abbrev0:
	.uleb128 0x1
	.uleb128 0x34
	.byte	0
	.uleb128 0x31
	.uleb128 0x13
	.uleb128 0x2
	.uleb128 0x17
	.uleb128 0x2137
	.uleb128 0x17
	.byte	0
	.byte	0
	.uleb128 0x2
	.uleb128 0xb
	.byte	0x1
	.byte	0
	.byte	0
	.uleb128 0x3
	.uleb128 0x5
	.byte	0
	.uleb128 0x31
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x4
	.uleb128 0xb
	.byte	0x1
	.uleb128 0x31
	.uleb128 0x13
	.uleb128 0x55
	.uleb128 0x17
	.byte	0
	.byte	0
	.uleb128 0x5
	.uleb128 0x5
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
	.byte	0
	.byte	0
	.uleb128 0x6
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
	.uleb128 0x7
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
	.uleb128 0x9
	.uleb128 0x35
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0xa
	.uleb128 0x1
	.byte	0x1
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0xb
	.uleb128 0x21
	.byte	0
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x2f
	.uleb128 0xb
	.byte	0
	.byte	0
	.uleb128 0xc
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
	.uleb128 0xd
	.uleb128 0x5
	.byte	0
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x3a
	.uleb128 0x21
	.sleb128 1
	.uleb128 0x3b
	.uleb128 0x21
	.sleb128 63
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
	.uleb128 0xe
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
	.sleb128 9
	.uleb128 0x49
	.uleb128 0x13
	.uleb128 0x2
	.uleb128 0x17
	.uleb128 0x2137
	.uleb128 0x17
	.byte	0
	.byte	0
	.uleb128 0xf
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
	.byte	0
	.byte	0
	.uleb128 0x10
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
	.uleb128 0x11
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
	.uleb128 0x12
	.uleb128 0x28
	.byte	0
	.uleb128 0x3
	.uleb128 0xe
	.uleb128 0x1c
	.uleb128 0x5
	.byte	0
	.byte	0
	.uleb128 0x13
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
	.uleb128 0x14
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
	.uleb128 0x15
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
	.uleb128 0x16
	.uleb128 0xd
	.byte	0
	.uleb128 0x3
	.uleb128 0x8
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
	.uleb128 0x17
	.uleb128 0x34
	.byte	0
	.uleb128 0x3
	.uleb128 0x8
	.uleb128 0x3a
	.uleb128 0xb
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
	.uleb128 0x18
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
	.uleb128 0x19
	.uleb128 0x1d
	.byte	0x1
	.uleb128 0x31
	.uleb128 0x13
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
	.uleb128 0x1a
	.uleb128 0x1d
	.byte	0x1
	.uleb128 0x31
	.uleb128 0x13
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
	.byte	0
	.byte	0
	.uleb128 0x1b
	.uleb128 0xb
	.byte	0x1
	.uleb128 0x31
	.uleb128 0x13
	.uleb128 0x11
	.uleb128 0x1
	.uleb128 0x12
	.uleb128 0x6
	.byte	0
	.byte	0
	.uleb128 0x1c
	.uleb128 0x2e
	.byte	0x1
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
	.uleb128 0x20
	.uleb128 0xb
	.uleb128 0x1
	.uleb128 0x13
	.byte	0
	.byte	0
	.uleb128 0x1d
	.uleb128 0x2e
	.byte	0x1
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
	.uleb128 0x20
	.uleb128 0xb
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
	.uleb128 0x12
	.uleb128 0x12
	.uleb128 0x14
	.uleb128 0x14
	.uleb128 0x16
	.uleb128 0x16
	.uleb128 0x17
	.uleb128 0x17
	.uleb128 0x32
	.uleb128 0x32
	.uleb128 0x47
	.uleb128 0x47
	.uleb128 0x49
	.uleb128 0x49
	.uleb128 0
.LLST0:
	.byte	0x6
	.4byte	.LVL0
	.byte	0x4
	.uleb128 .LVL0-.LVL0
	.uleb128 .LVL6-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL6-.LVL0
	.uleb128 .LVL7-.LVL0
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
	.uleb128 .LVL7-.LVL0
	.uleb128 .LVL8-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL8-.LVL0
	.uleb128 .LVL9-.LVL0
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
	.uleb128 .LVL9-.LVL0
	.uleb128 .LVL17-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL17-.LVL0
	.uleb128 .LVL26-.LVL0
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
	.uleb128 .LVL26-.LVL0
	.uleb128 .LVL27-.LVL0
	.uleb128 0x1
	.byte	0x5a
	.byte	0x4
	.uleb128 .LVL27-.LVL0
	.uleb128 .LFE5-.LVL0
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
	.uleb128 0x7
	.uleb128 0x7
	.uleb128 0x11
	.uleb128 0x11
	.uleb128 0
.LLST1:
	.byte	0x6
	.4byte	.LVL0
	.byte	0x4
	.uleb128 .LVL0-.LVL0
	.uleb128 .LVL3-.LVL0
	.uleb128 0x1
	.byte	0x5b
	.byte	0x4
	.uleb128 .LVL3-.LVL0
	.uleb128 .LVL5-.LVL0
	.uleb128 0x3
	.byte	0x7b
	.sleb128 2
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL5-.LVL0
	.uleb128 .LFE5-.LVL0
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
.LVUS2:
	.uleb128 0x3
	.uleb128 0x1b
	.uleb128 0x1b
	.uleb128 0x30
	.uleb128 0x32
	.uleb128 0
.LLST2:
	.byte	0x6
	.4byte	.LVL1
	.byte	0x4
	.uleb128 .LVL1-.LVL1
	.uleb128 .LVL10-.LVL1
	.uleb128 0x1
	.byte	0x56
	.byte	0x4
	.uleb128 .LVL10-.LVL1
	.uleb128 .LVL16-.LVL1
	.uleb128 0x3
	.byte	0x8c
	.sleb128 -1
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL17-.LVL1
	.uleb128 .LFE5-.LVL1
	.uleb128 0x1
	.byte	0x56
	.byte	0
.LVUS3:
	.uleb128 0x5
	.uleb128 0
.LLST3:
	.byte	0x8
	.4byte	.LVL2
	.uleb128 .LFE5-.LVL2
	.uleb128 0x1
	.byte	0x5d
	.byte	0
.LVUS6:
	.uleb128 0xc
	.uleb128 0x17
	.uleb128 0x38
	.uleb128 0x39
	.uleb128 0x45
	.uleb128 0x47
.LLST6:
	.byte	0x6
	.4byte	.LVL4
	.byte	0x4
	.uleb128 .LVL4-.LVL4
	.uleb128 .LVL9-.LVL4
	.uleb128 0x2
	.byte	0x31
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL19-.LVL4
	.uleb128 .LVL20-.LVL4
	.uleb128 0x1
	.byte	0x5b
	.byte	0x4
	.uleb128 .LVL25-.LVL4
	.uleb128 .LVL26-.LVL4
	.uleb128 0x1
	.byte	0x5b
	.byte	0
.LVUS8:
	.uleb128 0x32
	.uleb128 0x33
	.uleb128 0x3d
	.uleb128 0x40
	.uleb128 0x40
	.uleb128 0x45
.LLST8:
	.byte	0x6
	.4byte	.LVL17
	.byte	0x4
	.uleb128 .LVL17-.LVL17
	.uleb128 .LVL18-.LVL17
	.uleb128 0x2
	.byte	0x30
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL21-.LVL17
	.uleb128 .LVL22-.LVL17
	.uleb128 0x2
	.byte	0x30
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL22-.LVL17
	.uleb128 .LVL25-.LVL17
	.uleb128 0x1
	.byte	0x5c
	.byte	0
.LVUS10:
	.uleb128 0x32
	.uleb128 0x33
	.uleb128 0x3d
	.uleb128 0x40
	.uleb128 0x40
	.uleb128 0x45
.LLST10:
	.byte	0x6
	.4byte	.LVL17
	.byte	0x4
	.uleb128 .LVL17-.LVL17
	.uleb128 .LVL18-.LVL17
	.uleb128 0x2
	.byte	0x30
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL21-.LVL17
	.uleb128 .LVL22-.LVL17
	.uleb128 0x2
	.byte	0x30
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL22-.LVL17
	.uleb128 .LVL25-.LVL17
	.uleb128 0x1
	.byte	0x5f
	.byte	0
.LVUS11:
	.uleb128 0x17
	.uleb128 0x1e
	.uleb128 0x1e
	.uleb128 0x30
.LLST11:
	.byte	0x6
	.4byte	.LVL9
	.byte	0x4
	.uleb128 .LVL9-.LVL9
	.uleb128 .LVL11-.LVL9
	.uleb128 0x2
	.byte	0x31
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL11-.LVL9
	.uleb128 .LVL16-.LVL9
	.uleb128 0x1
	.byte	0x5b
	.byte	0
.LVUS13:
	.uleb128 0x1e
	.uleb128 0x21
	.uleb128 0x21
	.uleb128 0x26
.LLST13:
	.byte	0x6
	.4byte	.LVL11
	.byte	0x4
	.uleb128 .LVL11-.LVL11
	.uleb128 .LVL12-.LVL11
	.uleb128 0x2
	.byte	0x30
	.byte	0x9f
	.byte	0x4
	.uleb128 .LVL12-.LVL11
	.uleb128 .LVL14-.LVL11
	.uleb128 0x1
	.byte	0x5f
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
	.4byte	.LFB5
	.4byte	.LFE5-.LFB5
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
.LLRL4:
	.byte	0x5
	.4byte	.LBB11
	.byte	0x4
	.uleb128 .LBB11-.LBB11
	.uleb128 .LBE11-.LBB11
	.byte	0x4
	.uleb128 .LBB31-.LBB11
	.uleb128 .LBE31-.LBB11
	.byte	0x4
	.uleb128 .LBB32-.LBB11
	.uleb128 .LBE32-.LBB11
	.byte	0
.LLRL5:
	.byte	0x5
	.4byte	.LBB13
	.byte	0x4
	.uleb128 .LBB13-.LBB13
	.uleb128 .LBE13-.LBB13
	.byte	0x4
	.uleb128 .LBB22-.LBB13
	.uleb128 .LBE22-.LBB13
	.byte	0x4
	.uleb128 .LBB23-.LBB13
	.uleb128 .LBE23-.LBB13
	.byte	0x4
	.uleb128 .LBB24-.LBB13
	.uleb128 .LBE24-.LBB13
	.byte	0
.LLRL7:
	.byte	0x5
	.4byte	.LBB14
	.byte	0x4
	.uleb128 .LBB14-.LBB14
	.uleb128 .LBE14-.LBB14
	.byte	0x4
	.uleb128 .LBB18-.LBB14
	.uleb128 .LBE18-.LBB14
	.byte	0x4
	.uleb128 .LBB19-.LBB14
	.uleb128 .LBE19-.LBB14
	.byte	0x4
	.uleb128 .LBB20-.LBB14
	.uleb128 .LBE20-.LBB14
	.byte	0x4
	.uleb128 .LBB21-.LBB14
	.uleb128 .LBE21-.LBB14
	.byte	0
.LLRL9:
	.byte	0x5
	.4byte	.LBB15
	.byte	0x4
	.uleb128 .LBB15-.LBB15
	.uleb128 .LBE15-.LBB15
	.byte	0x4
	.uleb128 .LBB16-.LBB15
	.uleb128 .LBE16-.LBB15
	.byte	0x4
	.uleb128 .LBB17-.LBB15
	.uleb128 .LBE17-.LBB15
	.byte	0
.LLRL12:
	.byte	0x5
	.4byte	.LBB29
	.byte	0x4
	.uleb128 .LBB29-.LBB29
	.uleb128 .LBE29-.LBB29
	.byte	0x4
	.uleb128 .LBB30-.LBB29
	.uleb128 .LBE30-.LBB29
	.byte	0
.LLRL14:
	.byte	0x7
	.4byte	.LFB5
	.uleb128 .LFE5-.LFB5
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
	.4byte	.LASF21
	.byte	0x2
	.uleb128 0x1
	.uleb128 0x1f
	.uleb128 0x2
	.uleb128 0xb
	.uleb128 0x2
	.4byte	.LASF0
	.byte	0
	.4byte	.LASF22
	.byte	0x1
.LELTP0:
	.byte	0
	.uleb128 0x5
	.byte	0x2
	.4byte	.LM1
	.byte	0x56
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
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM4-.LM3
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM5-.LM4
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM6-.LM5
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM7-.LM6
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM8-.LM7
	.byte	0x1
	.byte	0x5
	.uleb128 0x8
	.byte	0x9
	.2byte	.LM9-.LM8
	.byte	0x1
	.byte	0x5
	.uleb128 0x21
	.byte	0x9
	.2byte	.LM10-.LM9
	.byte	0x1
	.byte	0x5
	.uleb128 0x8
	.byte	0x9
	.2byte	.LM11-.LM10
	.byte	0x6
	.byte	0x1a
	.byte	0x5
	.uleb128 0x5
	.byte	0x9
	.2byte	.LM12-.LM11
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x31
	.byte	0x9
	.2byte	.LM13-.LM12
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x6
	.byte	0x3
	.sleb128 -23
	.byte	0x1
	.byte	0x5
	.uleb128 0x1f
	.byte	0x9
	.2byte	.LM14-.LM13
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x1f
	.byte	0x5
	.uleb128 0x3a
	.byte	0x9
	.2byte	.LM15-.LM14
	.byte	0x1
	.byte	0x5
	.uleb128 0x31
	.byte	0x9
	.2byte	.LM16-.LM15
	.byte	0x1
	.byte	0x5
	.uleb128 0x3f
	.byte	0x9
	.2byte	.LM17-.LM16
	.byte	0xf
	.byte	0x5
	.uleb128 0xe
	.byte	0x9
	.2byte	.LM18-.LM17
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x18
	.byte	0x5
	.uleb128 0x14
	.byte	0x9
	.2byte	.LM19-.LM18
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x1c
	.byte	0x5
	.uleb128 0x1a
	.byte	0x9
	.2byte	.LM20-.LM19
	.byte	0x1c
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM21-.LM20
	.byte	0x1
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM22-.LM21
	.byte	0x19
	.byte	0x5
	.uleb128 0xc
	.byte	0x9
	.2byte	.LM23-.LM22
	.byte	0x1
	.byte	0x5
	.uleb128 0xc
	.byte	0x9
	.2byte	.LM24-.LM23
	.byte	0x1
	.byte	0x5
	.uleb128 0xc
	.byte	0x9
	.2byte	.LM25-.LM24
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x6
	.byte	0x3
	.sleb128 -27
	.byte	0x1
	.byte	0x5
	.uleb128 0x1f
	.byte	0x9
	.2byte	.LM26-.LM25
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0xe
	.byte	0x9
	.2byte	.LM27-.LM26
	.byte	0x19
	.byte	0x5
	.uleb128 0x17
	.byte	0x9
	.2byte	.LM28-.LM27
	.byte	0x1
	.byte	0x5
	.uleb128 0x17
	.byte	0x9
	.2byte	.LM29-.LM28
	.byte	0x19
	.byte	0x5
	.uleb128 0x14
	.byte	0x9
	.2byte	.LM30-.LM29
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x18
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM31-.LM30
	.byte	0x6
	.byte	0x13
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM32-.LM31
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM33-.LM32
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM34-.LM33
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0xd
	.byte	0x9
	.2byte	.LM35-.LM34
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x26
	.byte	0x9
	.2byte	.LM36-.LM35
	.byte	0x1
	.byte	0x5
	.uleb128 0x17
	.byte	0x9
	.2byte	.LM37-.LM36
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x3
	.byte	0x6
	.byte	0x16
	.byte	0x5
	.uleb128 0x24
	.byte	0x9
	.2byte	.LM38-.LM37
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM39-.LM38
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM40-.LM39
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x1a
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM41-.LM40
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x14
	.byte	0x9
	.2byte	.LM42-.LM41
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM43-.LM42
	.byte	0x19
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM44-.LM43
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x15
	.byte	0x5
	.uleb128 0x1a
	.byte	0x9
	.2byte	.LM45-.LM44
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM46-.LM45
	.byte	0x1
	.byte	0x5
	.uleb128 0x1a
	.byte	0x9
	.2byte	.LM47-.LM46
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x2
	.byte	0x6
	.byte	0x12
	.byte	0x5
	.uleb128 0x2a
	.byte	0x9
	.2byte	.LM48-.LM47
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x1f
	.byte	0x9
	.2byte	.LM49-.LM48
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1f
	.byte	0x9
	.2byte	.LM50-.LM49
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x3d
	.byte	0x5
	.uleb128 0x1
	.byte	0x9
	.2byte	.LM51-.LM50
	.byte	0x3
	.sleb128 -20
	.byte	0x1
	.byte	0x5
	.uleb128 0xd
	.byte	0x9
	.2byte	.LM52-.LM51
	.byte	0x6
	.byte	0x1b
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM53-.LM52
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0xc
	.byte	0x9
	.2byte	.LM54-.LM53
	.byte	0x6
	.byte	0x1a
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM55-.LM54
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x13
	.byte	0x9
	.2byte	.LM56-.LM55
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x2
	.byte	0x6
	.byte	0x3
	.sleb128 -11
	.byte	0x1
	.byte	0x5
	.uleb128 0x2a
	.byte	0x9
	.2byte	.LM57-.LM56
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x1f
	.byte	0x9
	.2byte	.LM58-.LM57
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x1a
	.byte	0x5
	.uleb128 0x9
	.byte	0x9
	.2byte	.LM59-.LM58
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x15
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM60-.LM59
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x14
	.byte	0x9
	.2byte	.LM61-.LM60
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM62-.LM61
	.byte	0x6
	.byte	0x1b
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM63-.LM62
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x6
	.byte	0x16
	.byte	0x5
	.uleb128 0xd
	.byte	0x9
	.2byte	.LM64-.LM63
	.byte	0x18
	.byte	0x5
	.uleb128 0x12
	.byte	0x9
	.2byte	.LM65-.LM64
	.byte	0x6
	.byte	0x18
	.byte	0x5
	.uleb128 0xd
	.byte	0x9
	.2byte	.LM66-.LM65
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1a
	.byte	0x9
	.2byte	.LM67-.LM66
	.byte	0x1
	.byte	0x5
	.uleb128 0x11
	.byte	0x9
	.2byte	.LM68-.LM67
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x3
	.byte	0x6
	.byte	0x16
	.byte	0x5
	.uleb128 0x24
	.byte	0x9
	.2byte	.LM69-.LM68
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0x1
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM70-.LM69
	.byte	0x6
	.byte	0x1
	.byte	0x5
	.uleb128 0x1b
	.byte	0x9
	.2byte	.LM71-.LM70
	.byte	0
	.uleb128 0x2
	.byte	0x4
	.uleb128 0
	.byte	0x1f
	.byte	0x5
	.uleb128 0xc
	.byte	0x9
	.2byte	.LM72-.LM71
	.byte	0x1
	.byte	0x5
	.uleb128 0xc
	.byte	0x9
	.2byte	.LM73-.LM72
	.byte	0x1f
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM74-.LM73
	.byte	0x1
	.byte	0x5
	.uleb128 0x10
	.byte	0x9
	.2byte	.LM75-.LM74
	.byte	0x3
	.sleb128 -12
	.byte	0x1
	.byte	0x5
	.uleb128 0x14
	.byte	0
	.uleb128 0x5
	.byte	0x2
	.4byte	.LFE5
	.byte	0
	.uleb128 0x1
	.byte	0x1
.LELT0:
	.section	.debug_str,"MS",@progbits,1
.LASF2:
	.string	"long long unsigned int"
.LASF3:
	.string	"unsigned int"
.LASF8:
	.string	"buffer"
.LASF12:
	.string	"rounds"
.LASF19:
	.string	"consume"
.LASF4:
	.string	"param_rounds"
.LASF20:
	.string	"produce"
.LASF7:
	.string	"char"
.LASF5:
	.string	"param_words"
.LASF6:
	.string	"value"
.LASF11:
	.string	"num_cores"
.LASF14:
	.string	"round"
.LASF13:
	.string	"words"
.LASF18:
	.string	"main"
.LASF16:
	.string	"BUFFER_WORDS"
.LASF17:
	.string	"padded_int"
.LASF9:
	.string	"flag"
.LASF15:
	.string	"GNU C23 15.2.0 -mabi=ilp32 -mno-small-data-limit=0 -mno-relax -misa-spec=20191213 -march=rv32ima_zmmul_zaamo_zalrsc -g -O1 -ffreestanding -ffunction-sections -fdata-sections"
.LASF10:
	.string	"hartid"
	.section	.debug_line_str,"MS",@progbits,1
.LASF0:
	.string	"programs/workloads/producer_consumer/main.c"
.LASF21:
	.string	"programs/workloads/producer_consumer"
.LASF1:
	.string	"."
.LASF22:
	.string	"main.c"
	.ident	"GCC: (xPack GNU RISC-V Embedded GCC x86_64) 15.2.0"
	.section	.note.GNU-stack,"",@progbits
