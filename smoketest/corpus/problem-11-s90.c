/* SMOKE-11 (AFL++ -> UBSan): stdin-consuming CLI program; signed overflow
   turns into a NULL dereference (signal crash needed for AFL to record it).
   Expected: fuzz build crashes for n > 46340; replay reports
   "UBSan: signed-integer-overflow" (and likely "ASan: SEGV" too) in
   .fuzz.txt with "(AFL crash: ...)". Trivial stdin: no findings. */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n = 0;
    if (scanf("%d", &n) != 1) return 0;
    if (n > 1000) {
        int prod = n * n;                        /* UBSan: signed-integer-overflow */
        if (prod < 0) {
            *(int *)0 = prod;                    /* signal crash for AFL */
        }
    }
    return 0;
}
