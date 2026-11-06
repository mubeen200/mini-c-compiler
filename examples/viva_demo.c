// Input 4: print 10, 21, 51, 17.0, true, A; return 51.
int sum_to(int n) {
    if (n <= 0) {
        return 0;
    }
    return n + sum_to(n - 1);
}

int main() {
    int n = input();
    int values[3];
    int total = 2 + 3;
    for (int i = 0; i < 3; i++) {
        values[i] = sum_to(n + i);
        total += values[i];
    }
    int cursor = 0;
    print(values[cursor++]);
    print(values[++cursor]);
    print(total);
    float mean = total / 3.0;
    print(mean);
    print(total > 0 && n >= 0);
    print('A');
    return total;
}
