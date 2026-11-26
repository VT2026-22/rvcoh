# crt0.S - the first instructions every hart runs.
#
# At reset the simulator has already set, for each hart:
#   pc = _start, a0 = hartid, a1 = num_cores, sp = top of this hart's stack
# so all we do is call main(hartid, num_cores) and exit with its return value.

    .section .text.start
    .global _start
_start:
    call  main          # a0 = main(a0 = hartid, a1 = num_cores)
    li    a7, 93        # ecall 93 = exit, a0 = exit code
    ecall
1:  j     1b            # never reached: this hart has stopped
