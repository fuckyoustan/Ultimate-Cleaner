#ifndef ULTIMATE_CLEANER_H
#define ULTIMATE_CLEANER_H

#include <stdbool.h>
#include <stddef.h>

enum cleaner_target { CLEANER_TARGET_RAM, CLEANER_TARGET_FILES };
enum cleaner_file_candidate_type { CLEANER_FILE_CLEAR_DIRECTORY, CLEANER_FILE_DELETE_FILE, CLEANER_FILE_DELETE_DIRECTORY };
typedef int (*cleaner_file_candidate_fn)(void *opaque, const char *path, enum cleaner_file_candidate_type type);

struct cleaner_ops {
    int (*read_file)(void *opaque, const char *path, char *out, size_t size);
    int (*write_file)(void *opaque, const char *path, const char *value);
    int (*run_command)(void *opaque, const char *const argv[], unsigned int timeout_ms);
    int (*run_capture)(void *opaque, const char *const argv[], char *out, size_t size, unsigned int timeout_ms);
    int (*sleep_ms)(void *opaque, unsigned int milliseconds);
    int (*path_exists)(void *opaque, const char *path);
    int (*path_is_directory)(void *opaque, const char *path);
    int (*resolve_path)(void *opaque, const char *path, char *out, size_t size);
    int (*acquire_lock)(void *opaque, const char *path, int *handle);
    void (*release_lock)(void *opaque, const char *path, int handle);
    int (*make_directory)(void *opaque, const char *path);
    int (*dispatch_action)(void *opaque, const char *command, int level);
};

struct cleaner_context {
    const char *module_path;
    const char *data_path;
    void *opaque;
    struct cleaner_ops ops;
};

int cleaner_main(int argc, char **argv, struct cleaner_context *ctx);
int cleaner_get_level(struct cleaner_context *ctx, enum cleaner_target target, int *level_out);
int cleaner_set_level(struct cleaner_context *ctx, enum cleaner_target target, int level);
int cleaner_run_stop_apps(struct cleaner_context *ctx);
int cleaner_stop_selected_apps(struct cleaner_context *ctx, bool reclaim_memory);
bool cleaner_valid_package_name(const char *package_name);
int cleaner_lock_action(struct cleaner_context *ctx, int *handle, char *path, size_t path_size);
void cleaner_unlock_action(struct cleaner_context *ctx, const char *path, int handle);
int cleaner_stop_selected_apps_unlocked(struct cleaner_context *ctx);
int cleaner_run_ram(struct cleaner_context *ctx, int level);
int cleaner_run_compact(struct cleaner_context *ctx, int level);
unsigned long long cleaner_reclaim_target_kb(unsigned long long total_kb, bool friendly, int level);
int cleaner_run_file_clean(struct cleaner_context *ctx, int level);
int cleaner_plan_file_clean(struct cleaner_context *ctx, int level, cleaner_file_candidate_fn callback, void *opaque);
void cleaner_init_platform(struct cleaner_context *ctx, const char *module_path, const char *data_path);

#endif
