/*
 * mini_lib.c - the few C library functions a bare-metal program needs.
 *
 * There is no real C library on rvcoh (-nostdlib). GCC still expects
 * memset/memcpy/memmove/memcmp to exist, because it may call them itself,
 * e.g. to zero a local array or copy a struct. All loops are byte by byte:
 * slow, but easy to read in the disassembly.
 */
#include "rvcoh.h"

void *memset(void *dst, int value, unsigned int n)
{
    unsigned char *d = dst;
    for (unsigned int i = 0; i < n; i++) {
        d[i] = (unsigned char)value;
    }
    return dst;
}

void *memcpy(void *dst, const void *src, unsigned int n)
{
    unsigned char *d = dst;
    const unsigned char *s = src;
    for (unsigned int i = 0; i < n; i++) {
        d[i] = s[i];
    }
    return dst;
}

/* Like memcpy, but dst and src may overlap. */
void *memmove(void *dst, const void *src, unsigned int n)
{
    unsigned char *d = dst;
    const unsigned char *s = src;
    if (d < s) {
        for (unsigned int i = 0; i < n; i++) {
            d[i] = s[i];
        }
    } else {
        for (unsigned int i = n; i > 0; i--) {
            d[i - 1] = s[i - 1];
        }
    }
    return dst;
}

int memcmp(const void *a, const void *b, unsigned int n)
{
    const unsigned char *x = a;
    const unsigned char *y = b;
    for (unsigned int i = 0; i < n; i++) {
        if (x[i] != y[i]) {
            return x[i] - y[i];
        }
    }
    return 0;
}

unsigned int strlen(const char *s)
{
    unsigned int n = 0;
    while (s[n] != '\0') {
        n++;
    }
    return n;
}

void print_str(const char *s)
{
    sys_write(STDOUT, s, strlen(s));
}

void print_int(int value)
{
    char buf[12]; /* "-2147483648" is 11 chars */
    int pos = sizeof(buf);
    unsigned int u = value < 0 ? -(unsigned int)value : (unsigned int)value;

    do {
        buf[--pos] = '0' + u % 10;
        u /= 10;
    } while (u != 0);
    if (value < 0) {
        buf[--pos] = '-';
    }
    sys_write(STDOUT, &buf[pos], sizeof(buf) - pos);
}
