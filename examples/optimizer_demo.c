// Constant rules apply; calls, bounds checks, and dynamic loop state remain.
int main() {
    int folded = 2 + 3 * 4;
    print(folded);
    int x = input();
    print(x + 0);
    print(x * 2);
    if (false) {
        print(input());
    } else {
        print(10 - 3);
    }
    int values[2];
    values[0] = x;
    print(values[0]);
    int i = 0;
    while (i < 2) {
        print(i);
        i++;
    }
    return 0;
}
