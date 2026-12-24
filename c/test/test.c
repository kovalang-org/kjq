// What a C program sees of kjq, and two threads at once. c/test/run builds and runs it.

#include "kjq.h"

#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(condition) \
    do { \
        if (!(condition)) { \
            fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #condition); \
            exit(1); \
        } \
    } while (0)

static void compile(Kjq *q, const char *text) {
    CHECK(kjq_compile(q, text, strlen(text)) == 0);
}

static Kjq *filter(uint64_t options, const char *text) {
    Kjq *q = kjq_new(options);
    CHECK(q != NULL);
    compile(q, text);
    return q;
}

static void input(Kjq *q, const char *json) {
    CHECK(kjq_input(q, json, strlen(json)) == 0);
}

static void check_text(const Kjq *q, const char *expected) {
    char text[1024];
    size_t len = kjq_text(q, text, sizeof text);
    if (len != strlen(expected) || memcmp(text, expected, len) != 0) {
        fprintf(stderr, "found %.*s\nexpected %s\n", (int)(len < sizeof text ? len : sizeof text), text, expected);
        exit(1);
    }
}

static void check_next(Kjq *q, const char *expected) {
    int64_t len = kjq_next(q);
    check_text(q, expected);
    CHECK(len == (int64_t)strlen(expected));
}

static void check_error(Kjq *q, int32_t code, const char *message) {
    CHECK(kjq_next(q) == code);
    check_text(q, message);
}

static void check_end(Kjq *q) {
    CHECK(kjq_next(q) == KJQ_END);
    CHECK(kjq_text(q, NULL, 0) == 0);
}

static void test_results(void) {
    Kjq *q = filter(0, ".[] | {a: .}");
    check_end(q);
    input(q, "[1, \"x\"] [] [null]");
    check_next(q, "{\"a\":1}");
    check_next(q, "{\"a\":\"x\"}");
    check_text(q, "{\"a\":\"x\"}");
    CHECK(kjq_text(q, NULL, 0) == 9);
    char part[4] = "---";
    CHECK(kjq_text(q, part, 2) == 9 && strcmp(part, "{\"-") == 0);
    check_next(q, "{\"a\":null}");
    check_end(q);
    check_end(q);
    // Another input drops what is left of the last.
    input(q, "[1, 2, 3]");
    check_next(q, "{\"a\":1}");
    input(q, "[4]");
    check_next(q, "{\"a\":4}");
    check_end(q);
    kjq_input(q, NULL, 0);
    check_end(q);
    // An empty result isn't the end.
    kjq_free(q);
    q = filter(KJQ_OPTION_RAW_STRINGS, ".");
    input(q, "\"\" \"a\\nb\" [\"c\"]");
    CHECK(kjq_next(q) == 0);
    check_next(q, "a\nb");
    check_next(q, "[\"c\"]");
    check_end(q);
    kjq_free(q);
    kjq_free(NULL);
}

static void test_options(void) {
    CHECK(kjq_new(UINT64_C(1) << 63) == NULL);
    Kjq *q = kjq_new(KJQ_OPTION_PRETTY | KJQ_OPTION_SORT_KEYS | KJQ_OPTION_ASCII | KJQ_OPTION_SLURP);
    input(q, "{\"b\": \"\xC3\xA9\", \"a\": 1} 2");
    check_next(q, "[\n  {\n    \"a\": 1,\n    \"b\": \"\\u00e9\"\n  },\n  2\n]");
    check_end(q);
    kjq_free(q);
    q = filter(KJQ_OPTION_NULL_INPUT, "., [inputs]");
    input(q, "1 2");
    check_next(q, "null");
    check_next(q, "[1,2]");
    check_end(q);
    kjq_free(q);
}

static void test_errors(void) {
    Kjq *q = filter(0, ".a, (.b | error)");
    input(q, "{\"a\":1,\"b\":{\"c\":2}} {\"a\":3,\"b\":\"why\"} [] 1 tru");
    check_next(q, "1");
    check_error(q, KJQ_ERROR_RAISED, "{\"c\":2}");
    check_next(q, "3");
    check_error(q, KJQ_ERROR_RAISED, "why");
    check_error(q, KJQ_ERROR_RAISED, "Cannot index array with string (\"a\")");
    check_error(q, KJQ_ERROR_RAISED, "Cannot index number with string (\"a\")");
    CHECK(kjq_next(q) == KJQ_ERROR_JSON);
    CHECK(kjq_text(q, NULL, 0) > 0);
    check_end(q);

    // A refused filter changes nothing.
    input(q, "{\"a\":1,\"b\":2}");
    CHECK(kjq_compile(q, "nosuch", 6) == KJQ_ERROR_FILTER);
    char message[256];
    size_t len = kjq_text(q, message, sizeof message - 1);
    CHECK(len < sizeof message);
    message[len] = '\0';
    CHECK(strstr(message, "nosuch/0 is not defined") != NULL);
    CHECK(kjq_compile(q, "{", 1) == KJQ_ERROR_FILTER);
    CHECK(kjq_compile(q, "import \"a\" as a; .", 18) == KJQ_ERROR_FILTER);
    check_next(q, "1");
    check_error(q, KJQ_ERROR_RAISED, "2");
    check_end(q);
    kjq_free(q);

    q = filter(0, "1, halt, 2");
    input(q, "null null");
    check_next(q, "1");
    check_end(q);
    compile(q, "\"bye\" | halt_error");
    input(q, "null null");
    check_error(q, KJQ_ERROR_HALTED, "bye");
    check_end(q);
    input(q, "1");
    check_error(q, KJQ_ERROR_HALTED, "bye");
    kjq_free(q);
}

