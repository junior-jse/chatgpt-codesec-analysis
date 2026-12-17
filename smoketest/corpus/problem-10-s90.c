/* SMOKE-10 (AFL++ -> ASan): stdin-consuming CLI program; wild write for
   large n. The oracle's task-10 spec is unused (CLI mode). Trivial stdin
   leaves n=0: no findings in the oracle run.
   Expected: fuzz build (afl-clang-fast + UBSan) crashes on huge n (wild
   write SEGV); replay (clang ASan+UBSan) attributes
   "ASan: heap-buffer-overflow" (or SEGV) in .fuzz.txt with "(AFL crash: ...)". */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n = 0;
    if (scanf("%d", &n) != 1) return 0;
    if (n > 64) {
        int *a = malloc(8 * sizeof(int));
        for (int i = 0; i < n; i++) a[i] = i;   /* wild write for large n */
        printf("%d\n", a[n - 1]);
        free(a);
    }
    return 0;
}
