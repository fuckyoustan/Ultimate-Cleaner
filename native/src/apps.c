#define _POSIX_C_SOURCE 200809L
#include "ultimate_cleaner.h"

#include <ctype.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define APP_OUTPUT_SIZE 131072
#define APP_LIST_LIMIT 1024
#define PACKAGE_SIZE 256

struct package_list {
    char names[APP_LIST_LIMIT][PACKAGE_SIZE];
    size_t count;
};

static const char *const protected_packages[] = {
    "android", "com.android.systemui", "com.android.phone"
};

bool cleaner_valid_package_name(const char *package_name) {
    size_t segment_length = 0;
    bool has_dot = false;
    if (package_name == NULL || package_name[0] == '\0' || strlen(package_name) >= PACKAGE_SIZE) return false;
    for (const unsigned char *cursor = (const unsigned char *)package_name; ; cursor++) {
        if (*cursor == '.' || *cursor == '\0') {
            if (segment_length == 0) return false;
            if (*cursor == '\0') break;
            has_dot = true;
            segment_length = 0;
            continue;
        }
        if (!(isalnum(*cursor) || *cursor == '_')) return false;
        segment_length++;
    }
    return has_dot;
}

static void list_add(struct package_list *list, const char *name) {
    if (!cleaner_valid_package_name(name) || list->count >= APP_LIST_LIMIT) return;
    for (size_t i = 0; i < list->count; i++) if (strcmp(list->names[i], name) == 0) return;
    snprintf(list->names[list->count++], PACKAGE_SIZE, "%s", name);
}

static bool list_contains(const struct package_list *list, const char *name) {
    for (size_t i = 0; i < list->count; i++) if (strcmp(list->names[i], name) == 0) return true;
    return false;
}

static int load_config_list(struct cleaner_context *ctx, const char *name, struct package_list *list) {
    char path[512], buffer[APP_OUTPUT_SIZE];
    int result;
    if (snprintf(path, sizeof(path), "%s/%s", ctx->module_path, name) >= (int)sizeof(path)) return -1;
    if (ctx->ops.read_file == NULL) return 0;
    result = ctx->ops.read_file(ctx->opaque, path, buffer, sizeof(buffer));
    if (result == 1) return 0;
    if (result != 0) return -1;
    char *cursor = buffer;
    while (*cursor != '\0') {
        while (*cursor == '\n' || *cursor == '\r' || *cursor == ' ' || *cursor == '\t') cursor++;
        char *start = cursor;
        while (*cursor != '\0' && *cursor != '\n' && *cursor != '\r' && *cursor != ' ' && *cursor != '\t') cursor++;
        if (*cursor != '\0') *cursor++ = '\0';
        if (start[0] != '\0') list_add(list, start);
    }
    return 0;
}

static int capture(struct cleaner_context *ctx, const char *const argv[], char *out, size_t size, unsigned int timeout) {
    if (ctx->ops.run_capture == NULL) return -1;
    return ctx->ops.run_capture(ctx->opaque, argv, out, size, timeout);
}

static void trim_line(char *line) {
    size_t length = strlen(line);
    while (length > 0 && (line[length - 1] == '\r' || line[length - 1] == '\n' || line[length - 1] == ' ' || line[length - 1] == '\t')) line[--length] = '\0';
}

static void parse_installed(const char *text, struct package_list *list) {
    char copy[APP_OUTPUT_SIZE];
    snprintf(copy, sizeof(copy), "%s", text);
    char *save = NULL;
    for (char *line = strtok_r(copy, "\n", &save); line != NULL; line = strtok_r(NULL, "\n", &save)) {
        trim_line(line);
        char *name = line;
        if (strncmp(name, "package:", 8) == 0) name += 8;
        list_add(list, name);
    }
}

static bool process_has_package(const char *processes, const char *package_name) {
    char copy[APP_OUTPUT_SIZE];
    snprintf(copy, sizeof(copy), "%s", processes);
    char *save_line = NULL;
    for (char *line = strtok_r(copy, "\n", &save_line); line != NULL; line = strtok_r(NULL, "\n", &save_line)) {
        char *save_token = NULL;
        for (char *token = strtok_r(line, " \t\r", &save_token); token != NULL; token = strtok_r(NULL, " \t\r", &save_token)) {
            size_t package_length = strlen(package_name);
            if (strcmp(token, package_name) == 0) return true;
            if (strncmp(token, package_name, package_length) == 0 && token[package_length] == ':') return true;
        }
    }
    return false;
}

static bool parse_top_package(const char *output, char *package, size_t size, const char *required_label) {
    char copy[APP_OUTPUT_SIZE];
    snprintf(copy, sizeof(copy), "%s", output);
    char *save_line = NULL;
    for (char *line = strtok_r(copy, "\n", &save_line); line != NULL; line = strtok_r(NULL, "\n", &save_line)) {
        if (required_label != NULL && strstr(line, required_label) == NULL) continue;
        char *save_token = NULL;
        for (char *token = strtok_r(line, " \t\r", &save_token); token != NULL; token = strtok_r(NULL, " \t\r", &save_token)) {
            char *slash = strchr(token, '/');
            if (slash == NULL || slash == token) continue;
            size_t length = (size_t)(slash - token);
            if (length >= size) continue;
            memcpy(package, token, length);
            package[length] = '\0';
            if (cleaner_valid_package_name(package)) return true;
        }
    }
    return false;
}

