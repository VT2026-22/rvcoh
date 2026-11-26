/* 最小 DMEM 讀寫測資；只有 Hart 0 寫入，適用 golden model 比對。 */
volatile int input = 7;  /* .data：由 ELF 載入初值 */
volatile int result;   /* .bss：由 ELF loader 清零 */

int main(int hartid, int num_cores)
{
    (void)num_cores;
    if (hartid != 0) {
        return 0;
    }
    if (result != 0) {
        return 1;
    }
    result = input + 5;
    return result != 12;
}
