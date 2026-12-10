/*
 * capacity: each core scans its own working set many times (RQ5, S6).
 *
 * Every pass a core reads a[i] and b[i] for i < param_elems, then writes
 * its own slot of `progress`. Each kind of miss has one clear source:
 *   cold      - the first touch of every line;
 *   capacity  - the working set (2 * param_elems * 4 bytes) does not fit;
 *   conflict  - b starts exactly 8 KiB after a, so a[i] and b[i] fall in
 *               the same set of every L1 up to 8 KiB: they fight in a
 *               direct-mapped cache but fit together in 2 ways;
 *   coherence - both cores write the same `progress` line every pass.
 */
#include "rvcoh.h"

enum {
    MAX_CORES = 2,
    SLOT_INTS = 2048, /* 8 KiB: the largest L1 in the RQ5 sweep */
};

/* Workload parameters (programs/workloads/README.md): nonzero defaults. */
volatile int param_elems = 64;
volatile int param_passes = 8;

/* region[hart][0] is a, region[hart][1] is b, 8 KiB apart. */
_Alignas(RVCOH_PAD) volatile int region[MAX_CORES][2][SLOT_INTS];

struct progress_line {
    volatile int pass[MAX_CORES]; /* one line, written by every core */
};
_Alignas(RVCOH_PAD) struct progress_line progress;

int main(int hartid, int num_cores)
{
    if (num_cores > MAX_CORES || param_elems > SLOT_INTS) {
        return 1;
    }
    volatile int *a = region[hartid][0];
    volatile int *b = region[hartid][1];
    int elems = param_elems;
    int passes = param_passes;
    int sum = 0;
    for (int pass = 0; pass < passes; ++pass) {
        for (int i = 0; i < elems; ++i) {
            sum += a[i] + b[i];
        }
        progress.pass[hartid] = pass + 1;
    }
    return (sum == 0 && progress.pass[hartid] == passes) ? 0 : 2;
}
