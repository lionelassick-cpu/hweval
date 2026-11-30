/* hweval micro-benchmark kernels (version 1). Prints one JSON object per invocation.
 *
 *   bench int|fp|vec  <seconds> <reps> <cpu,cpu,...> [warm-up seconds]   (one pinned thread per CPU)
 *   bench triad       <MiB per array> <reps> <cpu,...> [spin-up seconds]
 *   bench latency     <KiB> <reps> <cpu> [spin-up seconds]
 *   bench memcheck    <MiB> <passes> <cpu>
 *
 * Every run performs one additional warm-up repetition that is not reported (compute kernels:
 * 0.2 s unless a duration is given, because clock ramp-up can take seconds).
 */
#define _GNU_SOURCE
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define MAX_THREADS 1024
#define CHUNK 100000

typedef float vf __attribute__((vector_size(64)));

static double now(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec + 1e-9 * (double)t.tv_nsec;
}

static void pin(int cpu) {
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(cpu, &set);
    if (pthread_setaffinity_np(pthread_self(), sizeof set, &set) != 0) {
        fprintf(stderr, "cannot pin to cpu %d\n", cpu);
        exit(3);
    }
}

/* Integer: dependent xorshift-multiply chain; one "op" is one chain step. */
static uint64_t int_chunk(uint64_t x) {
    for (int i = 0; i < CHUNK; i++) {
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        x *= 0x2545F4914F6CDD1DULL;
    }
    return x;
}

/* Scalar double: four independent multiply-add chains, 8 floating point ops per step. */
__attribute__((optimize("no-tree-vectorize"))) static double fp_chunk(double s) {
    double a = s, b = s + 0.1, c = s + 0.2, d = s + 0.3;
    const double m = 0.999999, k = 1e-6;
    for (int i = 0; i < CHUNK; i++) {
        a = a * m + k;
        b = b * m + k;
        c = c * m + k;
        d = d * m + k;
    }
    return a + b + c + d;
}

/* Vector single precision: 12 independent accumulators of 16 floats (512 bit). */
static float vec_chunk(float s) {
    vf acc[12];
    const vf m = {0.999f, 0.999f, 0.999f, 0.999f, 0.999f, 0.999f, 0.999f, 0.999f,
                  0.999f, 0.999f, 0.999f, 0.999f, 0.999f, 0.999f, 0.999f, 0.999f};
    for (int j = 0; j < 12; j++)
        for (int l = 0; l < 16; l++) acc[j][l] = s + (float)(j + l) * 0.01f;
    for (int i = 0; i < CHUNK; i++) {
#pragma GCC unroll 12
        for (int j = 0; j < 12; j++) acc[j] = acc[j] * m + m;
    }
    float sum = 0;
    for (int j = 0; j < 12; j++)
        for (int l = 0; l < 16; l++) sum += acc[j][l];
    return sum;
}

typedef struct {
    int kind, cpu;
    double deadline, end;
    uint64_t chunks;
    volatile double sink;
    pthread_barrier_t *start;
} job_t;

static void *compute_thread(void *arg) {
    job_t *j = arg;
    pin(j->cpu);
    pthread_barrier_wait(j->start);
    uint64_t x = 88172645463325252ULL + (uint64_t)j->cpu;
    double d = 1.0;
    float f = 1.0f;
    do {
        if (j->kind == 0) x = int_chunk(x);
        else if (j->kind == 1) d = fp_chunk(d * 0.25);
        else f = vec_chunk(f * 0.001f);
        j->chunks++;
        j->end = now();
    } while (j->end < j->deadline);
    j->sink = (double)x + d + (double)f;
    return NULL;
}

/* Returns the rate in millions of operations per second. */
static double compute_once(int kind, double seconds, const int *cpus, int n) {
    pthread_t th[MAX_THREADS];
    static job_t jobs[MAX_THREADS];
    pthread_barrier_t start;
    pthread_barrier_init(&start, NULL, (unsigned)n + 1);
    double t0 = now();
    for (int i = 0; i < n; i++) {
        jobs[i] = (job_t){.kind = kind, .cpu = cpus[i], .deadline = t0 + seconds, .start = &start};
        if (pthread_create(&th[i], NULL, compute_thread, &jobs[i])) exit(4);
    }
    pthread_barrier_wait(&start);
    t0 = now();
    for (int i = 0; i < n; i++) jobs[i].deadline = t0 + seconds;
    double end = t0;
    uint64_t chunks = 0;
    for (int i = 0; i < n; i++) {
        pthread_join(th[i], NULL);
        chunks += jobs[i].chunks;
        if (jobs[i].end > end) end = jobs[i].end;
    }
    pthread_barrier_destroy(&start);
    const double ops_per_step[3] = {1.0, 8.0, 12.0 * 16.0 * 2.0};
    return (double)chunks * CHUNK * ops_per_step[kind] / (end - t0) / 1e6;
}

