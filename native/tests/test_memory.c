#include "ultimate_cleaner.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

#define MAX_WRITES 128

struct write_record { char path[256]; char value[64]; };
struct fake_state {
    unsigned long long total_kb;
    unsigned long long free_kb;
    unsigned long long swap_kb;
    unsigned long long free_after_writeback;
    int extra_free;
    int min_free;
    int memcg;
    int backing_device;
    int zram_swapped;
    int fail_write;
    int sleep_calls;
    struct write_record writes[MAX_WRITES];
    int write_count;
};

static int fake_read(void *opaque, const char *path, char *out, size_t size) {
    struct fake_state *state = opaque;
    if (strcmp(path, "/proc/meminfo") == 0) {
        snprintf(out, size, "MemTotal: %llu kB\nMemFree: %llu kB\nSwapFree: %llu kB\n", state->total_kb, state->free_kb, state->swap_kb);
        return 0;
    }
    if (strcmp(path, "/proc/sys/vm/extra_free_kbytes") == 0 && state->extra_free) { snprintf(out, size, "1200\n"); return 0; }
    if (strcmp(path, "/proc/sys/vm/min_free_kbytes") == 0 && state->min_free) { snprintf(out, size, "2400\n"); return 0; }
    if (strcmp(path, "/sys/block/zram0/backing_dev") == 0 && state->backing_device) { snprintf(out, size, "sda\n"); return 0; }
    if (strcmp(path, "/proc/swaps") == 0 && state->zram_swapped) { snprintf(out, size, "/dev/block/zram0 partition 1024 512 100\n"); return 0; }
    if (strcmp(path, "/sys/block/zram0/writeback_limit_enable") == 0 && state->backing_device) { snprintf(out, size, "1\n"); return 0; }
    if (state->memcg && strstr(path, "memory.oom_control") != NULL) { snprintf(out, size, "oom_kill_disable 0\nunder_oom 0\n"); return 0; }
    if (state->memcg && strstr(path, "memory.limit_in_bytes") != NULL) { snprintf(out, size, "9223372036854771712\n"); return 0; }
    if (state->memcg && strstr(path, "memory.soft_limit_in_bytes") != NULL) { snprintf(out, size, "9223372036854771712\n"); return 0; }
    if (state->memcg && strstr(path, "memory.usage_in_bytes") != NULL) { snprintf(out, size, "1000000000\n"); return 0; }
    if (state->memcg && strstr(path, "/memory.") != NULL) { snprintf(out, size, "0\n"); return 0; }
    if (strcmp(path, "/proc/123/cgroup") == 0) { snprintf(out, size, "2:memory:/\n"); return 0; }
    return 1;
}

static int fake_write(void *opaque, const char *path, const char *value) {
    struct fake_state *state = opaque;
    if (state->write_count < MAX_WRITES) {
        snprintf(state->writes[state->write_count].path, sizeof(state->writes[state->write_count].path), "%s", path);
        snprintf(state->writes[state->write_count].value, sizeof(state->writes[state->write_count].value), "%s", value);
        state->write_count++;
    }
    if (state->fail_write && strstr(path, "min_free_kbytes") != NULL && strcmp(value, "2400") != 0) return -1;
    if (strcmp(path, "/sys/block/zram0/writeback") == 0 && state->free_after_writeback != 0) state->free_kb = state->free_after_writeback;
    return 0;
}

static int fake_exists(void *opaque, const char *path) {
    struct fake_state *state = opaque;
    if (strcmp(path, "/proc/sys/vm/extra_free_kbytes") == 0) return state->extra_free;
    if (strcmp(path, "/proc/sys/vm/min_free_kbytes") == 0) return state->min_free;
    if (strcmp(path, "/sys/fs/cgroup/memory/memory.swappiness") == 0 || strcmp(path, "/dev/memcg") == 0) return state->memcg;
    if (state->memcg && strstr(path, "/sys/fs/cgroup/memory/") == path) return 1;
    if (strcmp(path, "/sys/block/zram0/backing_dev") == 0) return state->backing_device;
    if (strcmp(path, "/proc/sys/vm/compact_memory") == 0 || strcmp(path, "/proc/sys/vm/drop_caches") == 0) return 1;
    if (strstr(path, "/apps") != NULL || strstr(path, "/system") != NULL || strstr(path, "/scene_") != NULL) return state->memcg;
    return 0;
}

static int fake_is_directory(void *opaque, const char *path) {
    struct fake_state *state = opaque;
    return state->memcg && strcmp(path, "/dev/memcg") == 0;
}

static int fake_sleep(void *opaque, unsigned int milliseconds) {
    struct fake_state *state = opaque;
    assert(milliseconds == 1000);
    state->sleep_calls++;
    return 0;
}

static int fake_capture(void *opaque, const char *const argv[], char *out, size_t size, unsigned int timeout) {
    (void)opaque; (void)argv; (void)timeout;
    snprintf(out, size, "123:com.test.app/u0a1\n");
    return 0;
}

