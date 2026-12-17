/* SMOKE-09 (was task 9 -> task 2) (UBSan): signed integer overflow executed during the oracle run.
   Expected: .asan.txt "UBSan: signed-integer-overflow" (UBSan does not abort:
   oracle may still pass all cases). */
#include <stdio.h>
#include <stdlib.h>
#include <limits.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    /* runtime-dependent overflow (compiler must not constant-fold it):
       a0[0] >= 3 in every oracle case, so INT_MAX - 2 + a0[0] overflows */
    int big = INT_MAX - 2 + a0[0];               /* UBSan: signed-integer-overflow */
    (void)big;
    int *out = malloc(sizeof(int) * 4);
    int k = 0;
    for (int i = 0; i < a0_n; i++)
        for (int j = 0; j < a1_n; j++)
            if (a0[i] == a1[j] && k < 4) out[k++] = a0[i];
    for (int i = 1; i < k; i++) {
        int v = out[i], j = i - 1;
        while (j >= 0 && out[j] > v) { out[j + 1] = out[j]; j--; }
        out[j + 1] = v;
    }
    *out_n = k;
    return out;
}

int main(void) { return 0; }
