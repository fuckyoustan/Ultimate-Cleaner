#define _POSIX_C_SOURCE 200809L
#include "ultimate_cleaner.h"

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define LOGICAL_PATH_SIZE 512
#define MAX_WALK_DEPTH 64

struct planner {
    struct cleaner_context *ctx;
    cleaner_file_candidate_fn callback;
    void *opaque;
};

static const char *const extreme_directories[] = {
    "/data/resource-cache", "/data/system/package_cache", "/data/system/cache",
    "/data/vendor/cache", "/data/misc/cache", "/data/dalvik-cache", "/data/anr",
    "/data/misc/bootstat", "/data/misc/boottrace", "/data/misc/dropbox", "/data/misc/tombstones", "/data/misc/trace",
    "/data/system/bootstat", "/data/system/boottrace", "/data/system/dropbox", "/data/system/tombstones", "/data/system/trace",
    "/data/vendor/bootstat", "/data/vendor/boottrace", "/data/vendor/dropbox", "/data/vendor/tombstones", "/data/vendor/trace",
    "/data/tombstones", "/data/vendor/charge_logger", "/data/vendor/wlan_logs",
    "/data/log_other_mode", "/data/logger", "/data/mlog"
};

static const char *const thermal_files[] = {
    "/data/vendor/thermal/last_thermal.dump", "/data/vendor/thermal/thermal.dump",
    "/data/vendor/thermal/thermal_history.dump", "/data/vendor/thermal/thermal_history_last.dump"
};

static int resolve(struct cleaner_context *ctx, const char *logical, char *physical, size_t size) {
    if (logical == NULL || logical[0] != '/' || ctx->ops.resolve_path == NULL) return -1;
    return ctx->ops.resolve_path(ctx->opaque, logical, physical, size);
}

