#include "rvcoh.h"

// Companion scene: both Harts deliberately increment the SAME word.
// Keep the broken load/add/store separate from the correct matrix product.
_Alignas(16) volatile int shared_counter;

int main(int hartid, int num_cores)
{
    (void)hartid;
    if (num_cores != 2) {
        return 1;
    }
    int old = shared_counter;
    // Expand the overlap window without introducing extra memory accesses.
    for (int wait = 0; wait < 4; ++wait) {
        __asm__ volatile ("nop");
    }
    shared_counter = old + 1;
    return 0;
}