/* Keep the calling thread busy so that the core clock has ramped up before a measurement. */
static void spin(double seconds) {
    if (seconds <= 0) return;
    double end = now() + seconds;
    uint64_t x = 88172645463325252ULL;
    while (now() < end) x = int_chunk(x);
    __asm__ volatile("" : : "r"(x) : "memory");
}

/* STREAM-like copy and triad; each thread works on its own contiguous slice. */
typedef struct {
    double *a, *b, *c;
    size_t lo, hi;
    int cpu, rounds;
    pthread_barrier_t *bar;
    double warm;
} stream_t;

static void *stream_thread(void *arg) {
    stream_t *s = arg;
    pin(s->cpu);
    for (size_t i = s->lo; i < s->hi; i++) { /* first touch */
        s->a[i] = 0.0;
        s->b[i] = 1.5;
        s->c[i] = 2.5;
    }
    spin(s->warm);
    for (int r = 0; r < s->rounds; r++) {
        pthread_barrier_wait(s->bar);
        for (size_t i = s->lo; i < s->hi; i++) s->a[i] = s->b[i];
        __asm__ volatile("" : : "r"(s->a) : "memory");
        pthread_barrier_wait(s->bar);
        pthread_barrier_wait(s->bar);
        for (size_t i = s->lo; i < s->hi; i++) s->a[i] = s->b[i] + 3.0 * s->c[i];
        __asm__ volatile("" : : "r"(s->a) : "memory");
        pthread_barrier_wait(s->bar);
    }
    return NULL;
}

static void print_array(const char *name, const double *v, int n) {
    printf("\"%s\":[", name);
    for (int i = 0; i < n; i++) printf("%s%.6f", i ? "," : "", v[i]);
    printf("]");
}

static int run_triad(size_t mib, int reps, const int *cpus, int n, double warm) {
    size_t len = mib * 1024 * 1024 / sizeof(double);
    double *a, *b, *c;
    if (posix_memalign((void **)&a, 64, len * 8) || posix_memalign((void **)&b, 64, len * 8) ||
        posix_memalign((void **)&c, 64, len * 8))
        return 5;
    pthread_barrier_t bar;
    pthread_barrier_init(&bar, NULL, (unsigned)n + 1);
    pthread_t th[MAX_THREADS];
    static stream_t s[MAX_THREADS];
    for (int i = 0; i < n; i++) {
        s[i] = (stream_t){a, b, c, len * (size_t)i / (size_t)n, len * (size_t)(i + 1) / (size_t)n,
                          cpus[i], reps + 1, &bar, warm};
        if (pthread_create(&th[i], NULL, stream_thread, &s[i])) return 4;
    }
    double *copy = calloc((size_t)reps, 8), *triad = calloc((size_t)reps, 8);
    for (int r = 0; r <= reps; r++) {
        pthread_barrier_wait(&bar);
        double t0 = now();
        pthread_barrier_wait(&bar);
        double t1 = now();
        pthread_barrier_wait(&bar);
        double t2 = now();
        pthread_barrier_wait(&bar);
        double t3 = now();
        if (r) { /* MB = 1e6 bytes; copy moves 2 arrays, triad 3 */
            copy[r - 1] = 2.0 * (double)len * 8 / (t1 - t0) / 1e6;
            triad[r - 1] = 3.0 * (double)len * 8 / (t3 - t2) / 1e6;
        }
    }
    for (int i = 0; i < n; i++) pthread_join(th[i], NULL);
    int ok = a[0] == 1.5 + 3.0 * 2.5 && a[len - 1] == a[0];
    printf("{\"ok\":%s,", ok ? "true" : "false");
    print_array("copy", copy, reps);
    printf(",");
    print_array("triad", triad, reps);
    printf("}\n");
    return 0;
}

static uint64_t rng(uint64_t *s) {
    *s ^= *s << 13;
    *s ^= *s >> 7;
    *s ^= *s << 17;
    return *s;
}

