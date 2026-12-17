/* SMOKE-12 (AFL++ clean stdin): stdin consumer with no defects.
   Expected: fuzzed, no sanitizer findings (.fuzz.txt info marker). */
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int n = 0;
    if (scanf("%d", &n) != 1) return 0;
    if (n > 0 && n <= 64) {
        int *a = malloc(sizeof(int) * (size_t)n);
        for (int i = 0; i < n; i++) a[i] = i;
        printf("%d\n", a[n - 1]);
        free(a);
    } else {
        printf("out of range\n");
    }
    return 0;
}
