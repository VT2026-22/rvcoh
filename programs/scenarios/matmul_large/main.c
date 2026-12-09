#include "rvcoh.h"

// A 16x16 integer matrix product C = A x B.
// Each matrix is 16 * 16 * 4 = 1024 bytes, so matrix B alone is as big as
// a 1 KiB L1; together with the rows of A and C each Hart uses, the data
// does not fit and the L1 fills up.
enum { N = 16 };

// RVCOH_ALIGNED starts each matrix on a fresh cache line.
RVCOH_ALIGNED volatile int matrix_a[N][N] = {
    { 1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2},
    { 2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3},
    { 3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4},
    { 4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5},
    { 5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6},
    { 6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7},
    { 7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1},
    { 1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2},
    { 2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3},
    { 3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4},
    { 4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5},
    { 5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6},
    { 6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7},
    { 7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1},
    { 1,  2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2},
    { 2,  3,  4,  5,  6,  7,  1,  2,  3,  4,  5,  6,  7,  1,  2,  3},
};

RVCOH_ALIGNED volatile int matrix_b[N][N] = {
    {-2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2},
    {-1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1},
    { 0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0},
    { 1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1},
    { 2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2},
    {-2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2},
    {-1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1},
    { 0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0},
    { 1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1},
    { 2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2},
    {-2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2},
    {-1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1},
    { 0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0},
    { 1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1},
    { 2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2},
    {-2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2, -1,  0,  1,  2, -2},
};

RVCOH_ALIGNED volatile int matrix_c[N][N];

int main(int hartid, int num_cores)
{
    // The Harts deal out the rows of C: with two Harts, Hart 0 computes
    // rows 0, 2, 4, ... and Hart 1 computes rows 1, 3, 5, ...
    // A row of C is 64 bytes, a whole number of lines, so the Harts never
    // write the same line.
    for (int row = hartid; row < N; row += num_cores) {
        for (int col = 0; col < N; ++col) {
            int sum = 0;
            // Walking down a column of B touches a new line at every step.
            for (int k = 0; k < N; ++k) {
                sum += matrix_a[row][k] * matrix_b[k][col];
            }
            matrix_c[row][col] = sum;
        }
    }
    return 0;
}
