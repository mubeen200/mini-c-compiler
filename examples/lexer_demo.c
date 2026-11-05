// Phase 1 demonstration: comments, all scalar types, arrays, and operators.
int main() {
    int values[3];
    float scale = 1.5;
    char marker = 'A';
    bool ready = true;

    for (int i = 0; i < 3; i++) {
        values[i] = i * 2;
        values[i] += 1;
    }
    /* These calls will execute after the later phases are implemented. */
    if (ready && values[0] != 0) {
        print(marker);
        print(scale);
    }
    return 0;
}
