/* A tiny program whose only job is to give the DWARF line-table tests
   several functions, a loop and a call. It is never run by the tests. */
#include "rvcoh.h"

static int square(int x)
{
    return x * x;
}

int total;

int main(int hart_id, int num_cores)
{
    (void)num_cores;
    for (int i = 0; i < 4; i++) {
        total += square(i + hart_id);
    }
    return total == 14 ? 0 : 1;
}
