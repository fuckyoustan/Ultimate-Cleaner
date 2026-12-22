#include "ultimate_cleaner.h"

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct fake_state {
    char ram_level[32];
    char files_level[32];
    int reads;
    int writes;
    int actions;
};

static int fake_read(void *opaque, const char *path, char *out, size_t size) {
    struct fake_state *state = opaque;
    const char *value = strstr(path, "ram_level.conf") ? state->ram_level : state->files_level;
    state->reads++;
    if (value[0] == '\0') return 1;
    snprintf(out, size, "%s", value);
    return 0;
}

static int fake_write(void *opaque, const char *path, const char *value) {
    struct fake_state *state = opaque;
    state->writes++;
    snprintf(strstr(path, "ram_level.conf") ? state->ram_level : state->files_level, 32, "%s", value);
    return 0;
}

static int fake_dispatch(void *opaque, const char *command, int level) {
    struct fake_state *state = opaque;
    assert(strcmp(command, "ram") == 0 || strcmp(command, "clean-files") == 0 || strcmp(command, "compact") == 0 || strcmp(command, "stop-apps") == 0);
    assert(level >= -1 && level <= 3);
    state->actions++;
    return 0;
}

static struct cleaner_context make_context(struct fake_state *state) {
    struct cleaner_context ctx = {0};
    ctx.module_path = "/module";
    ctx.data_path = "/data";
    ctx.opaque = state;
    ctx.ops.read_file = fake_read;
    ctx.ops.write_file = fake_write;
    ctx.ops.dispatch_action = fake_dispatch;
    return ctx;
}

static int invoke(struct cleaner_context *ctx, int count, const char **args) {
    return cleaner_main(count, (char **)args, ctx);
}

int main(void) {
    struct fake_state state = {0};
    struct cleaner_context ctx = make_context(&state);
    int level = -1;

    assert(cleaner_get_level(&ctx, CLEANER_TARGET_RAM, &level) == 0);
    assert(level == 0);
    assert(cleaner_get_level(&ctx, CLEANER_TARGET_FILES, &level) == 0);
    assert(level == 0);

    const char *set_ram[] = {"ultimate-cleaner", "set-level", "ram", "--level", "3"};
    assert(invoke(&ctx, 5, set_ram) == 0);
    assert(state.writes == 1);
    assert(cleaner_get_level(&ctx, CLEANER_TARGET_RAM, &level) == 0 && level == 3);

    const char *set_files[] = {"ultimate-cleaner", "set-level", "files", "--level", "2"};
    assert(invoke(&ctx, 5, set_files) == 0);
    assert(cleaner_get_level(&ctx, CLEANER_TARGET_FILES, &level) == 0 && level == 2);

    snprintf(state.files_level, sizeof(state.files_level), "99");
    assert(cleaner_get_level(&ctx, CLEANER_TARGET_FILES, &level) != 0);

    const char *ram[] = {"ultimate-cleaner", "ram", "--level", "1"};
    const char *files[] = {"ultimate-cleaner", "clean-files", "--level", "3"};
    assert(invoke(&ctx, 4, ram) == 0);
    assert(invoke(&ctx, 4, files) == 0);
    assert(state.actions == 2);

    const char *get_ram[] = {"ultimate-cleaner", "get-level", "ram"};
    assert(invoke(&ctx, 3, get_ram) == 0);

    const char *bad_level[] = {"ultimate-cleaner", "ram", "--level", "4"};
    assert(invoke(&ctx, 4, bad_level) != 0);
    const char *bad_files[] = {"ultimate-cleaner", "clean-files", "--level", "-1"};
    assert(invoke(&ctx, 4, bad_files) != 0);
    const char *bad_target[] = {"ultimate-cleaner", "set-level", "apps", "--level", "1"};
    assert(invoke(&ctx, 5, bad_target) != 0);
    const char *missing[] = {"ultimate-cleaner", "ram"};
    assert(invoke(&ctx, 2, missing) != 0);
    const char *unknown[] = {"ultimate-cleaner", "rm-all"};
    assert(invoke(&ctx, 2, unknown) != 0);
    assert(state.actions == 2);

    puts("CLI/config tests passed");
    return 0;
}
