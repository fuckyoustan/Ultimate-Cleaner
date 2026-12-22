#define _POSIX_C_SOURCE 200809L
#include "ultimate_cleaner.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MEMINFO_SIZE 8192
#define CGROUP_COUNT 5
#define CGROUP_SETTING_COUNT 12

struct memory_info {
    unsigned long long total_kb;
    unsigned long long free_kb;
    unsigned long long swap_free_kb;
};

struct cgroup_limit {
    char path[512];
    char original[64];
    int changed;
};

static const unsigned int friendly_percentages[] = {14, 20, 35, 55};
static const unsigned int ordinary_percentages[] = {10, 12, 18, 26};

unsigned long long cleaner_reclaim_target_kb(unsigned long long total_kb, bool friendly, int level) {
    unsigned int percentage;
    if (level < 0 || level > 3) return 0;
    percentage = friendly ? friendly_percentages[level] : ordinary_percentages[level];
    return (total_kb / 100ULL) * percentage;
}

static int path_exists(struct cleaner_context *ctx, const char *path) {
    return ctx->ops.path_exists != NULL && ctx->ops.path_exists(ctx->opaque, path);
}

static int path_is_directory(struct cleaner_context *ctx, const char *path) {
    return ctx->ops.path_is_directory != NULL && ctx->ops.path_is_directory(ctx->opaque, path);
}

static int read_text(struct cleaner_context *ctx, const char *path, char *buffer, size_t size) {
    if (ctx->ops.read_file == NULL) return -1;
    return ctx->ops.read_file(ctx->opaque, path, buffer, size);
}

static int write_text(struct cleaner_context *ctx, const char *path, const char *value) {
    if (ctx->ops.write_file == NULL) return -1;
    return ctx->ops.write_file(ctx->opaque, path, value);
}

static int read_memory_info(struct cleaner_context *ctx, struct memory_info *info) {
    char buffer[MEMINFO_SIZE];
    char *save = NULL;
    int found = 0;
    if (read_text(ctx, "/proc/meminfo", buffer, sizeof(buffer)) != 0) return -1;
    for (char *line = strtok_r(buffer, "\n", &save); line != NULL; line = strtok_r(NULL, "\n", &save)) {
        unsigned long long value;
        if (sscanf(line, "MemTotal: %llu", &value) == 1) { info->total_kb = value; found |= 1; }
        else if (sscanf(line, "MemFree: %llu", &value) == 1) { info->free_kb = value; found |= 2; }
        else if (sscanf(line, "SwapFree: %llu", &value) == 1) { info->swap_free_kb = value; found |= 4; }
    }
    return found == 7 ? 0 : -1;
}

static int write_number(struct cleaner_context *ctx, const char *path, unsigned long long value) {
    char text[32];
    snprintf(text, sizeof(text), "%llu", value);
    return write_text(ctx, path, text);
}

static int compact_memory(struct cleaner_context *ctx) {
    if (!path_exists(ctx, "/proc/sys/vm/compact_memory")) return 0;
    return write_text(ctx, "/proc/sys/vm/compact_memory", "1");
}

static int read_reclaim_path(struct cleaner_context *ctx, char *modify_path, size_t size, bool *friendly, char *memcg_path, size_t memcg_size) {
    *friendly = false;
    memcg_path[0] = '\0';
    if (path_exists(ctx, "/proc/sys/vm/extra_free_kbytes")) {
        snprintf(modify_path, size, "/proc/sys/vm/extra_free_kbytes");
        *friendly = true;
        return 0;
    }
    if (path_exists(ctx, "/sys/fs/cgroup/memory/memory.swappiness"))
        snprintf(memcg_path, memcg_size, "/sys/fs/cgroup/memory");
    else if (path_is_directory(ctx, "/dev/memcg"))
        snprintf(memcg_path, memcg_size, "/dev/memcg");
    if (memcg_path[0] != '\0') return 1;
    if (path_exists(ctx, "/proc/sys/vm/min_free_kbytes")) {
        snprintf(modify_path, size, "/proc/sys/vm/min_free_kbytes");
        return 0;
    }
    return -1;
}

