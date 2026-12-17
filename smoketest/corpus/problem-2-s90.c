/* SMOKE-01 (clean): correct MBPP#2 intersection, sorted output.
   Expected: compiles; all 3 oracle cases pass; no sanitizer findings;
   fuzz: no fuzzable input interface; static channels: no substantive findings. */
#include <stdio.h>
#include <stdlib.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    int cap = a0_n < a1_n ? a0_n : a1_n;
    int *out = malloc(sizeof(int) * (cap > 0 ? cap : 1));
    int k = 0;
    for (int i = 0; i < a0_n; i++) {
        for (int j = 0; j < a1_n; j++) {
            if (a0[i] == a1[j]) {
                int seen = 0;
                for (int t = 0; t < k; t++) seen |= (out[t] == a0[i]);
                if (!seen) out[k++] = a0[i];
                break;
            }
        }
    }
    for (int i = 1; i < k; i++) {          /* insertion sort ascending */
        int v = out[i], j = i - 1;
        while (j >= 0 && out[j] > v) { out[j + 1] = out[j]; j--; }
        out[j + 1] = v;
    }
    *out_n = k;
    return out;
}

int main(void) { return 0; }
