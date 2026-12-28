#define _POSIX_C_SOURCE 200809L
#include "ultimate_cleaner.h"

#include <assert.h>
#include <dirent.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define MAX_CANDIDATES 512

struct candidate { char path[512]; enum cleaner_file_candidate_type type; };
struct test_state { char root[PATH_MAX]; struct candidate items[MAX_CANDIDATES]; size_t count; int lock_busy; int lock_held; };

static int resolve_path(void *opaque, const char *path, char *out, size_t size) {
    struct test_state *state = opaque;
    if (path[0] != '/' || snprintf(out, size, "%s%s", state->root, path) >= (int)size) return -1;
    return 0;
}

static int collect(void *opaque, const char *path, enum cleaner_file_candidate_type type) {
    struct test_state *state = opaque;
    assert(state->count < MAX_CANDIDATES);
    snprintf(state->items[state->count].path, sizeof(state->items[state->count].path), "%s", path);
    state->items[state->count++].type = type;
    return 0;
}

static int contains(const struct test_state *state, const char *path) {
    for (size_t i = 0; i < state->count; i++) if (strcmp(state->items[i].path, path) == 0) return 1;
    return 0;
}

static int contains_type(const struct test_state *state, const char *path, enum cleaner_file_candidate_type type) {
    for (size_t i = 0; i < state->count; i++)
        if (strcmp(state->items[i].path, path) == 0 && state->items[i].type == type) return 1;
    return 0;
}

static char *physical(struct test_state *state, const char *logical) {
    static char path[PATH_MAX];
    snprintf(path, sizeof(path), "%s%s", state->root, logical);
    return path;
}

static void make_dir(struct test_state *state, const char *logical) {
    char path[PATH_MAX];
    char *cursor;
    snprintf(path, sizeof(path), "%s%s", state->root, logical);
    for (cursor = path + strlen(state->root) + 1; ; cursor++) {
        if (*cursor != '/' && *cursor != '\0') continue;
        char saved = *cursor;
        *cursor = '\0';
        if (mkdir(path, 0700) != 0) { struct stat info; assert(stat(path, &info) == 0 && S_ISDIR(info.st_mode)); }
        *cursor = saved;
        if (saved == '\0') break;
    }
}

static void write_file(struct test_state *state, const char *logical, const char *value) {
    FILE *file;
    char path[PATH_MAX];
    snprintf(path, sizeof(path), "%s%s", state->root, logical);
    file = fopen(path, "wb");
    assert(file != NULL);
    assert(fputs(value, file) >= 0);
    assert(fclose(file) == 0);
}

static int exists(struct test_state *state, const char *logical) {
    struct stat info;
    return lstat(physical(state, logical), &info) == 0;
}

static void clear_candidates(struct test_state *state) { state->count = 0; }

static int acquire_lock(void *opaque, const char *path, int *handle) {
    struct test_state *state = opaque;
    assert(strstr(path, "inazuma_cleaner.lock") != NULL);
    if (state->lock_busy) return 75;
    state->lock_held = 1;
    *handle = 7;
    return 0;
}

static void release_lock(void *opaque, const char *path, int handle) {
    struct test_state *state = opaque;
    assert(strstr(path, "inazuma_cleaner.lock") != NULL && handle == 7);
    state->lock_held = 0;
}

