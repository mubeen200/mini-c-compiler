// Front-end demonstration; execution is introduced in later milestones.
float factor = 1.5;
int values[3];

float scaled(int n) {
    return n * factor;
}

int main() {
    int x = input();
    {
        float x = x; // Initializer refers to the outer int x, then widens.
        print(x);
    }
    for (int i = 0; i < 3; i++) {
        values[i] = x + i;
        print(scaled(values[i]));
    }
    return 0;
}
