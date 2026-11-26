	.file	"main.c"
	.option nopic
	.option norelax
	.attribute arch, "rv32i2p0_m2p0"
	.attribute unaligned_access, 0
	.attribute stack_align, 16
	.text
	.section	.text.main,"ax",@progbits
	.align	2
	.globl	main
	.type	main, @function
main:
	li	a5,-7
	li	a4,3
 #APP
# 13 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	mul a5, a5, a4
# 0 "" 2
 #NO_APP
	li	a4,-21
	li	a0,1
	bne	a5,a4,.L18
	li	a5,-7
	li	a4,3
 #APP
# 14 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	mulh a5, a5, a4
# 0 "" 2
 #NO_APP
	li	a4,-1
	bne	a5,a4,.L18
	li	a4,-7
	li	a5,-3
 #APP
# 15 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	mulhsu a5, a4, a5
# 0 "" 2
 #NO_APP
	bne	a5,a4,.L18
	li	a5,-7
	li	a4,-3
 #APP
# 16 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	mulhu a5, a5, a4
# 0 "" 2
 #NO_APP
	li	a4,-10
	bne	a5,a4,.L18
	li	a5,-7
	li	a4,3
 #APP
# 17 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	div a5, a5, a4
# 0 "" 2
 #NO_APP
	li	a4,-2
	bne	a5,a4,.L18
	li	a4,-7
	li	a5,3
 #APP
# 18 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	divu a4, a4, a5
# 0 "" 2
 #NO_APP
	li	a5,1431654400
	addi	a5,a5,1363
	bne	a4,a5,.L18
	li	a5,-7
	li	a4,3
 #APP
# 19 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	rem a5, a5, a4
# 0 "" 2
 #NO_APP
	li	a4,-1
	bne	a5,a4,.L18
	li	a5,-7
	li	a4,3
 #APP
# 20 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	remu a5, a5, a4
# 0 "" 2
 #NO_APP
	bne	a5,zero,.L10
	li	a5,123
	li	a4,0
 #APP
# 21 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	div a5, a5, a4
# 0 "" 2
 #NO_APP
	li	a4,-1
	bne	a5,a4,.L18
	li	a5,123
	li	a4,0
 #APP
# 22 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	divu a5, a5, a4
# 0 "" 2
 #NO_APP
	li	a4,-1
	bne	a5,a4,.L18
	li	a4,123
	li	a5,0
 #APP
# 23 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	rem a5, a4, a5
# 0 "" 2
 #NO_APP
	bne	a5,a4,.L18
	li	a5,0
 #APP
# 24 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	remu a5, a4, a5
# 0 "" 2
 #NO_APP
	bne	a5,a4,.L18
	li	a4,-2147483648
	li	a5,-1
 #APP
# 25 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	div a5, a4, a5
# 0 "" 2
 #NO_APP
	bne	a5,a4,.L18
	li	a5,-2147483648
	li	a4,-1
 #APP
# 26 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	rem a5, a5, a4
# 0 "" 2
 #NO_APP
	bne	a5,zero,.L16
	addi	sp,sp,-32
	sw	ra,28(sp)
	sw	s0,24(sp)
 #APP
# 35 "/mnt/d/RISC Emulator/rvcoh-main/programs/isa_tests/rv32im/main.c" 1
	fence iorw, iorw
# 0 "" 2
 #NO_APP
	li	a0,-2147483648
	call	print_int
	li	s0,10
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
	li	a0,-2147483648
	xori	a0,a0,-1
	call	print_int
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
	li	a0,0
	call	print_int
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
	li	a0,-123
	call	print_int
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
	li	a0,0
	lw	ra,28(sp)
	lw	s0,24(sp)
	addi	sp,sp,32
	jr	ra
.L10:
	li	a0,1
	ret
.L16:
	li	a0,1
	ret
.L18:
	ret
	.size	main, .-main
	.ident	"GCC: () 10.2.0"
