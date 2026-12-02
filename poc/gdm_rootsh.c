#define _GNU_SOURCE
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (setgid(0) != 0 || setuid(0) != 0) {
        perror("setuid");
        return 1;
    }
    if (argc > 1) {
        execv(argv[1], &argv[1]);
        perror("execv");
        return 1;
    }
    execl("/bin/sh", "sh", NULL);
    perror("execl");
    return 1;
}