/* Pointer chase through a single random cycle (Sattolo) with 64-byte stride. */
static int run_latency(size_t kib, int reps, int cpu, double warm) {
    pin(cpu);
    size_t lines = kib * 1024 / 64;
    if (lines < 2) return 2;
    char *buf;
    size_t *order = malloc(lines * sizeof *order);
    if (posix_memalign((void **)&buf, 4096, lines * 64) || !order) return 5;
    for (size_t i = 0; i < lines; i++) order[i] = i;
    uint64_t seed = 12345;
    for (size_t i = lines - 1; i > 0; i--) {
        size_t j = rng(&seed) % i;
        size_t t = order[i];
        order[i] = order[j];
        order[j] = t;
    }
    for (size_t i = 0; i < lines; i++) *(void **)(buf + order[i] * 64) = buf + order[(i + 1) % lines] * 64;
    free(order);
    spin(warm);
    double *ns = calloc((size_t)reps, 8);
    void **p = (void **)buf;
    long loads = 1000000;
    { /* calibrate so that one repetition lasts about 0.25 s */
        double t0 = now();
        for (long i = 0; i < loads; i++) p = (void **)*p;
        double want = 0.25 / ((now() - t0) / (double)loads);
        loads = want < 1e6 ? 1000000 : want > 4e8 ? 400000000 : (long)want;
        loads -= loads % 8;
    }
    for (int r = 0; r <= reps; r++) {
        double t0 = now();
        for (long i = 0; i < loads; i += 8) {
#pragma GCC unroll 8
            for (int u = 0; u < 8; u++) p = (void **)*p;
        }
        double t1 = now();
        __asm__ volatile("" : : "r"(p) : "memory");
        if (r) ns[r - 1] = (t1 - t0) / (double)loads * 1e9;
    }
    printf("{\"ok\":true,\"loads\":%ld,", loads);
    print_array("ns_per_load", ns, reps);
    printf("}\n");
    return 0;
}

/* Write pseudo-random patterns and verify them. Not a replacement for an offline memory tester. */
static int run_memcheck(size_t mib, int passes, int cpu) {
    pin(cpu);
    size_t len = mib * 1024 * 1024 / 8;
    uint64_t *m = malloc(len * 8);
    if (!m) return 5;
    uint64_t errors = 0;
    for (int p = 0; p < passes; p++) {
        uint64_t s = 0x9E3779B97F4A7C15ULL + (uint64_t)p, v = s;
        for (size_t i = 0; i < len; i++) m[i] = rng(&v);
        __asm__ volatile("" : : "r"(m) : "memory");
        v = s;
        for (size_t i = 0; i < len; i++) errors += m[i] != rng(&v);
    }
    printf("{\"ok\":%s,\"errors\":%llu,\"passes\":%d}\n", errors ? "false" : "true",
           (unsigned long long)errors, passes);
    return 0;
}

static int parse_cpus(char *list, int *cpus) {
    int n = 0;
    for (char *t = strtok(list, ","); t && n < MAX_THREADS; t = strtok(NULL, ",")) cpus[n++] = atoi(t);
    return n;
}

int main(int argc, char **argv) {
    if (argc != 5 && argc != 6) return 2;
    double warm = argc == 6 ? atof(argv[5]) : -1.0; /* negative: use the default of the mode */
    static int cpus[MAX_THREADS];
    const char *mode = argv[1];
    double size = atof(argv[2]);
    int reps = atoi(argv[3]);
    int n = parse_cpus(argv[4], cpus);
    if (size <= 0 || reps < 1 || reps > 10000 || n < 1) return 2;
    if (!strcmp(mode, "triad")) return run_triad((size_t)size, reps, cpus, n, warm < 0 ? 0 : warm);
    if (!strcmp(mode, "latency")) return run_latency((size_t)size, reps, cpus[0], warm < 0 ? 0 : warm);
    if (!strcmp(mode, "memcheck")) return run_memcheck((size_t)size, reps, cpus[0]);
    int kind = !strcmp(mode, "int") ? 0 : !strcmp(mode, "fp") ? 1 : !strcmp(mode, "vec") ? 2 : -1;
    if (kind < 0) return 2;
    if (warm < 0) warm = 0.2;
    if (warm > 0) compute_once(kind, warm, cpus, n); /* warm-up, not reported */
    double *rate = calloc((size_t)reps, 8);
    for (int r = 0; r < reps; r++) rate[r] = compute_once(kind, size, cpus, n);
    printf("{\"ok\":true,");
    print_array("rate", rate, reps);
    printf("}\n");
    return 0;
}
