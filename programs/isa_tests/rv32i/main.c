#include "rvcoh.h"

/*
 * RV32I instruction test. Each check uses inline asm so the exact
 * instruction is in the ELF, whatever the compiler would choose.
 * A failing check makes main return its check number (1, 2, 3, ...),
 * so the exit code tells which line failed. 0 means every check passed.
 */

static int check_number;

#define EXPECT(actual, expected) do { \
    check_number++; \
    if ((unsigned int)(actual) != (unsigned int)(expected)) return check_number; \
} while (0)

/* Register-register instruction: rd = left op right */
#define CHECK_RR(op, left, right, expected) do { \
    unsigned int rd; \
    __asm__ volatile (#op " %0, %1, %2" \
                      : "=r"(rd) : "r"((unsigned int)(left)), "r"((unsigned int)(right))); \
    EXPECT(rd, expected); \
} while (0)

/* Register-immediate instruction: rd = left op imm */
#define CHECK_RI(op, left, imm, expected) do { \
    unsigned int rd; \
    __asm__ volatile (#op " %0, %1, %2" : "=r"(rd) : "r"((unsigned int)(left)), "i"(imm)); \
    EXPECT(rd, expected); \
} while (0)

/* Branch: 1 if the branch is taken, 0 if it falls through */
#define CHECK_BRANCH(op, left, right, expected) do { \
    unsigned int taken; \
    __asm__ volatile ("li %0, 1\n\t" \
                      #op " %1, %2, 1f\n\t" \
                      "li %0, 0\n" \
                      "1:" \
                      : "=&r"(taken) : "r"((unsigned int)(left)), "r"((unsigned int)(right))); \
    EXPECT(taken, expected); \
} while (0)

static int check_register_ops(void)
{
    CHECK_RR(add, 0x7fffffffu, 1, 0x80000000u);
    CHECK_RR(sub, 3, 5, -2);
    CHECK_RR(sll, 1, 33, 2);            /* only the low 5 bits of the shift count */
    CHECK_RR(slt, -1, 1, 1);
    CHECK_RR(sltu, -1, 1, 0);
    CHECK_RR(xor, 0xff00ff00u, 0x0ff00ff0u, 0xf0f0f0f0u);
    CHECK_RR(srl, 0x80000000u, 31, 1);
    CHECK_RR(sra, 0x80000000u, 31, -1);
    CHECK_RR(or, 0xf0u, 0x0fu, 0xffu);
    CHECK_RR(and, 0xf0f0u, 0xff00u, 0xf000u);
    return 0;
}

static int check_immediate_ops(void)
{
    CHECK_RI(addi, 5, -6, -1);
    CHECK_RI(slti, -5, -4, 1);
    CHECK_RI(sltiu, 3, -1, 1);          /* -1 becomes 0xffffffff when unsigned */
    CHECK_RI(xori, 0x0f, -1, 0xfffffff0u);
    CHECK_RI(ori, 0x100, 0x0f, 0x10f);
    CHECK_RI(andi, 0x1234, 0xff, 0x34);
    CHECK_RI(slli, 3, 4, 48);
    CHECK_RI(srli, 0x80000000u, 4, 0x08000000u);
    CHECK_RI(srai, 0x80000000u, 4, 0xf8000000u);
    return 0;
}

static int check_upper_immediates(void)
{
    unsigned int value;
    unsigned int first;
    unsigned int second;
    __asm__ volatile ("lui %0, 0xabcde" : "=r"(value));
    EXPECT(value, 0xabcde000u);
    /* Two AUIPCs 4 bytes apart: the second one sees PC + 4 */
    __asm__ volatile ("auipc %0, 1\n\tauipc %1, 1" : "=&r"(first), "=r"(second));
    EXPECT(second - first, 4);
    return 0;
}

static volatile unsigned int memory_word;

static int check_loads_and_stores(void)
{
    volatile unsigned char *bytes = (volatile unsigned char *)&memory_word;
    volatile unsigned short *halves = (volatile unsigned short *)&memory_word;
    unsigned int value;
    __asm__ volatile ("sw %1, 0(%0)" : : "r"(&memory_word), "r"(0x80ff7f01u) : "memory");
    __asm__ volatile ("lb %0, 2(%1)" : "=r"(value) : "r"(bytes));
    EXPECT(value, 0xffffffffu);         /* 0xff sign-extends */
    __asm__ volatile ("lbu %0, 2(%1)" : "=r"(value) : "r"(bytes));
    EXPECT(value, 0xff);
    __asm__ volatile ("lh %0, 2(%1)" : "=r"(value) : "r"(halves));
    EXPECT(value, 0xffff80ffu);
    __asm__ volatile ("lhu %0, 2(%1)" : "=r"(value) : "r"(halves));
    EXPECT(value, 0x80ff);
    __asm__ volatile ("sb %1, 0(%0)" : : "r"(bytes), "r"(0x12345678u) : "memory");
    __asm__ volatile ("sh %1, 2(%0)" : : "r"(halves), "r"(0xcafef00du) : "memory");
    __asm__ volatile ("lw %0, 0(%1)" : "=r"(value) : "r"(&memory_word));
    EXPECT(value, 0xf00d7f78u);         /* only the low byte / half were stored */
    return 0;
}

static int check_branches(void)
{
    CHECK_BRANCH(beq, 7, 7, 1);
    CHECK_BRANCH(beq, 7, 8, 0);
    CHECK_BRANCH(bne, 7, 8, 1);
    CHECK_BRANCH(bne, 7, 7, 0);
    CHECK_BRANCH(blt, -1, 0, 1);
    CHECK_BRANCH(blt, 0, -1, 0);
    CHECK_BRANCH(bge, 0, -1, 1);
    CHECK_BRANCH(bge, -1, 0, 0);
    CHECK_BRANCH(bltu, 0, -1, 1);
    CHECK_BRANCH(bltu, -1, 0, 0);
    CHECK_BRANCH(bgeu, -1, 0, 1);
    CHECK_BRANCH(bgeu, 0, -1, 0);
    return 0;
}

/* Called through a function pointer so the compiler emits JALR. */
static int add_one(int value)
{
    return value + 1;
}

static int check_jumps(void)
{
    int (*volatile function)(int) = add_one;
    EXPECT(function(41), 42);
    return 0;
}

int main(int hartid, int num_cores)
{
    (void)hartid;
    (void)num_cores;
    int failed = check_register_ops();
    if (!failed) failed = check_immediate_ops();
    if (!failed) failed = check_upper_immediates();
    if (!failed) failed = check_loads_and_stores();
    if (!failed) failed = check_branches();
    if (!failed) failed = check_jumps();
    return failed;
}
