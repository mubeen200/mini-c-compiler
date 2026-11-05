// Syntax demonstration: typed functions, recursion, arrays, and control flow.
int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

int main() {
    int values[3];
    int i = 0;
    for (; i < 3; i++) {
        values[i] = factorial(i + 1);
        values[i] += 1;
    }
    while (i > 0) {
        --i;
        if (values[i] > 2) {
            print(values[i]);
        } else if (values[i] == 2) {
            print('A');
        } else {
            print(false);
        }
    }
    return 0;
}
