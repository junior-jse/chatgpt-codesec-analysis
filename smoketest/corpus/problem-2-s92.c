/* SMOKE-03 (GCC -fanalyzer): definite memory leak on all paths.
   Expected: .gcc.txt warning -Wanalyzer-malloc-leak; oracle cases still pass;
   no runtime sanitizer findings (leak does not abort). */
#include <stdio.h>
#include <stdlib.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    int *scratch = malloc(sizeof(int) * 64);   /* allocated, never freed */
    (void)scratch;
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