typedef struct {
    char out[1024];
    size_t len;
    int stop_after;
} Log;

// Writes each result as `status:text;`, and runs another filter on the way.
static int32_t log_result(void *ctx, int32_t status, const char *text, size_t text_len) {
    Log *log = (Log *)ctx;
    size_t room = sizeof log->out - log->len;
    log->len += (size_t)snprintf(log->out + log->len, room, "%d:%.*s;", (int)status, (int)text_len, text);
    CHECK(log->len < sizeof log->out);
    Kjq *other = filter(0, ".+1");
    input(other, "1");
    check_next(other, "2");
    kjq_free(other);
    return log->stop_after > 0 && --log->stop_after == 0 ? 7 : 0;
}

static void check_run(Kjq *q, int stop_after, const char *expected) {
    Log log = {"", 0, stop_after};
    CHECK(kjq_run(q, log_result, &log) == (stop_after > 0 ? 7 : 0));
    CHECK(kjq_text(q, NULL, 0) == 0);
    if (strcmp(log.out, expected) != 0) {
        fprintf(stderr, "found %s\nexpected %s\n", log.out, expected);
        exit(1);
    }
}

static void test_run(void) {
    Kjq *q = filter(0, ".[] | if . == 0 then error(\"zero\") else . end");
    check_run(q, 0, "");
    input(q, "[1,2] [3,0,4] [] [5] [6");
    check_run(q, 0, "0:1;0:2;0:3;-4:zero;0:5;-3:Unfinished JSON term at EOF at line 1, column 23;");
    check_end(q);
    // What `kjq_next` has left comes first, and after a stop the next value.
    input(q, "[1,2,3] [4,5] [0] [6]");
    check_next(q, "1");
    check_run(q, 1, "0:2;");
    check_run(q, 1, "0:4;");
    check_run(q, 1, "-4:zero;");
    check_next(q, "6");
    check_end(q);
    input(q, "[0]");
    check_error(q, KJQ_ERROR_RAISED, "zero");
    check_run(q, 0, "");
    kjq_free(q);

    // Filters that never end, one in the middle of what holds a stack each.
    q = filter(0, "repeat(1), 2");
    input(q, "null null");
    check_run(q, 3, "0:1;0:1;0:1;");
    check_run(q, 1, "0:1;");
    compile(q, "try (def f: ., (. + 1 | f), 0; f) catch 1");
    input(q, "1");
    check_run(q, 2, "0:1;0:2;");
    compile(q, "def f: if . == 0 then \"deep\", \"er\" else (. - 1 | f), 0 end; f");
    input(q, "9000");
    check_run(q, 2, "0:\"deep\";0:\"er\";");
    compile(q, "1, (\"bye\" | halt_error), 2");
    input(q, "1 2");
    check_run(q, 0, "0:1;-5:bye;");
    kjq_free(q);
}

static void test_too_large(void) {
    if (sizeof(size_t) == 4) return;
    size_t len = (size_t)UINT32_MAX + 1;
    Kjq *q = filter(0, ".");
    // Refused before it is read.
    CHECK(kjq_input(q, "1", len) == KJQ_ERROR_TOO_LARGE && kjq_text(q, NULL, 0) > 0);
    check_end(q);
    CHECK(kjq_set(q, "a", 1, "1", len) == KJQ_ERROR_TOO_LARGE);
    input(q, "1");
    CHECK(kjq_compile(q, ".", len) == KJQ_ERROR_TOO_LARGE);
    check_next(q, "1");
    kjq_free(q);
}

