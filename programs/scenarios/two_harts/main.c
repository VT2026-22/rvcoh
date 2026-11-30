#include "rvcoh.h"

/* 兩個 hardware thread 各自處理一格資料，適用 golden model 比對。 */
volatile int inputs[2] = {7, 11};  /* .data：每個 Hart 的輸入 */
volatile int results[2];          /* .bss：每個 Hart 只寫自己的結果 */

int main(int hartid, int num_cores)
{
    if (num_cores != 2) {
        return 1;
    }
    if (results[hartid] != 0) {
        return 1;
    }
    int expected = inputs[hartid] + 5;
    results[hartid] = expected;
    print_str("My Hart ID: ");
    putchar('0' + hartid);  /* 本例固定兩核，ID 為 0 或 1 */
    putchar('\n');
    return results[hartid] != expected;
}
