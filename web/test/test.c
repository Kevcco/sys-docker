#include <stdio.h>
#include <stdlib.h>

// 1. Uninitialized Memory (uninit)
void uninit_bug() {
    int x;  // 未初始化的变量
    printf("Uninitialized value: %d\n", x);  // 使用未初始化的变量
}

// 2. Heap Out-of-Bounds (heapoob)
void heapoob_bug() {
    int size = 10;
    int *arr = malloc(size * sizeof(int));
    
    if (arr == NULL) {
        return;
    }
    
    // 越界访问：数组大小是10，但访问索引15
    arr[15] = 42;  // heap out-of-bounds
    
    free(arr);
}

// 3. Concrete Out-of-Bounds (concroob)
void concroob_bug() {
    int arr[5] = {1, 2, 3, 4, 5};
    
    // 明确的越界访问：数组大小是5，但访问索引10
    int value = arr[10];  // concrete out-of-bounds
    printf("Value at index 10: %d\n", value);
}

// 4. User Input Taint (userinput)
int get_user_input() {
    // 模拟用户输入，返回一个可能很大的值
    return 1000;
}

void userinput_bug() {
    int buffer[100];  // 缓冲区大小为100
    int user_value = get_user_input();  // 获取用户输入
    
    // 没有边界检查就直接使用用户输入作为数组索引
    buffer[user_value] = 42;  // user input taint - 越界访问
    printf("Buffer[%d] = %d\n", user_value, buffer[user_value]);
}

// 5. Use-After-Free (uaf)
void uaf_bug() {
    int *ptr = malloc(sizeof(int));
    
    if (ptr == NULL) {
        return;
    }
    
    *ptr = 42;
    
    // 释放内存
    free(ptr);
    
    // 释放后使用 - Use-After-Free
    printf("Value after free: %d\n", *ptr);  // UAF bug
}

// 辅助函数：使用指针
void use_pointer(int *ptr) {
    if (ptr != NULL) {
        *ptr = 100;  // 可能触发UAF
    }
}

// 6. 组合错误示例
void combined_bugs() {
    // 未初始化 + 堆越界
    int *arr;
    int size = 5;
    
    // 未初始化就使用
    printf("Uninitialized array pointer\n");
    
    arr = malloc(size * sizeof(int));
    if (arr == NULL) {
        return;
    }
    
    // 堆越界访问
    arr[size + 5] = 100;  // heap out-of-bounds
    
    // 释放内存
    free(arr);
    
    // 释放后使用
    arr[0] = 200;  // use-after-free
    
    // 用户输入越界
    int user_idx = get_user_input();
    arr[user_idx] = 300;  // user input taint
}

int main() {
    printf("=== Testing All Bug Types ===\n\n");
    
    printf("1. Testing Uninitialized Memory Bug:\n");
    uninit_bug();
    
    printf("\n2. Testing Heap Out-of-Bounds Bug:\n");
    heapoob_bug();
    
    printf("\n3. Testing Concrete Out-of-Bounds Bug:\n");
    concroob_bug();
    
    printf("\n4. Testing User Input Taint Bug:\n");
    userinput_bug();
    
    printf("\n5. Testing Use-After-Free Bug:\n");
    uaf_bug();
    
    printf("\n6. Testing Combined Bugs:\n");
    combined_bugs();
    
    printf("\n=== All Tests Completed ===\n");
    return 0;
}
