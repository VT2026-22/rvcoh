/*
 * private_rw: every core reads, then writes, its own private array (RQ2, S4).
 *
 * No core ever touches another core's row, so there is no sharing at all.
 * The first access to each line is a read, the next one a write to the
 * same line: MSI gets the line in S and must send BusUpgr to write it;
 * MESI and MOESI get it in E (nobody else has it) and write without the bus.
 */
#include "rvcoh.h"

enum {
    MAX_CORES = 4,
    MAX_ELEMS = 1024, /* 4 KiB per core */
};

/* Workload parameters (programs/workloads/README.md): nonzero defaults. */
volatile int param_elems = 128;
volatile int param_passes = 4;

_Alignas(RVCOH_PAD) volatile int data[MAX_CORES][MAX_ELEMS];

int main(int hartid, int num_cores)
{
    if (num_cores > MAX_CORES || param_elems > MAX_ELEMS) {
        return 1;
    }
    volatile int *mine = data[hartid];
    int elems = param_elems;
    int passes = param_passes;
    for (int pass = 0; pass < passes; ++pass) {
        for (int i = 0; i < elems; ++i) {
            int value = mine[i]; /* read first ... */
            mine[i] = value + 1; /* ... then write the same word */
        }
    }
    for (int i = 0; i < elems; ++i) {
        if (mine[i] != passes) {
            return 2;
        }
    }
    return 0;
}