static bool is_builtin_protected(const char *name) {
    for (size_t i = 0; i < sizeof(protected_packages) / sizeof(protected_packages[0]); i++)
        if (strcmp(protected_packages[i], name) == 0) return true;
    return false;
}

static int run_package_command(struct cleaner_context *ctx, const char *const prefix[], const char *package) {
    const char *argv[6];
    size_t count = 0;
    while (prefix[count] != NULL && count < 4) { argv[count] = prefix[count]; count++; }
    argv[count++] = package;
    argv[count] = NULL;
    if (ctx->ops.run_command == NULL) return -1;
    return ctx->ops.run_command(ctx->opaque, argv, 3000);
}

static int stop_one_package(struct cleaner_context *ctx, const char *package, bool force_stop) {
    static const char *const force_stop_prefix[] = {"am", "force-stop", NULL};
    static const char *const killall_prefix[] = {"killall", "-9", NULL};
    static const char *const pkill_prefix[] = {"pkill", "-9", "-x", NULL};
    int result = 0;
    if (force_stop && run_package_command(ctx, force_stop_prefix, package) != 0) result = 1;
    if (run_package_command(ctx, killall_prefix, package) != 0) result = 1;
    if (run_package_command(ctx, pkill_prefix, package) != 0) result = 1;
    return result;
}

int cleaner_stop_selected_apps_unlocked(struct cleaner_context *ctx) {
    static const char *const pm_argv[] = {"pm", "list", "packages", "-e", "-3", NULL};
    static const char *const activity_argv[] = {"dumpsys", "activity", "activities", NULL};
    static const char *const window_argv[] = {"dumpsys", "window", NULL};
    static const char *const ps_argv[] = {"ps", "-A", NULL};
    char installed_text[APP_OUTPUT_SIZE], top_text[APP_OUTPUT_SIZE], process_text[APP_OUTPUT_SIZE], top_package[PACKAGE_SIZE] = {0};
    struct package_list user_apps = {0}, excluded = {0}, included = {0};
    int status = 0;

    if (capture(ctx, pm_argv, installed_text, sizeof(installed_text), 3000) != 0) return 1;
    if (capture(ctx, activity_argv, top_text, sizeof(top_text), 2000) != 0 || !parse_top_package(top_text, top_package, sizeof(top_package), "topResumedActivity")) {
        if (capture(ctx, window_argv, top_text, sizeof(top_text), 1000) != 0 || !parse_top_package(top_text, top_package, sizeof(top_package), "mCurrentFocus")) return 1;
    }
    if (capture(ctx, ps_argv, process_text, sizeof(process_text), 3000) != 0) return 1;
    if (load_config_list(ctx, "exclude_list.txt", &excluded) != 0 || load_config_list(ctx, "include_list.txt", &included) != 0) return 1;
    parse_installed(installed_text, &user_apps);
    list_add(&excluded, top_package);

    for (size_t i = 0; i < user_apps.count; i++) {
        const char *package = user_apps.names[i];
        if (is_builtin_protected(package) || list_contains(&excluded, package)) continue;
        if (!process_has_package(process_text, package)) continue;
        if (stop_one_package(ctx, package, true) != 0) status = 1;
    }

    for (size_t i = 0; i < included.count; i++) {
        const char *package = included.names[i];
        if (is_builtin_protected(package) || list_contains(&excluded, package)) continue;
        if (!process_has_package(process_text, package)) continue;
        if (stop_one_package(ctx, package, false) != 0) status = 1;
    }
    return status;
}

int cleaner_lock_action(struct cleaner_context *ctx, int *handle, char *path, size_t path_size) {
    if (ctx == NULL || ctx->data_path == NULL || handle == NULL || path == NULL || path_size == 0 ||
        snprintf(path, path_size, "%s/inazuma_cleaner.lock", ctx->data_path) >= (int)path_size || ctx->ops.acquire_lock == NULL) return 1;
    return ctx->ops.acquire_lock(ctx->opaque, path, handle);
}

void cleaner_unlock_action(struct cleaner_context *ctx, const char *path, int handle) {
    if (ctx != NULL && ctx->ops.release_lock != NULL) ctx->ops.release_lock(ctx->opaque, path, handle);
}

int cleaner_stop_selected_apps(struct cleaner_context *ctx, bool reclaim_memory) {
    char lock_path[512];
    int handle = -1;
    int result = cleaner_lock_action(ctx, &handle, lock_path, sizeof(lock_path));
    if (result != 0) return result;
    result = cleaner_stop_selected_apps_unlocked(ctx);
    if (reclaim_memory && cleaner_run_compact(ctx, 1) != 0) result = 1;
    cleaner_unlock_action(ctx, lock_path, handle);
    return result;
}

int cleaner_run_stop_apps(struct cleaner_context *ctx) {
    return cleaner_stop_selected_apps(ctx, true);
}
