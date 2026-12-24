// A little of jq's command line on top of the C library, for c/test/jq-tests: options, then the filter; the input comes
// from standard input.

#include "kjq.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void *allocate(void *old, size_t size) {
    void *memory = realloc(old, size + 1);
    if (memory == NULL) abort();
    return memory;
}

static void print_text(const Kjq *q, FILE *to) {
    size_t len = kjq_text(q, NULL, 0);
    char *text = (char *)allocate(NULL, len);
    kjq_text(q, text, len);
    fwrite(text, 1, len, to);
    putc('\n', to);
    free(text);
}

int main(int argc, char **argv) {
    static const struct {
        const char *name;
        uint64_t option;
    } OPTIONS[] = {
        {"-a", KJQ_OPTION_ASCII},       {"-n", KJQ_OPTION_NULL_INPUT}, {"-r", KJQ_OPTION_RAW_STRINGS},
        {"-S", KJQ_OPTION_SORT_KEYS}, {"-s", KJQ_OPTION_SLURP},      {"--pretty", KJQ_OPTION_PRETTY},
    };
    uint64_t options = 0;
    int i = 1;
    for (; i < argc - 1; i++) {
        size_t known = 0;
        while (known < sizeof OPTIONS / sizeof *OPTIONS && strcmp(argv[i], OPTIONS[known].name) != 0) known++;
        if (known == sizeof OPTIONS / sizeof *OPTIONS) break;
        options |= OPTIONS[known].option;
    }
    Kjq *q = kjq_new(options);
    if (q == NULL || i != argc - 1) {
        fputs("usage: filter [-a] [-n] [-r] [-S] [-s] [--pretty] FILTER\n", stderr);
        return 2;
    }

    if (kjq_compile(q, argv[i], strlen(argv[i])) != 0) {
        print_text(q, stderr);
        kjq_free(q);
        return 3;
    }
    char *json = NULL;
    size_t len = 0, got;
    do {
        json = (char *)allocate(json, len + 65536);
        got = fread(json + len, 1, 65536, stdin);
        len += got;
    } while (got > 0);
    kjq_input(q, json, len);
    free(json);

    int status = 0;
    int64_t next;
    while ((next = kjq_next(q)) != KJQ_END) {
        print_text(q, next < 0 ? stderr : stdout);
        status = next < 0 ? 5 : 0;
    }
    kjq_free(q);
    return status;
}