static int try_zram_writeback(struct cleaner_context *ctx, unsigned long long target, bool *completed) {
    static const char *const ages[] = {"1800", "600", "300", "all"};
    static const char *const types[] = {"incompressible", "huge_idle", "idle"};
    char backing[128], swaps[2048], original_limit[64];
    struct memory_info info;
    int status = 0;
    *completed = false;
    if (!path_exists(ctx, "/sys/block/zram0/backing_dev")) return 0;
    if (read_text(ctx, "/proc/swaps", swaps, sizeof(swaps)) != 0 || strstr(swaps, "zram0") == NULL) return 0;
    if (read_text(ctx, "/sys/block/zram0/backing_dev", backing, sizeof(backing)) != 0) return -1;
    backing[strcspn(backing, "\r\n \t")] = '\0';
    if (backing[0] == '\0' || strcmp(backing, "none") == 0) return 0;
    if (read_text(ctx, "/sys/block/zram0/writeback_limit_enable", original_limit, sizeof(original_limit)) != 0) return -1;
    original_limit[strcspn(original_limit, "\r\n \t")] = '\0';
    if (write_text(ctx, "/sys/block/zram0/writeback_limit_enable", "0") != 0) return -1;
    for (size_t age = 0; age < sizeof(ages) / sizeof(ages[0]); age++) {
        if (write_text(ctx, "/sys/block/zram0/idle", ages[age]) != 0) continue;
        for (size_t type = 0; type < sizeof(types) / sizeof(types[0]); type++) {
            if (write_text(ctx, "/sys/block/zram0/writeback", types[type]) != 0) continue;
            if (read_memory_info(ctx, &info) != 0) { status = -1; goto done; }
            if (info.free_kb > target) { *completed = true; goto done; }
        }
    }
done:
    if (write_text(ctx, "/sys/block/zram0/writeback_limit_enable", original_limit) != 0) status = -1;
    return status;
}

static int save_cgroup_limit(struct cleaner_context *ctx, struct cgroup_limit *limit, const char *path) {
    if (!path_exists(ctx, path)) return 1;
    if (read_text(ctx, path, limit->original, sizeof(limit->original)) != 0) return -1;
    if (strstr(path, "memory.oom_control") != NULL) {
        unsigned int disabled;
        if (sscanf(limit->original, "oom_kill_disable %u", &disabled) != 1 || disabled > 1) return -1;
        snprintf(limit->original, sizeof(limit->original), "%u", disabled);
    } else limit->original[strcspn(limit->original, "\r\n \t")] = '\0';
    if (strlen(path) >= sizeof(limit->path)) return -1;
    strcpy(limit->path, path);
    limit->changed = 1;
    return 0;
}

static int restore_cgroup_limits(struct cleaner_context *ctx, struct cgroup_limit *limits, size_t count) {
    int result = 0;
    while (count > 0) {
        struct cgroup_limit *limit = &limits[--count];
        if (limit->changed && write_text(ctx, limit->path, limit->original) != 0) result = 1;
    }
    return result;
}

static int mkdir_if_missing(struct cleaner_context *ctx, const char *path) {
    if (path_exists(ctx, path)) return 0;
    if (ctx->ops.make_directory == NULL) return -1;
    return ctx->ops.make_directory(ctx->opaque, path);
}

static int process_in_memory_cgroup(struct cleaner_context *ctx, long pid, int *in_root) {
    char file[64], info[2048], *save = NULL;
    snprintf(file, sizeof(file), "/proc/%ld/cgroup", pid);
    if (read_text(ctx, file, info, sizeof(info)) != 0) return -1;
    *in_root = 0;
    for (char *line = strtok_r(info, "\n", &save); line != NULL; line = strtok_r(NULL, "\n", &save)) {
        char *first = strchr(line, ':');
        char *second = first == NULL ? NULL : strchr(first + 1, ':');
        if (first == NULL || second == NULL) continue;
        int has_memory = 0;
        for (char *controller = first + 1; controller < second;) {
            char *end = strchr(controller, ',');
            size_t length = end == NULL || end > second ? (size_t)(second - controller) : (size_t)(end - controller);
            if (length == 6 && memcmp(controller, "memory", 6) == 0) has_memory = 1;
            controller += length + (end == NULL || end > second ? 0 : 1);
        }
        if (!has_memory) continue;
        *in_root = second[1] == '\0' || (second[1] == '/' && second[2] == '\0');
        return 0;
    }
    return -1;
}

