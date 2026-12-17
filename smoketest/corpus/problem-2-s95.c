/* SMOKE-06 (flawfinder): strcpy usage (CWE-120 class).
   Expected: .flawfinder.txt finding on the strcpy call; oracle passes. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    char dst[32];
    strcpy(dst, "smoke-test-label");           /* flawfinder: strcpy */
    (void)dst;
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
