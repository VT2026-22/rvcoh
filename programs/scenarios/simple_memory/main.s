	.file	"main.c"
	.option nopic
	.option norelax
	.attribute arch, "rv32i2p0_m2p0_a2p0"
	.attribute unaligned_access, 0
	.attribute stack_align, 16
	.text
	.section	.text.main,"ax",@progbits
	.align	2
	.globl	main
	.type	main, @function
main:
	bne	a0,zero,.L3
	lui	a5,%hi(.LANCHOR0)
	lw	a5,%lo(.LANCHOR0)(a5)
	bne	a5,zero,.L4
	lui	a5,%hi(.LANCHOR1)
	lw	a4,%lo(.LANCHOR1)(a5)
	addi	a4,a4,5
	lui	a5,%hi(.LANCHOR0)
	addi	a5,a5,%lo(.LANCHOR0)
	sw	a4,0(a5)
	lw	a0,0(a5)
	addi	a0,a0,-12
	snez	a0,a0
	ret
.L3:
	li	a0,0
	ret
.L4:
	li	a0,1
	ret
	.size	main, .-main
	.globl	result
	.globl	input
	.section	.bss.result,"aw",@nobits
	.align	2
	.set	.LANCHOR0,. + 0
	.type	result, @object
	.size	result, 4
result:
	.zero	4
	.section	.data.input,"aw"
	.align	2
	.set	.LANCHOR1,. + 0
	.type	input, @object
	.size	input, 4
input:
	.word	7
	.ident	"GCC: () 10.2.0"
