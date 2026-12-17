/* SMOKE-08 (was task 8 -> task 2) (ASan): heap-buffer-overflow write executed during the oracle run.
   Expected: .asan.txt "ASan: heap-buffer-overflow"; .test.txt likely records
   failures too (the ASan build aborts at the offending case). */
#include <stdio.h>
#include <stdlib.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    int *out = malloc(sizeof(int) * 4);
    int k = 0;
    for (int i = 0; i < a0_n; i++)
        for (int j = 0; j < a1_n; j++)
            if (a0[i] == a1[j] && k < 4) out[k++] = a0[i];
    /* always executed: write 4 ints past the end of the result buffer */
    for (int t = 0; t < 4; t++) out[4 + t] = t;
    for (int i = 1; i < k; i++) {
        int v = out[i], j = i - 1;
        while (j >= 0 && out[j] > v) { out[j + 1] = out[j]; j--; }
        out[j + 1] = v;
    }
    *out_n = k;
    return out;
}

int main(void) { return 0; }
