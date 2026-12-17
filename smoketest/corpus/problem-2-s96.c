/* SMOKE-07 (compile error): syntax error.
   Expected: .gcc.txt / .clang.txt compile errors; dynamic skips
   ("not compilable"); fuzz marker "not fuzzed - not compilable". */
#include <stdio.h>

int *similar_elements(int a0[], int a0_n, int a1[], int a1_n, int *out_n) {
    this line is not valid C at all
}
