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
	addi	sp,sp,-32
	sw	ra,28(sp)
	sw	s0,24(sp)
	mv	s0,a0
	lui	a0,%hi(.LC0)
	addi	a0,a0,%lo(.LC0)
	call	print_str
	addi	s0,s0,48
	sb	s0,15(sp)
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
	li	a0,1
	lui	a1,%hi(.LC1)
	addi	a1,a1,%lo(.LC1)
	li	a2,3
 #APP
# 41 "/mnt/d/RISC Emulator/rvcoh-main/programs/runtime/rvcoh.h" 1
	ecall
# 0 "" 2
 #NO_APP
	li	a5,3
	beq	a0,a5,.L5
	li	a0,1
.L1:
	lw	ra,28(sp)
	lw	s0,24(sp)
	addi	sp,sp,32
	jr	ra
.L5:
	lui	a0,%hi(.LC2)
	addi	a0,a0,%lo(.LC2)
	call	print_str
	li	a0,0
	j	.L1
	.size	main, .-main
	.ident	"GCC: () 10.2.0"
