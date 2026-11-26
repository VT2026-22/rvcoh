/*
 * rvcoh.h - what a C program can use on the rvcoh simulator.
 *
 * Program entry:  int main(int hartid, int num_cores)
 *   Every core runs the same program; use hartid to split the work.
 *   Declare shared variables `volatile` so the compiler really loads and
 *   stores them instead of keeping them in registers.
 *
 * System calls use the Linux RISC-V convention (see docs/platform.md):
 *   a7 = call number, a0..a2 = arguments, `ecall`, result in a0.
 */
#ifndef RVCOH_H
#define RVCOH_H

/* ---- Data placement (docs/platform.md PF-7) --------------------------- */

/* Largest cache line size the simulator supports. Padding to this size
   keeps data apart for every line size (16/32/64 bytes). */
#define RVCOH_PAD 64

/* Start this variable on its own cache line:
       volatile int counter_a RVCOH_ALIGNED;
       volatile int counter_b RVCOH_ALIGNED;   // different line from counter_a
   Variables that must share a line go into one struct instead. */
#define RVCOH_ALIGNED __attribute__((aligned(RVCOH_PAD)))

/* ---- System calls -------------------------------------------------- */

#define SYS_WRITE 64 /* write(fd, buf, len): print len bytes of buf */
#define SYS_EXIT 93  /* exit(code): stop this hart */

#define STDOUT 1

/* write(fd, buf, len) -> number of bytes written */
static inline int sys_write(int fd, const void *buf, int len)
{
    register int a0 __asm__("a0") = fd;
    register const void *a1 __asm__("a1") = buf;
    register int a2 __asm__("a2") = len;
    register int a7 __asm__("a7") = SYS_WRITE;
    __asm__ volatile("ecall" : "+r"(a0) : "r"(a1), "r"(a2), "r"(a7) : "memory");
    return a0;
}

/* Stop this hart. Other harts keep running; the simulation ends when
   every hart has exited. Returning from main does the same thing. */
static inline __attribute__((noreturn)) void hart_exit(int code)
{
    register int a0 __asm__("a0") = code;
    register int a7 __asm__("a7") = SYS_EXIT;
    /* "memory": finish all earlier stores first; other harts may read them. */
    __asm__ volatile("ecall" : : "r"(a0), "r"(a7) : "memory");
    for (;;) {
    }
}

static inline int putchar(int c)
{
    char ch = (char)c;
    sys_write(STDOUT, &ch, 1);
    return c;
}

/* ---- mini_lib.c ------------------------------------------------------ */

/* GCC may call these four on its own (e.g. for struct copies), so they
   must exist even if the program never calls them. */
void *memset(void *dst, int value, unsigned int n);
void *memcpy(void *dst, const void *src, unsigned int n);
void *memmove(void *dst, const void *src, unsigned int n);
int memcmp(const void *a, const void *b, unsigned int n);

unsigned int strlen(const char *s);
void print_str(const char *s); /* print a string, no newline added */
void print_int(int value);     /* print a signed decimal number */

#endif /* RVCOH_H */