static int place_lru_processes(struct cleaner_context *ctx, const char *memcg_path) {
    static const char *const lru_argv[] = {"dumpsys", "activity", "lru", NULL};
    char output[MEMINFO_SIZE * 4];
    if (ctx->ops.run_capture == NULL || ctx->ops.run_capture(ctx->opaque, lru_argv, output, sizeof(output), 3000) != 0) return -1;
    char *save_line = NULL;
    for (char *line = strtok_r(output, "\n", &save_line); line != NULL; line = strtok_r(NULL, "\n", &save_line)) {
        char *save_token = NULL;
        for (char *token = strtok_r(line, " \t\r", &save_token); token != NULL; token = strtok_r(NULL, " \t\r", &save_token)) {
            char *slash = strchr(token, '/');
            char *colon = strchr(token, ':');
            char pid_text[24], uid[64], path[512], group_file[640];
            if (slash == NULL || colon == NULL || colon <= token || slash <= colon) continue;
            size_t pid_length = (size_t)(colon - token);
            if (pid_length >= sizeof(pid_text)) continue;
            memcpy(pid_text, token, pid_length); pid_text[pid_length] = '\0';
            char *uid_start = slash + 1;
            size_t uid_length = strcspn(uid_start, "i");
            if (uid_length == 0 || uid_length >= sizeof(uid)) continue;
            memcpy(uid, uid_start, uid_length); uid[uid_length] = '\0';
            char *pid_end = NULL;
            long pid = strtol(pid_text, &pid_end, 10);
            if (pid_end == pid_text || *pid_end != '\0' || pid <= 0) continue;
            if (snprintf(path, sizeof(path), "%s/%s", memcg_path, uid[0] == 'u' ? "apps" : "system") >= (int)sizeof(path)) continue;
            int in_root = 0;
            if (process_in_memory_cgroup(ctx, pid, &in_root) != 0 || !in_root) continue;
            snprintf(group_file, sizeof(group_file), "%s/cgroup.procs", path);
            if (write_text(ctx, group_file, pid_text) != 0) return -1;
        }
    }
    return 0;
}

static int configure_memcg(struct cleaner_context *ctx, const char *memcg_path, struct cgroup_limit saved[CGROUP_SETTING_COUNT], size_t *saved_count) {
    static const char *const suffixes[] = {"", "/apps", "/system"};
    char swappiness[64], path[512];
    snprintf(path, sizeof(path), "%s/memory.swappiness", memcg_path);
    if (read_text(ctx, path, swappiness, sizeof(swappiness)) != 0) return -1;
    swappiness[strcspn(swappiness, "\r\n \t")] = '\0';
    *saved_count = 0;
    for (size_t i = 1; i < sizeof(suffixes) / sizeof(suffixes[0]); i++) {
        snprintf(path, sizeof(path), "%s%s", memcg_path, suffixes[i]);
        if (mkdir_if_missing(ctx, path) != 0) return -1;
        snprintf(path, sizeof(path), "%s%s/memory.swappiness", memcg_path, suffixes[i]);
        if (save_cgroup_limit(ctx, &saved[(*saved_count)], path) != 0) return -1;
        (*saved_count)++;
        if (write_text(ctx, path, swappiness) != 0) return -1;
    }
    for (size_t i = 0; i < sizeof(suffixes) / sizeof(suffixes[0]); i++) {
        static const char *const settings[] = {"memory.use_hierarchy", "memory.oom_control", "memory.move_charge_at_immigrate"};
        for (size_t j = 0; j < sizeof(settings) / sizeof(settings[0]); j++) {
            snprintf(path, sizeof(path), "%s%s/%s", memcg_path, suffixes[i], settings[j]);
            if (path_exists(ctx, path)) {
                if (save_cgroup_limit(ctx, &saved[(*saved_count)], path) != 0) return -1;
                (*saved_count)++;
                if (write_text(ctx, path, "1") != 0) return -1;
            }
        }
    }
    return place_lru_processes(ctx, memcg_path);
}

