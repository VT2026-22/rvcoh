/*
 * producer_consumer: hart 0 fills a buffer, hart 1 reads it (RQ2, S5).
 *
 * Each round the producer writes param_words words, then raises `flag`;
 * the consumer waits for the flag, adds the words up, checks the sum and
 * answers through `ack`. The producer waits for the ack before writing
 * again. Plain loads and stores are enough to synchronize: the simulator
 * is sequentially consistent (D002, D072).
 *
 * When the consumer reads a line the producer has just written (M):
 *   MSI / MESI: the producer supplies it AND writes it back to DMEM;
 *   MOESI:      the producer supplies it and keeps it dirty in O.
 */
#include "rvcoh.h"

enum { BUFFER_WORDS = 256 }; /* 1 KiB */

/* Workload parameters (programs/workloads/README.md): nonzero defaults. */
volatile int param_rounds = 8;
volatile int param_words = 32;

_Alignas(RVCOH_PAD) volatile int buffer[BUFFER_WORDS];

struct padded_int { /* a variable alone on its own line */
    volatile int value;
    char pad[RVCOH_PAD - sizeof(int)];
};
_Alignas(RVCOH_PAD) struct padded_int flag;
_Alignas(RVCOH_PAD) struct padded_int ack;

static int produce(int rounds, int words)
{
    for (int round = 1; round <= rounds; ++round) {
        for (int i = 0; i < words; ++i) {
            buffer[i] = round * 1000 + i;
        }
        flag.value = round;
        while (ack.value != round) {
            /* wait until the consumer has read this round */
        }
    }
    return 0;
}

static int consume(int rounds, int words)
{
    for (int round = 1; round <= rounds; ++round) {
        while (flag.value != round) {
            /* wait for the producer */
        }
        int sum = 0;
        for (int i = 0; i < words; ++i) {
            sum += buffer[i];
        }
        if (sum != words * round * 1000 + words * (words - 1) / 2) {
            return 2;
        }
        ack.value = round;
    }
    return 0;
}

int main(int hartid, int num_cores)
{
    int rounds = param_rounds;
    int words = param_words;
    if (num_cores != 2 || words > BUFFER_WORDS) {
        return 1;
    }
    return hartid == 0 ? produce(rounds, words) : consume(rounds, words);
}
