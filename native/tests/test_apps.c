#include "ultimate_cleaner.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

#define MAX_COMMANDS 64
#define MAX_ARGS 8
#define MAX_TEXT 128

struct fake_state {
    char commands[MAX_COMMANDS][MAX_ARGS][MAX_TEXT];
    int command_count;
    int lock_busy;
    int lock_acquired;
    int lock_released;
    const char *exclude;
    const char *include;
    const char *ps;
    const char *installed;
    const char *top;
    int command_failure;
};

static int fake_read(void *opaque, const char *path, char *out, size_t size) {
    struct fake_state *state = opaque;
    const char *value = NULL;
    if (strstr(path, "exclude_list.txt") != NULL) value = state->exclude;
    if (strstr(path, "include_list.txt") != NULL) value = state->include;
    if (value == NULL) return 1;
    snprintf(out, size, "%s", value);
    return 0;
}

static int fake_capture(void *opaque, const char *const argv[], char *out, size_t size, unsigned int timeout_ms) {
    struct fake_state *state = opaque;
    (void)timeout_ms;
    if (strcmp(argv[0], "pm") == 0) snprintf(out, size, "%s", state->installed);
    else if (strcmp(argv[0], "dumpsys") == 0 && strcmp(argv[1], "activity") == 0) snprintf(out, size, "%s", state->top);
    else if (strcmp(argv[0], "dumpsys") == 0) snprintf(out, size, "mCurrentFocus=%s", state->top);
    else if (strcmp(argv[0], "ps") == 0) snprintf(out, size, "%s", state->ps);
    else return 1;
    return 0;
}

static int fake_command(void *opaque, const char *const argv[], unsigned int timeout_ms) {
    struct fake_state *state = opaque;
    int index = state->command_count++;
    (void)timeout_ms;
    assert(index < MAX_COMMANDS);
    for (int i = 0; argv[i] != NULL && i < MAX_ARGS - 1; i++) snprintf(state->commands[index][i], MAX_TEXT, "%s", argv[i]);
    return state->command_failure;
}

static int fake_acquire(void *opaque, const char *path, int *handle) {
    struct fake_state *state = opaque;
    (void)path;
    if (state->lock_busy) return 75;
    state->lock_acquired++;
    *handle = 7;
    return 0;
}

static void fake_release(void *opaque, const char *path, int handle) {
    struct fake_state *state = opaque;
    (void)path;
    assert(handle == 7);
    state->lock_released++;
}

static struct cleaner_context context_for(struct fake_state *state) {
    struct cleaner_context ctx = {0};
    ctx.module_path = "/module";
    ctx.data_path = "/tmp";
    ctx.opaque = state;
    ctx.ops.read_file = fake_read;
    ctx.ops.run_capture = fake_capture;
    ctx.ops.run_command = fake_command;
    ctx.ops.acquire_lock = fake_acquire;
    ctx.ops.release_lock = fake_release;
    return ctx;
}

static int command_has_package(const struct fake_state *state, const char *package_name) {
    for (int i = 0; i < state->command_count; i++)
        for (int j = 0; j < MAX_ARGS; j++)
            if (strcmp(state->commands[i][j], package_name) == 0) return 1;
    return 0;
}

int main(void) {
    struct fake_state state = {
        .exclude = "com.safe.app\n",
        .include = "com.include.app\ncom.safe.app\ncom.launcher\ninvalid\ncom.bad;touch\n",
        .ps = "USER PID NAME\nuser 1 com.good.app\nuser 2 com.include.app:worker\nuser 3 com.safe.app\nuser 4 com.notrunning.app.extra\n",
        .installed = "package:com.good.app\npackage:com.safe.app\npackage:com.notrunning.app\npackage:android\npackage:com.android.systemui\npackage:com.android.phone\npackage:broken\npackage:com.launcher\n",
        .top = "topResumedActivity=ActivityRecord{abc u0 com.launcher/.Home t1}"
    };
    struct cleaner_context ctx = context_for(&state);

    assert(cleaner_valid_package_name("com.example.app"));
    assert(cleaner_valid_package_name("org.example_1.app2"));
    assert(!cleaner_valid_package_name("broken"));
    assert(!cleaner_valid_package_name("com..broken"));
    assert(!cleaner_valid_package_name("com.bad;touch"));
    assert(!cleaner_valid_package_name("com.example/Activity"));
    assert(!cleaner_valid_package_name(""));

    assert(cleaner_stop_selected_apps(&ctx, false) == 0);
    assert(state.lock_acquired == 1 && state.lock_released == 1);
    assert(command_has_package(&state, "com.good.app"));
    assert(command_has_package(&state, "com.include.app"));
    assert(!command_has_package(&state, "com.safe.app"));
    assert(!command_has_package(&state, "com.launcher"));
    assert(!command_has_package(&state, "com.notrunning.app"));
    assert(!command_has_package(&state, "com.android.systemui"));
    for (int i = 0; i < state.command_count; i++) {
        assert(strcmp(state.commands[i][0], "am") == 0 || strcmp(state.commands[i][0], "killall") == 0 || strcmp(state.commands[i][0], "pkill") == 0);
    }

    memset(&state, 0, sizeof(state));
    state.lock_busy = 1;
    ctx = context_for(&state);
    assert(cleaner_run_stop_apps(&ctx) == 75);
    assert(state.command_count == 0 && state.lock_released == 0);

    memset(&state, 0, sizeof(state));
    state.command_failure = 1;
    state.installed = "package:com.good.app\n";
    state.ps = "com.good.app\n";
    state.top = "topResumedActivity=ActivityRecord{abc u0 com.launcher/.Home t1}";
    ctx = context_for(&state);
    assert(cleaner_stop_selected_apps(&ctx, false) != 0);
    assert(state.lock_released == 1);

    puts("App protection tests passed");
    return 0;
}