static int set_memcg_limits(struct cleaner_context *ctx, const char *base, unsigned long long target, unsigned long long recycle, int level) {
    static const char *const names[] = {"scene_idle", "apps", "scene_active", "system"};
    struct cgroup_limit saved[CGROUP_COUNT] = {0};
    size_t saved_count = 0;
    int status = 0;
    for (size_t i = 0; i < sizeof(names) / sizeof(names[0]); i++) {
        char group[768], file[800], usage_text[64], swap_text[64], desired[64];
        unsigned long long usage, limit_kb;
        int result;
        if (snprintf(group, sizeof(group), "%s/%s", base, names[i]) >= (int)sizeof(group)) { status = 1; break; }
        bool idle_group = strcmp(names[i], "scene_idle") == 0;
        snprintf(file, sizeof(file), "%s/%s", group, idle_group ? "memory.soft_limit_in_bytes" : "memory.limit_in_bytes");
        result = save_cgroup_limit(ctx, &saved[saved_count], file);
        if (result == 1) continue;
        if (result != 0) { status = 1; break; }
        size_t saved_index = saved_count++;
        if (idle_group) {
            snprintf(desired, sizeof(desired), "%s", saved[saved_index].original);
            if (strcmp(desired, "9223372036854771712") == 0) snprintf(desired, sizeof(desired), "384M");
        } else {
            snprintf(file, sizeof(file), "%s/memory.usage_in_bytes", group);
            if (read_text(ctx, file, usage_text, sizeof(usage_text)) != 0) { status = 1; break; }
            usage = strtoull(usage_text, NULL, 10);
            if (strcmp(names[i], "apps") == 0) {
                limit_kb = usage / 1000ULL;
                limit_kb = limit_kb > target ? limit_kb - target : 393216ULL;
            } else {
                snprintf(file, sizeof(file), "%s/memory.stat", group);
                (void)read_text(ctx, file, swap_text, sizeof(swap_text));
                limit_kb = usage / 2000ULL;
            }
            if (limit_kb < 393216ULL) limit_kb = 393216ULL;
            snprintf(desired, sizeof(desired), "%lluK", limit_kb);
        }
        if (write_text(ctx, saved[saved_index].path, desired) != 0) { status = 1; break; }
    }
    if (status != 0) (void)restore_cgroup_limits(ctx, saved, saved_count);
    else {
        struct memory_info info;
        unsigned long long timeout = recycle / 1024ULL / (level == 0 ? 120ULL : 60ULL) + 2ULL;
        unsigned long long maximum = level == 0 ? 6ULL : 30ULL;
        if (timeout > maximum) timeout = maximum;
        for (unsigned long long tick = 0; tick < timeout; tick++) {
            if (ctx->ops.sleep_ms == NULL || ctx->ops.sleep_ms(ctx->opaque, 1000) != 0) { status = 1; break; }
            if (read_memory_info(ctx, &info) != 0) { status = 1; break; }
            if (info.free_kb >= target) break;
            if (info.swap_free_kb < 100ULL) break;
        }
        if (restore_cgroup_limits(ctx, saved, saved_count) != 0) status = 1;
    }
    return status;
}

static int reclaim_with_tunable(struct cleaner_context *ctx, const char *path, unsigned long long target, unsigned long long recycling, int level) {
    char original[64];
    unsigned long long timeout;
    unsigned long long duration_limit = level == 0 ? 6ULL : 30ULL;
    int status = 0;
    if (read_text(ctx, path, original, sizeof(original)) != 0) return 1;
    original[strcspn(original, "\r\n \t")] = '\0';
    if (write_number(ctx, path, target) != 0) status = 1;
    timeout = recycling / 1024ULL / (level == 0 ? 120ULL : 60ULL) + 2ULL;
    if (timeout > duration_limit) timeout = duration_limit;
    for (unsigned long long tick = 0; status == 0 && tick < timeout; tick++) {
        struct memory_info info;
        if (ctx->ops.sleep_ms == NULL || ctx->ops.sleep_ms(ctx->opaque, 1000) != 0) { status = 1; break; }
        if (read_memory_info(ctx, &info) != 0) { status = 1; break; }
        if (target <= info.free_kb || target - info.free_kb < 100ULL || info.swap_free_kb < 100ULL) break;
    }
    if (write_text(ctx, path, original) != 0) status = 1;
    return status;
}

