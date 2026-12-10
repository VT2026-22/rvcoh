#include "rvcoh.h"

/* Inline asm keeps the exact instruction and avoids C undefined behaviour for divide by zero and signed overflow. */
#define CHECK(op, left, right, expected) do { \
    unsigned int actual; \
    __asm__ volatile (#op " %0, %1, %2" \
                      : "=r"(actual) : "r"((unsigned int)(left)), "r"((unsigned int)(right))); \
    if (actual != (unsigned int)(expected)) return 1; \
} while (0)

static int check_m(void)
{
    CHECK(mul, -7, 3, -21);
    CHECK(mulh, -7, 3, -1);
    CHECK(mulhsu, -7, -3, -7);
    CHECK(mulhu, -7, -3, 0xfffffff6u);
    CHECK(div, -7, 3, -2);
    CHECK(divu, -7, 3, 0x55555553u);
    CHECK(rem, -7, 3, -1);
    CHECK(remu, -7, 3, 0);
    CHECK(div, 123, 0, -1);
    CHECK(divu, 123, 0, -1);
    CHECK(rem, 123, 0, 123);
    CHECK(remu, 123, 0, 123);
    CHECK(div, 0x80000000u, -1, 0x80000000u);
    CHECK(rem, 0x80000000u, -1, 0);
    return 0;
}

int main(int hartid, int num_cores)
{
    (void)hartid;
    (void)num_cores;
    if (check_m()) return 1;
    __asm__ volatile ("fence iorw, iorw" ::: "memory");
    print_int(-2147483647 - 1);
    putchar('\n');
    print_int(2147483647);
    putchar('\n');
    print_int(0);
    putchar('\n');
    print_int(-123);
    putchar('\n');
    return 0;
}