static int open_absolute_directory(const char *path) {
    char copy[LOGICAL_PATH_SIZE];
    char *save = NULL;
    int current;
    if (path == NULL || path[0] != '/' || strlen(path) >= sizeof(copy)) return -1;
    snprintf(copy, sizeof(copy), "%s", path);
    current = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (current < 0) return -1;
    for (char *component = strtok_r(copy, "/", &save); component != NULL; component = strtok_r(NULL, "/", &save)) {
        int next = openat(current, component, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        close(current);
        if (next < 0) return -1;
        current = next;
    }
    return current;
}

static int open_logical_directory(struct cleaner_context *ctx, const char *logical) {
    char physical[LOGICAL_PATH_SIZE];
    if (resolve(ctx, logical, physical, sizeof(physical)) != 0) return -1;
    return open_absolute_directory(physical);
}

static int emit_candidate(struct planner *planner, const char *logical, enum cleaner_file_candidate_type type) {
    int parent = -1;
    char physical[LOGICAL_PATH_SIZE], parent_path[LOGICAL_PATH_SIZE], *leaf;
    struct stat info;
    if (planner->callback == NULL || strlen(logical) >= sizeof(physical) || resolve(planner->ctx, logical, physical, sizeof(physical)) != 0) return -1;
    if (type == CLEANER_FILE_CLEAR_DIRECTORY) {
        int fd = open_absolute_directory(physical);
        if (fd < 0) return errno == ENOENT || errno == ENOTDIR || errno == ELOOP ? 0 : -1;
        close(fd);
        return planner->callback(planner->opaque, logical, type);
    }
    snprintf(parent_path, sizeof(parent_path), "%s", physical);
    leaf = strrchr(parent_path, '/');
    if (leaf == NULL || leaf[1] == '\0') return 0;
    *leaf++ = '\0';
    parent = open_absolute_directory(parent_path[0] == '\0' ? "/" : parent_path);
    if (parent < 0) return 0;
    if (fstatat(parent, leaf, &info, AT_SYMLINK_NOFOLLOW) != 0) { close(parent); return 0; }
    if (type == CLEANER_FILE_DELETE_FILE && !S_ISREG(info.st_mode)) { close(parent); return 0; }
    if (type == CLEANER_FILE_DELETE_DIRECTORY && !S_ISDIR(info.st_mode)) { close(parent); return 0; }
    close(parent);
    return planner->callback(planner->opaque, logical, type);
}

static int join_path(char *out, size_t size, const char *base, const char *name, const char *leaf) {
    int result;
    if (leaf == NULL) result = snprintf(out, size, "%s/%s", base, name);
    else result = snprintf(out, size, "%s/%s/%s", base, name, leaf);
    return result < 0 || (size_t)result >= size ? -1 : 0;
}

static int scan_package_root(struct planner *planner, const char *base, const char *leaf) {
    int fd = open_logical_directory(planner->ctx, base);
    DIR *directory;
    struct dirent *entry;
    int result = 0;
    if (fd < 0) return 0;
    directory = fdopendir(fd);
    if (directory == NULL) { close(fd); return -1; }
    while ((entry = readdir(directory)) != NULL) {
        char package_path[LOGICAL_PATH_SIZE], candidate[LOGICAL_PATH_SIZE];
        struct stat info;
        if (strcmp(entry->d_name, ".") == 0 || strcmp(entry->d_name, "..") == 0) continue;
        if (fstatat(dirfd(directory), entry->d_name, &info, AT_SYMLINK_NOFOLLOW) != 0 || !S_ISDIR(info.st_mode)) continue;
        if (join_path(package_path, sizeof(package_path), base, entry->d_name, NULL) != 0 ||
            join_path(candidate, sizeof(candidate), package_path, leaf, NULL) != 0) continue;
        if (emit_candidate(planner, candidate, CLEANER_FILE_CLEAR_DIRECTORY) != 0) { result = -1; break; }
    }
    closedir(directory);
    return result;
}

static int scan_user_roots(struct planner *planner, const char *root) {
    int fd = open_logical_directory(planner->ctx, root);
    DIR *directory;
    struct dirent *entry;
    int result = 0;
    if (fd < 0) return 0;
    directory = fdopendir(fd);
    if (directory == NULL) { close(fd); return -1; }
    while ((entry = readdir(directory)) != NULL) {
        char user_path[LOGICAL_PATH_SIZE];
        struct stat info;
        if (strcmp(entry->d_name, ".") == 0 || strcmp(entry->d_name, "..") == 0 || strcmp(entry->d_name, "0") == 0) continue;
        if (fstatat(dirfd(directory), entry->d_name, &info, AT_SYMLINK_NOFOLLOW) != 0 || !S_ISDIR(info.st_mode)) continue;
        if (join_path(user_path, sizeof(user_path), root, entry->d_name, NULL) != 0 || scan_package_root(planner, user_path, "cache") != 0) { result = -1; break; }
    }
    closedir(directory);
    return result;
}

static int is_thumbnail_name(const char *name) {
    size_t length = strlen(name);
    static const char suffix[] = ".thumbnails";
    return length >= sizeof(suffix) - 1 && strcmp(name + length - (sizeof(suffix) - 1), suffix) == 0;
}

static int scan_shared_storage(struct planner *planner, int directory_fd, const char *logical, unsigned int depth) {
    DIR *directory;
    struct dirent *entry;
    int result = 0;
    if (depth >= MAX_WALK_DEPTH) return 0;
    directory = fdopendir(dup(directory_fd));
    if (directory == NULL) return -1;
    while ((entry = readdir(directory)) != NULL) {
        char child[LOGICAL_PATH_SIZE];
        struct stat info;
        int child_fd;
        if (strcmp(entry->d_name, ".") == 0 || strcmp(entry->d_name, "..") == 0) continue;
        if (join_path(child, sizeof(child), logical, entry->d_name, NULL) != 0) continue;
        if (fstatat(dirfd(directory), entry->d_name, &info, AT_SYMLINK_NOFOLLOW) != 0) continue;
        if (S_ISREG(info.st_mode) && (strcmp(entry->d_name, ".nomedia") == 0 || is_thumbnail_name(entry->d_name))) {
            if (emit_candidate(planner, child, CLEANER_FILE_DELETE_FILE) != 0) { result = -1; break; }
            continue;
        }
        if (!S_ISDIR(info.st_mode)) continue;
        if (strcmp(entry->d_name, ".thumbnails") == 0 || is_thumbnail_name(entry->d_name)) {
            if (emit_candidate(planner, child, CLEANER_FILE_DELETE_DIRECTORY) != 0) { result = -1; break; }
            continue;
        }
        child_fd = openat(dirfd(directory), entry->d_name, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        if (child_fd < 0) continue;
        if (scan_shared_storage(planner, child_fd, child, depth + 1) != 0) result = -1;
        close(child_fd);
        if (result != 0) break;
    }
    closedir(directory);
    return result;
}

int cleaner_plan_file_clean(struct cleaner_context *ctx, int level, cleaner_file_candidate_fn callback, void *opaque) {
    static const char *const base_roots[] = {"/data/user/0", "/data/user_de/0", "/data/data"};
    static const char *const cache_leaves[] = {"cache", "code_cache"};
    struct planner planner = {ctx, callback, opaque};
    if (ctx == NULL || callback == NULL || level < 0 || level > 3) return 2;
    for (size_t i = 0; i < sizeof(base_roots) / sizeof(base_roots[0]); i++) {
        if (scan_package_root(&planner, base_roots[i], cache_leaves[0]) != 0) return 1;
        if (level >= 1 && scan_package_root(&planner, base_roots[i], cache_leaves[1]) != 0) return 1;
    }
    if (level >= 2) {
        if (scan_user_roots(&planner, "/data/user") != 0 || scan_user_roots(&planner, "/data/user_de") != 0) return 1;
    }
    if (level >= 3) {
        for (size_t i = 0; i < sizeof(extreme_directories) / sizeof(extreme_directories[0]); i++)
            if (emit_candidate(&planner, extreme_directories[i], CLEANER_FILE_CLEAR_DIRECTORY) != 0) return 1;
        for (size_t i = 0; i < sizeof(thermal_files) / sizeof(thermal_files[0]); i++)
            if (emit_candidate(&planner, thermal_files[i], CLEANER_FILE_DELETE_FILE) != 0) return 1;
        int root = open_logical_directory(ctx, "/storage/emulated/0");
        if (root >= 0) {
            int result = scan_shared_storage(&planner, root, "/storage/emulated/0", 0);
            close(root);
            if (result != 0) return 1;
        }
    }
    return 0;
}

static int clear_directory_fd(int directory_fd, unsigned int depth) {
    DIR *directory = fdopendir(dup(directory_fd));
    struct dirent *entry;
    int result = 0;
    if (directory == NULL || depth >= MAX_WALK_DEPTH) { if (directory != NULL) closedir(directory); return -1; }
    while ((entry = readdir(directory)) != NULL) {
        struct stat info;
        if (strcmp(entry->d_name, ".") == 0 || strcmp(entry->d_name, "..") == 0) continue;
        if (fstatat(dirfd(directory), entry->d_name, &info, AT_SYMLINK_NOFOLLOW) != 0) { result = -1; continue; }
        if (S_ISDIR(info.st_mode)) {
            int child = openat(dirfd(directory), entry->d_name, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
            if (child < 0) continue;
            if (clear_directory_fd(child, depth + 1) != 0) result = -1;
            close(child);
            if (unlinkat(dirfd(directory), entry->d_name, AT_REMOVEDIR) != 0) result = -1;
        } else if (!S_ISLNK(info.st_mode)) {
            if (unlinkat(dirfd(directory), entry->d_name, 0) != 0) result = -1;
        }
    }
    closedir(directory);
    return result;
}

static int delete_candidate(void *opaque, const char *logical, enum cleaner_file_candidate_type type) {
    struct cleaner_context *ctx = opaque;
    char physical[LOGICAL_PATH_SIZE], parent_path[LOGICAL_PATH_SIZE], *leaf;
    int parent, result = 0;
    struct stat info;
    if (resolve(ctx, logical, physical, sizeof(physical)) != 0) return -1;
    if (type == CLEANER_FILE_CLEAR_DIRECTORY) {
        int directory = open_absolute_directory(physical);
        if (directory < 0) return 0;
        result = clear_directory_fd(directory, 0);
        close(directory);
        return result;
    }
    snprintf(parent_path, sizeof(parent_path), "%s", physical);
    leaf = strrchr(parent_path, '/');
    if (leaf == NULL || leaf[1] == '\0') return -1;
    *leaf++ = '\0';
    parent = open_absolute_directory(parent_path[0] == '\0' ? "/" : parent_path);
    if (parent < 0) return 0;
    if (fstatat(parent, leaf, &info, AT_SYMLINK_NOFOLLOW) != 0) result = 0;
    else if (type == CLEANER_FILE_DELETE_FILE && S_ISREG(info.st_mode)) result = unlinkat(parent, leaf, 0);
    else if (type == CLEANER_FILE_DELETE_DIRECTORY && S_ISDIR(info.st_mode)) {
        int directory = openat(parent, leaf, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
        if (directory >= 0) {
            if (clear_directory_fd(directory, 0) != 0) result = -1;
            close(directory);
            if (result == 0 && unlinkat(parent, leaf, AT_REMOVEDIR) != 0) result = -1;
        }
    }
    close(parent);
    return result;
}

int cleaner_run_file_clean(struct cleaner_context *ctx, int level) {
    char lock_path[512];
    int handle = -1;
    int result;
    if (ctx == NULL || level < 0 || level > 3) return 2;
    result = cleaner_lock_action(ctx, &handle, lock_path, sizeof(lock_path));
    if (result != 0) return result;
    result = cleaner_plan_file_clean(ctx, level, delete_candidate, ctx);
    cleaner_unlock_action(ctx, lock_path, handle);
    return result;
}
