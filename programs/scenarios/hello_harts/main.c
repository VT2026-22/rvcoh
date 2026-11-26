#include "rvcoh.h"

/* 每個 Hart 分多次 write 組成一行，驗證輸出不會互相混合。 */
int main(int hartid, int num_cores)
{
    (void)num_cores;
    print_str("Hello from Hart ");
    putchar('0' + hartid);
    putchar('\n');
    if (sys_write(STDOUT, "OK\n", 3) != 3) {
        return 1;
    }
    print_str("done");  /* 沒有換行的尾段，在 exit 時輸出 */
    return 0;
}
