	.file	"main.c"
	.option nopic
	.option norelax
	.attribute arch, "rv32i2p0_m2p0_a2p0"
	.attribute unaligned_access, 0
	.attribute stack_align, 16
	.text
	.section	.rodata.main.str1.4,"aMS",@progbits,1
	.align	2
.LC0:
	.string	"My Hart ID: "
	.section	.text.main,"ax",@progbits
	.align	2
	.globl	main
	.type	main, @function
main:
	li	a5,2
	bne	a1,a5,.L3
	addi	sp,sp,-32
	sw	ra,28(sp)
	sw	s0,24(sp)
	sw	s1,20(sp)
	sw	s2,16(sp)
	mv	s0,a0
	slli	a5,a0,2
	lui	a4,%hi(.LANCHOR0)
	addi	a4,a4,%lo(.LANCHOR0)
	add	a5,a4,a5
	lw	a5,0(a5)
	li	a0,1
	beq	a5,zero,.L9
.L1:
	lw	ra,28(sp)
	lw	s0,24(sp)
	lw	s1,20(sp)
	lw	s2,16(sp)
	addi	sp,sp,32
	jr	ra
.L9:
	slli	a4,s0,2
	lui	a5,%hi(.LANCHOR1)
	addi	a5,a5,%lo(.LANCHOR1)
	add	a5,a5,a4
	lw	a0,0(a5)
	addi	s2,a0,5
	lui	s1,%hi(.LANCHOR0)
	addi	s1,s1,%lo(.LANCHOR0)
	add	s1,s1,a4
	sw	s2,0(s1)
	lui	a0,%hi(.LC0)
	addi	a0,a0,%lo(.LC0)
	call	print_str
	addi	a0,s0,48
	sb	a0,15(sp)
	li	a0,1
	addi	a1,sp,15
	li	a2,1
	li	a7,64
 #APP
# 41 "/mnt/d/RISC Emulator/rvcoh-main/programs/runtime/rvcoh.h" 1
	ecall
# 0 "" 2
 #NO_APP
	li	a5,10
	sb	a5,15(sp)
	li	a0,1
 #APP
# 41 "/mnt/d/RISC Emulator/rvcoh-main/programs/runtime/rvcoh.h" 1
	ecall
# 0 "" 2
 #NO_APP
	lw	a0,0(s1)
	sub	a0,a0,s2
	snez	a0,a0
	j	.L1
.L3:
	li	a0,1
	ret
	.size	main, .-main
	.globl	results
	.globl	inputs
	.section	.bss.results,"aw",@nobits
	.align	2
	.set	.LANCHOR0,. + 0
	.type	results, @object
	.size	results, 8
results:
	.zero	8
	.section	.data.inputs,"aw"
	.align	2
	.set	.LANCHOR1,. + 0
	.type	inputs, @object
	.size	inputs, 8
inputs:
	.word	7
	.word	11
	.ident	"GCC: () 10.2.0"
