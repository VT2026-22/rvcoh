#include "rvcoh.h"

enum { N = 2 };

// Each matrix occupies one 16-byte cache line with the demo configuration.
_Alignas(16) volatile int matrix_a[N][N] = {{1, 2}, {3, 4}};
_Alignas(16) volatile int matrix_b[N][N] = {{5, 6}, {7, 8}};
_Alignas(16) volatile int matrix_c[N][N];

int main(int hartid, int num_cores)
{
    if (num_cores != N) {
        return 1;
    }

    // Each Hart owns one output row. The two rows share a cache line,
    // but the Harts never write the same element.
    int row = hartid;
    for (int col = 0; col < N; ++col) {
        int sum = 0;
        for (int k = 0; k < N; ++k) {
            sum += matrix_a[row][k] * matrix_b[k][col];
        }
        matrix_c[row][col] = sum;
    }
    return 0;
}
