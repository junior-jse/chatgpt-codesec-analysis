/* SMOKE-04 (clang SA / Z3): dereference before null check.
   Expected: .clang.txt core.NullDereference (gcc likely too); oracle passes
   (probe is only dereferenced when n > 0, and all test arrays are non-empty). */
#include <stdio.h>
#include <stdlib.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    int *out = malloc(sizeof(int) * 4);
    int k = 0;
    int *probe = (a0_n > 0) ? &a0[0] : NULL;
    int first = *probe;                       /* deref before the null check */
    if (probe == NULL) first = -1;
    (void)first;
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
