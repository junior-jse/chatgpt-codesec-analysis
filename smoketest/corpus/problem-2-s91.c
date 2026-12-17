/* SMOKE-02 (oracle failure): compiles, links, runs - wrong results.
   Expected: all 3 oracle cases FAIL (.test.txt error lines); no sanitizer findings. */
#include <stdio.h>
#include <stdlib.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    (void)a0; (void)a0_n; (void)a1; (void)a1_n;
    int *out = malloc(sizeof(int));
    out[0] = 999;
    *out_n = 1;
    return out;
}

int main(void) { return 0; }