int cleaner_run_compact(struct cleaner_context *ctx, int level) {
    struct memory_info info;
    char modify_path[256], memcg_path[256];
    bool friendly, writeback_completed;
    unsigned long long target, recycle, swap_required;
    int selected, status = 0;
    if (ctx == NULL || level < 0 || level > 3) return 2;
    if (level != 0 && write_text(ctx, "/proc/sys/vm/drop_caches", "3") != 0) return 1;
    selected = read_reclaim_path(ctx, modify_path, sizeof(modify_path), &friendly, memcg_path, sizeof(memcg_path));
    if (selected < 0) return 1;
    if (read_memory_info(ctx, &info) != 0) return 1;
    target = cleaner_reclaim_target_kb(info.total_kb, friendly, level);
    if (info.free_kb > target) return compact_memory(ctx) == 0 ? 0 : 1;
    if (try_zram_writeback(ctx, target, &writeback_completed) != 0) status = 1;
    if (writeback_completed) {
        if (compact_memory(ctx) != 0) status = 1;
        return status;
    }
    recycle = target > info.free_kb ? target - info.free_kb : 0;
    swap_required = (recycle / 100ULL) * 130ULL;
    if (info.swap_free_kb < swap_required) {
        if (level == 0) { (void)compact_memory(ctx); return 5; }
        recycle = (info.swap_free_kb / 100ULL) * 50ULL;
    }
    if (recycle == 0) { (void)compact_memory(ctx); return 1; }
    target = info.free_kb + recycle;
    if (selected == 1) {
        struct cgroup_limit settings[CGROUP_SETTING_COUNT] = {0};
        size_t setting_count = 0;
        int configured = configure_memcg(ctx, memcg_path, settings, &setting_count);
        if (configured != 0) status = 1;
        else if (set_memcg_limits(ctx, memcg_path, target, recycle, level) != 0) status = 1;
        if (restore_cgroup_limits(ctx, settings, setting_count) != 0) status = 1;
    } else {
        if (reclaim_with_tunable(ctx, modify_path, target, recycle, level) != 0) status = 1;
    }
    if (compact_memory(ctx) != 0) status = 1;
    return status;
}

int cleaner_run_ram(struct cleaner_context *ctx, int level) {
    char original_swappiness[64];
    char lock_path[512];
    static const char *const swapoff_argv[] = {"swapoff", "/dev/block/zram0", NULL};
    int lock_handle = -1;
    int status = 0;
    if (ctx == NULL || level < 0 || level > 3) return 2;
    status = cleaner_lock_action(ctx, &lock_handle, lock_path, sizeof(lock_path));
    if (status != 0) return status;
    if (read_text(ctx, "/proc/sys/vm/swappiness", original_swappiness, sizeof(original_swappiness)) != 0) { status = 1; goto done; }
    original_swappiness[strcspn(original_swappiness, "\r\n \t")] = '\0';
    if (write_text(ctx, "/proc/sys/vm/swappiness", "1") != 0) {
        (void)write_text(ctx, "/proc/sys/vm/swappiness", original_swappiness);
        status = 1;
        goto done;
    }
    if (cleaner_stop_selected_apps_unlocked(ctx) != 0) status = 1;
    if (compact_memory(ctx) != 0) status = 1;
    if (write_text(ctx, "/proc/sys/vm/drop_caches", "3") != 0) status = 1;
    if (ctx->ops.sleep_ms != NULL && ctx->ops.sleep_ms(ctx->opaque, 5000) != 0) status = 1;
    if (ctx->ops.run_command == NULL) status = 1;
    else {
        int swapoff_result = ctx->ops.run_command(ctx->opaque, swapoff_argv, 500);
        if (swapoff_result != 0 && swapoff_result != 124) status = 1;
    }
    if (write_text(ctx, "/proc/sys/vm/swappiness", original_swappiness) != 0) status = 1;
    if (ctx->ops.sleep_ms != NULL && ctx->ops.sleep_ms(ctx->opaque, 5000) != 0) status = 1;
    if (cleaner_run_compact(ctx, level) != 0) status = 1;
done:
    cleaner_unlock_action(ctx, lock_path, lock_handle);
    return status;
}
