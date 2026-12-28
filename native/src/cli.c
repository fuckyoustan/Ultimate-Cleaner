#include "ultimate_cleaner.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

static int parse_level_value(const char *text, int *level) {
    char *end = NULL;
    long parsed;
    if (text == NULL || text[0] == '\0') return 1;
    for (const unsigned char *cursor = (const unsigned char *)text; *cursor != '\0'; cursor++)
        if (!isdigit(*cursor)) return 1;
    parsed = strtol(text, &end, 10);
    if (end == text || *end != '\0' || parsed < 0 || parsed > 3) return 1;
    *level = (int)parsed;
    return 0;
}

static int parse_level_arg(int argc, char **argv, int *level) {
    return argc == 4 && strcmp(argv[2], "--level") == 0 ? parse_level_value(argv[3], level) : 1;
}

static int dispatch(struct cleaner_context *ctx, const char *command, int level) {
    if (ctx->ops.dispatch_action != NULL) return ctx->ops.dispatch_action(ctx->opaque, command, level);
    if (strcmp(command, "ram") == 0) return cleaner_run_ram(ctx, level);
    if (strcmp(command, "clean-files") == 0) return cleaner_run_file_clean(ctx, level);
    if (strcmp(command, "compact") == 0) return cleaner_run_compact(ctx, level);
    if (strcmp(command, "stop-apps") == 0) return cleaner_run_stop_apps(ctx);
    return 2;
}

int cleaner_main(int argc, char **argv, struct cleaner_context *ctx) {
    int level;
    enum cleaner_target target;
    if (ctx == NULL || argc < 2 || argv == NULL) return 2;
    if (strcmp(argv[1], "ram") == 0)
        return parse_level_arg(argc, argv, &level) == 0 ? dispatch(ctx, "ram", level) : 2;
    if (strcmp(argv[1], "clean-files") == 0)
        return parse_level_arg(argc, argv, &level) == 0 ? dispatch(ctx, "clean-files", level) : 2;
    if (strcmp(argv[1], "compact") == 0)
        return parse_level_arg(argc, argv, &level) == 0 ? dispatch(ctx, "compact", level) : 2;
    if (strcmp(argv[1], "stop-apps") == 0)
        return argc == 2 ? dispatch(ctx, "stop-apps", -1) : 2;
    if (strcmp(argv[1], "get-level") == 0 || strcmp(argv[1], "set-level") == 0) {
        int set = strcmp(argv[1], "set-level") == 0;
        if ((!set && argc != 3) || (set && (argc != 5 || strcmp(argv[3], "--level") != 0))) return 2;
        if (strcmp(argv[2], "ram") == 0) target = CLEANER_TARGET_RAM;
        else if (strcmp(argv[2], "files") == 0) target = CLEANER_TARGET_FILES;
        else return 2;
        if (!set) {
            if (cleaner_get_level(ctx, target, &level) != 0) return 1;
            printf("%d\n", level);
            return 0;
        }
        if (parse_level_value(argv[4], &level) != 0) return 2;
        return cleaner_set_level(ctx, target, level) == 0 ? 0 : 1;
    }
    return 2;
}
