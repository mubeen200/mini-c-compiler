int factorial(int n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

int main() {
    int n = input();
    int values[3];
    int total = 0;
    for (int i = 0; i < 3; i++) {
        values[i] = factorial(n - i);
        print(values[i]);
        total += values[i];
    }
    print(total);
    return total;
}
