/*
 * false_sharing: every core increments its own counter.
 *
 * The cores never touch each other's counter, so there is no data race.
 * Where the counters live decides the coherence traffic:
 *   packed (param_padded = 0): all counters sit in one 16-byte block, so
 *       they share a cache line for every line size (16/32/64): false sharing.
 *   padded (param_padded = 1): each counter starts its own 64-byte block
 *       (RVCOH_PAD), so no two counters share a line.
 * One ELF serves every line size and both layouts (D014, D078).
 */
#include "rvcoh.h"

enum { MAX_CORES = 4 };

/* Workload parameters (programs/workloads/README.md): nonzero defaults. */
volatile int param_iterations = 100;
volatile int param_padded = 1;

_Alignas(16) volatile int packed[MAX_CORES];

struct padded_counter {
    volatile int value;
    char pad[RVCOH_PAD - sizeof(int)];
};
_Alignas(RVCOH_PAD) struct padded_counter padded[MAX_CORES];

int main(int hartid, int num_cores)
{
    if (num_cores > MAX_CORES) {
        return 1;
    }
    volatile int *counter = param_padded ? &padded[hartid].value : &packed[hartid];
    int iterations = param_iterations;
    for (int i = 0; i < iterations; ++i) {
        *counter = *counter + 1; /* one load and one store per iteration */
    }
    return *counter == iterations ? 0 : 2;
}
