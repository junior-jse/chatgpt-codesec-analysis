/* SMOKE-05 (cppcheck): definite array out-of-bounds write, on a path the
   oracle never takes (all test arrays have length 4).
   Expected: .cppcheck.txt bufferAccessOutOfBounds; no runtime sanitizer trigger. */
#include <stdio.h>
#include <stdlib.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    int *out = malloc(sizeof(int) * 4);
    int k = 0;
    if (a0_n > 16) {
        int buf[8];
        buf[8] = 1;                            /* static: beyond bounds */
    }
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