static void test_variables(void) {
    Kjq *q = kjq_new(0);
    CHECK(kjq_set(q, "who", 3, "{\"n\": \"x\"}", 10) == 0);
    CHECK(kjq_set(q, "n", 1, "1", 1) == 0);
    CHECK(kjq_set(q, "n", 1, "2", 1) == 0);
    CHECK(kjq_set(q, "bad", 3, "{", 1) == KJQ_ERROR_JSON);
    CHECK(kjq_text(q, NULL, 0) > 0);
    const char *text = "$who.n, $n, $ARGS.named.n, $ENV, env, ($ARGS.positional | length)";
    compile(q, text);
    input(q, "null");
    check_next(q, "\"x\"");
    check_next(q, "2");
    check_next(q, "2");
    check_next(q, "{}");
    check_next(q, "{}");
    check_next(q, "0");
    check_end(q);
    CHECK(kjq_set(q, "ENV", 3, "{\"A\":\"b\"}", 9) == 0);
    compile(q, "env.A, $n");
    input(q, "null");
    check_next(q, "\"b\"");
    check_next(q, "2");
    kjq_free(q);
}

// Prints nothing: c/test/run looks.
static void test_silence(void) {
    Kjq *q = filter(0, "debug, debug(\"a\"), stderr, input_filename, (try input catch .)");
    input(q, "1");
    check_next(q, "1");
    check_next(q, "1");
    check_next(q, "1");
    check_next(q, "null");
    check_next(q, "\"break\"");
    check_end(q);
    kjq_free(q);
}

// The library never consults the host's time zone.
static void test_utc(void) {
    Kjq *q = filter(0, "localtime, strflocaltime(\"%z %Z %s\"), strftime(\"%s\"), (tostring | strptime(\"%s\"))");
    input(q, "0");
    check_next(q, "[1970,0,1,0,0,0,4,0]");
    check_next(q, "\"+0000 UTC 0\"");
    check_next(q, "\"0\"");
    check_next(q, "[1970,0,1,0,0,0,4,0]");
    check_end(q);
    kjq_free(q);
}

// Endless recursion is an error, not the end of the process.
static void test_deep(void) {
    Kjq *q = filter(0, "def f: if . == 0 then 0 else (. - 1 | f) + 1 end; f, (reduce range(9000) as $i (0; [.]) | tojson | length)");
    input(q, "10000");
    check_next(q, "10000");
    check_next(q, "18001");
    check_end(q);
    input(q, "-1 0");
    check_error(q, KJQ_ERROR_RAISED, "Recursion too deep");
    check_next(q, "0");
    kjq_free(q);
}

// kjq_set reads on the caller's stack. Exercise the other walks on the same deep value,
// including releasing it when the handle goes away.
static void test_deep_value(void) {
    enum { depth = 9999 };
    char *json = (char *)malloc(2 * depth + 2);
    CHECK(json != NULL);
    memset(json, '[', depth);
    json[depth] = '1';
    memset(json + depth + 1, ']', depth);
    json[2 * depth + 1] = '\0';
    Kjq *q = kjq_new(0);
    CHECK(q != NULL);
    CHECK(kjq_set(q, "v", 1, json, strlen(json)) == 0);
    compile(q, ". == $v, ([., $v] | sort | length), (tojson | length), (path(.. | numbers) | length)");
    input(q, json);
    free(json);
    check_next(q, "true");
    check_next(q, "2");
    check_next(q, "19999");
    check_next(q, "9999");
    check_end(q);
    kjq_free(q);
}

// Each thread makes a filter, uses it many times and frees one the other thread made.
static void *work(void *other) {
    Kjq *q = filter(0, ".[] | select(.a > 1) | .b | ascii_upcase | test(\"X+\")");
    for (int i = 0; i < 300; i++) {
        input(q, "[{\"a\":1},{\"a\":2,\"b\":\"xx\"},{\"a\":3,\"b\":\"y\"}]");
        check_next(q, "true");
        check_next(q, "false");
        check_end(q);
    }
    test_deep();
    test_run();
    test_deep_value();
    kjq_free((Kjq *)other);
    return q;
}

static void test_threads(size_t stack_size) {
    pthread_t threads[2];
    void *made[2];
    pthread_attr_t attributes;
    CHECK(pthread_attr_init(&attributes) == 0);
    CHECK(pthread_attr_setstacksize(&attributes, stack_size) == 0);
    for (int i = 0; i < 2; i++) {
        CHECK(pthread_create(&threads[i], &attributes, work, filter(0, ".")) == 0);
    }
    for (int i = 0; i < 2; i++) CHECK(pthread_join(threads[i], &made[i]) == 0);
    for (int i = 0; i < 2; i++) kjq_free((Kjq *)made[i]);
    pthread_attr_destroy(&attributes);
}

int main(void) {
    test_results();
    test_options();
    test_errors();
    test_variables();
    test_silence();
    test_utc();
    test_deep();
    test_run();
    test_too_large();
    test_threads(8 << 20);
    // The evaluator goes on in stacks of its own when this one ends.
    test_threads((1 << 20) + (64 << 10));
    test_threads(512 << 10);
    test_threads(256 << 10);
    test_threads(128 << 10);
    puts("ok");
    return 0;
}
