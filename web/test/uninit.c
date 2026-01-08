// Heap out-of-bounds with malloc
#include <stdio.h>
#include <stdlib.h>

int test_malloc_oob() {
    int *test = malloc(10 * sizeof(int));
    test[0] = 1;
    int *test2;
    test2[0] = 1;
    int *arr = malloc(10 * sizeof(int));
    arr[100] = 100;



    int tt[5];
    tt[6] = 1;
    tt[7] = 1;
    // if (!arr) return -1;
    
    // Initialize array
    for (int i = 0; i < 10; i++) {
        arr[i] = i;
    }
    
    // Out-of-bounds access
    int value = arr[15];  // Access beyond allocated memory
    
    free(arr);
    return value;
}

// int heap_dependency_oob() {
//     size_t n = 100;
//     char *p = malloc(n);
//     char *q = p + n;  // 创建依赖关系：q 依赖于 p 和 n
//     *q = 'x';         // 越界访问
//     return 0;
// }


// int uaf_example() {
//     char *ptr = malloc(10);
//     *ptr = 'A';
//     free(ptr);       // 释放内存
    
//     char *alias = ptr;  // 创建别名
//     *alias = 'B';       // Use-after-free - BUG!
//     return *alias;      // Use-after-free - BUG!
// }

// int uaf_example() {
//     int *ptr = malloc(sizeof(int));
//     *ptr = 42;
//     free(ptr);       // 加入freed集合
//     *ptr = 100;      // Store到freed变量 - BUG!
//     free(ptr);       // 双重释放 - BUG!
//     return 0;
// }

int main() {
    int *x;
    int y = *x;
    int result = test_malloc_oob();
    printf("Value: %d\n", result);
    return 0;
}