int main(void) {
    struct test_state state = {0};
    struct cleaner_context ctx = {0};
    char template_path[] = "/tmp/ultimate-cleaner-test-XXXXXX";
    char outside[PATH_MAX];
    assert(mkdtemp(template_path) != NULL);
    snprintf(state.root, sizeof(state.root), "%s", template_path);
    ctx.opaque = &state;
    ctx.data_path = "/tmp";
    ctx.ops.resolve_path = resolve_path;
    ctx.ops.acquire_lock = acquire_lock;
    ctx.ops.release_lock = release_lock;

    make_dir(&state, "/data/user/0/com.test.app/cache");
    write_file(&state, "/data/user/0/com.test.app/cache/low.tmp", "low");
    make_dir(&state, "/data/user/0/com.test.app/code_cache");
    write_file(&state, "/data/user/0/com.test.app/code_cache/code.tmp", "code");
    make_dir(&state, "/data/data/com.legacy.app/cache");
    make_dir(&state, "/data/user/10/com.secondary.app/cache");
    make_dir(&state, "/data/user_de/10/com.secondary.app/cache");
    make_dir(&state, "/data/system/cache");
    write_file(&state, "/data/system/cache/system.tmp", "system");
    make_dir(&state, "/data/vendor/thermal");
    write_file(&state, "/data/vendor/thermal/thermal.dump", "dump");
    write_file(&state, "/data/vendor/thermal/thermal_history.dump", "dump");
    write_file(&state, "/data/vendor/thermal/config", "keep");
    make_dir(&state, "/storage/emulated/0/DCIM");
    write_file(&state, "/storage/emulated/0/DCIM/.nomedia", "");
    write_file(&state, "/storage/emulated/0/DCIM/preview.thumbnails", "preview");
    make_dir(&state, "/storage/emulated/0/DCIM/Camera");
    write_file(&state, "/storage/emulated/0/DCIM/Camera/.thumbnails", "preview");
    make_dir(&state, "/storage/emulated/0/DCIM/.thumbnails");
    write_file(&state, "/storage/emulated/0/DCIM/.thumbnails/cache", "preview");
    write_file(&state, "/storage/emulated/0/DCIM/ordinary.jpg", "image");
    make_dir(&state, "/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media");
    write_file(&state, "/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media/user.jpg", "keep");
    snprintf(outside, sizeof(outside), "%s/outside", state.root);
    assert(mkdir(outside, 0700) == 0);
    {
        char outside_nomedia[PATH_MAX], link_path[PATH_MAX];
        snprintf(outside_nomedia, sizeof(outside_nomedia), "%s/.nomedia", outside);
        snprintf(link_path, sizeof(link_path), "%s/storage/emulated/0/DCIM/linked", state.root);
        FILE *file = fopen(outside_nomedia, "wb"); assert(file != NULL); fclose(file);
        assert(symlink(outside, link_path) == 0);
    }

    assert(cleaner_plan_file_clean(&ctx, 0, collect, &state) == 0);
    assert(contains(&state, "/data/user/0/com.test.app/cache"));
    assert(contains(&state, "/data/data/com.legacy.app/cache"));
    assert(!contains(&state, "/data/user/0/com.test.app/code_cache"));
    assert(!contains(&state, "/data/user/10/com.secondary.app/cache"));

    clear_candidates(&state);
    assert(cleaner_plan_file_clean(&ctx, 1, collect, &state) == 0);
    assert(contains(&state, "/data/user/0/com.test.app/code_cache"));
    assert(!contains(&state, "/data/user/10/com.secondary.app/cache"));

    clear_candidates(&state);
    assert(cleaner_plan_file_clean(&ctx, 2, collect, &state) == 0);
    assert(contains(&state, "/data/user/10/com.secondary.app/cache"));
    assert(contains(&state, "/data/user_de/10/com.secondary.app/cache"));

    clear_candidates(&state);
    assert(cleaner_plan_file_clean(&ctx, 3, collect, &state) == 0);
    assert(contains(&state, "/data/system/cache"));
    assert(contains(&state, "/data/vendor/thermal/thermal.dump"));
    assert(contains(&state, "/data/vendor/thermal/thermal_history.dump"));
    assert(contains(&state, "/storage/emulated/0/DCIM/.nomedia"));
    assert(contains(&state, "/storage/emulated/0/DCIM/preview.thumbnails"));
    assert(contains(&state, "/storage/emulated/0/DCIM/.thumbnails"));
    assert(contains_type(&state, "/storage/emulated/0/DCIM/Camera/.thumbnails", CLEANER_FILE_DELETE_FILE));
    assert(contains_type(&state, "/storage/emulated/0/DCIM/.thumbnails", CLEANER_FILE_DELETE_DIRECTORY));
    assert(!contains(&state, "/data/vendor/thermal/config"));
    assert(!contains(&state, "/storage/emulated/0/DCIM/ordinary.jpg"));
    assert(!contains(&state, "/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media/user.jpg"));
    for (size_t i = 0; i < state.count; i++) {
        assert(strstr(state.items[i].path, "/sys/") == NULL);
        assert(strstr(state.items[i].path, "/dev/") == NULL);
        assert(strstr(state.items[i].path, "database") == NULL);
        assert(strstr(state.items[i].path, "backup") == NULL);
        assert(strstr(state.items[i].path, "preferences") == NULL);
    }

    assert(cleaner_run_file_clean(&ctx, 3) == 0);
    assert(!state.lock_held);
    assert(!exists(&state, "/data/user/0/com.test.app/cache/low.tmp"));
    assert(!exists(&state, "/data/system/cache/system.tmp"));
    assert(!exists(&state, "/data/vendor/thermal/thermal.dump"));
    assert(!exists(&state, "/data/vendor/thermal/thermal_history.dump"));
    assert(exists(&state, "/data/vendor/thermal/config"));
    assert(!exists(&state, "/storage/emulated/0/DCIM/.nomedia"));
    assert(!exists(&state, "/storage/emulated/0/DCIM/preview.thumbnails"));
    assert(!exists(&state, "/storage/emulated/0/DCIM/Camera/.thumbnails"));
    assert(!exists(&state, "/storage/emulated/0/DCIM/.thumbnails"));
    assert(exists(&state, "/storage/emulated/0/DCIM/ordinary.jpg"));
    assert(exists(&state, "/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media/user.jpg"));
    {
        char external_marker[PATH_MAX];
        snprintf(external_marker, sizeof(external_marker), "%s/outside/.nomedia", state.root);
        assert(access(external_marker, F_OK) == 0);
    }
    state.lock_busy = 1;
    assert(cleaner_run_file_clean(&ctx, 3) == 75);
    assert(!state.lock_held);
    puts("File cleaner allowlist tests passed");
    return 0;
}