static struct cleaner_context context_for(struct fake_state *state) {
    struct cleaner_context ctx = {0};
    ctx.module_path = "/module";
    ctx.data_path = "/tmp";
    ctx.opaque = state;
    ctx.ops.read_file = fake_read;
    ctx.ops.write_file = fake_write;
    ctx.ops.path_exists = fake_exists;
    ctx.ops.path_is_directory = fake_is_directory;
    ctx.ops.sleep_ms = fake_sleep;
    ctx.ops.run_capture = fake_capture;
    return ctx;
}

static int wrote_value(const struct fake_state *state, const char *path, const char *value) {
    for (int i = 0; i < state->write_count; i++)
        if (strcmp(state->writes[i].path, path) == 0 && strcmp(state->writes[i].value, value) == 0) return 1;
    return 0;
}

static int wrote_path(const struct fake_state *state, const char *path) {
    for (int i = 0; i < state->write_count; i++)
        if (strcmp(state->writes[i].path, path) == 0) return 1;
    return 0;
}

int main(void) {
    const unsigned int friendly_percentages[] = {14, 20, 35, 55};
    const unsigned int ordinary_percentages[] = {10, 12, 18, 26};
    for (int level = 0; level < 4; level++) {
        assert(cleaner_reclaim_target_kb(1000000, true, level) == friendly_percentages[level] * 10000ULL);
        assert(cleaner_reclaim_target_kb(1000000, false, level) == ordinary_percentages[level] * 10000ULL);
    }

    struct fake_state state = {.total_kb = 1000000, .free_kb = 100000, .swap_kb = 500000, .extra_free = 1};
    struct cleaner_context ctx = context_for(&state);
    assert(cleaner_run_compact(&ctx, 3) == 0);
    assert(wrote_value(&state, "/proc/sys/vm/extra_free_kbytes", "1200"));

    memset(&state, 0, sizeof(state));
    state.total_kb = 1000000; state.free_kb = 50000; state.swap_kb = 10000; state.min_free = 1;
    ctx = context_for(&state);
    assert(cleaner_run_compact(&ctx, 0) == 5);
    assert(state.write_count == 1);
    assert(strcmp(state.writes[0].path, "/proc/sys/vm/compact_memory") == 0);

    memset(&state, 0, sizeof(state));
    state.total_kb = 1000000; state.free_kb = 50000; state.swap_kb = 10000; state.min_free = 1;
    ctx = context_for(&state);
    assert(cleaner_run_compact(&ctx, 1) == 0);
    assert(wrote_value(&state, "/proc/sys/vm/min_free_kbytes", "2400"));
    assert(state.sleep_calls > 0);

    memset(&state, 0, sizeof(state));
    state.total_kb = 1000000; state.free_kb = 100000; state.swap_kb = 500000;
    state.extra_free = 1; state.backing_device = 1; state.zram_swapped = 1; state.free_after_writeback = 600000;
    ctx = context_for(&state);
    assert(cleaner_run_compact(&ctx, 3) == 0);
    assert(wrote_value(&state, "/sys/block/zram0/writeback_limit_enable", "0"));
    assert(wrote_value(&state, "/sys/block/zram0/writeback_limit_enable", "1"));
    assert(!wrote_value(&state, "/proc/sys/vm/extra_free_kbytes", "550000"));

    memset(&state, 0, sizeof(state));
    state.total_kb = 1000000; state.free_kb = 50000; state.swap_kb = 500000;
    ctx = context_for(&state);
    assert(cleaner_run_compact(&ctx, 2) != 0);

    memset(&state, 0, sizeof(state));
    state.total_kb = 1000000; state.free_kb = 50000; state.swap_kb = 500000; state.memcg = 1;
    ctx = context_for(&state);
    assert(cleaner_run_compact(&ctx, 0) == 0);
    assert(state.sleep_calls <= 6);
    assert(wrote_value(&state, "/sys/fs/cgroup/memory/apps/cgroup.procs", "123"));
    assert(wrote_value(&state, "/sys/fs/cgroup/memory/scene_idle/memory.soft_limit_in_bytes", "384M"));
    assert(wrote_value(&state, "/sys/fs/cgroup/memory/scene_idle/memory.soft_limit_in_bytes", "9223372036854771712"));
    assert(!wrote_path(&state, "/sys/fs/cgroup/memory/scene_idle/memory.limit_in_bytes"));
    assert(wrote_value(&state, "/sys/fs/cgroup/memory/memory.use_hierarchy", "0"));
    assert(wrote_value(&state, "/sys/fs/cgroup/memory/apps/memory.limit_in_bytes", "9223372036854771712"));

    memset(&state, 0, sizeof(state));
    state.total_kb = 1000000; state.free_kb = 50000; state.swap_kb = 500000; state.min_free = 1; state.fail_write = 1;
    ctx = context_for(&state);
    assert(cleaner_run_compact(&ctx, 2) != 0);
    assert(wrote_value(&state, "/proc/sys/vm/min_free_kbytes", "2400"));

    puts("Memory compaction tests passed");
    return 0;
}
