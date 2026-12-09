set -eu
d=programs/scenarios/matmul
riscv64-unknown-elf-gcc -march=rv32ima -mabi=ilp32 -O1 -g -ffreestanding -nostdlib -msmall-data-limit=0 -mno-relax -ffunction-sections -fdata-sections "-fdebug-prefix-map=$PWD=." -Wall -Wextra -I programs/runtime -S "$d/race.c" -o "$d/race.s"
riscv64-unknown-elf-gcc -march=rv32ima -mabi=ilp32 -g -ffreestanding -nostdlib -mno-relax -Wl,--gc-sections -T programs/runtime/link.ld programs/runtime/crt0.S "$d/race.s" -o "$d/race.elf"
