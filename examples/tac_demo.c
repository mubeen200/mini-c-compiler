// Inspect ordering in TAC; execution will be available with the VM.
int read_value() {
    return input();
}

int main() {
    int values[3];
    int i = 0;
    values[i++] += read_value();
    print(++i + i++);
    print(false && input());
    return values[0];
}
