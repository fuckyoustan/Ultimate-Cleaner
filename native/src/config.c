#include "ultimate_cleaner.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>

static int level_path(struct cleaner_context *ctx, enum cleaner_target target, char *path, size_t size) {
    int length;
    if (ctx == NULL || ctx->module_path == NULL || path == NULL || size == 0) return 1;
    if (target == CLEANER_TARGET_RAM)
        length = snprintf(path, size, "%s/ram_level.conf", ctx->module_path);
    else if (target == CLEANER_TARGET_FILES)
        length = snprintf(path, size, "%s/file_cleaner.conf", ctx->module_path);
    else
        return 1;
    return length < 0 || (size_t)length >= size;
}

static int parse_level(const char *text, int *level_out) {
    char *end = NULL;
    long value;
    if (text == NULL || level_out == NULL || text[0] == '\0') return 1;
    for (const unsigned char *cursor = (const unsigned char *)text; *cursor != '\0' && *cursor != '\n' && *cursor != '\r'; cursor++)
        if (!isdigit(*cursor) && *cursor != ' ' && *cursor != '\t') return 1;
    value = strtol(text, &end, 10);
    while (end != NULL && (*end == '\n' || *end == '\r' || *end == ' ' || *end == '\t')) end++;
    if (end == text || end == NULL || *end != '\0' || value < 0 || value > 3) return 1;
    *level_out = (int)value;
    return 0;
}

int cleaner_get_level(struct cleaner_context *ctx, enum cleaner_target target, int *level_out) {
    char value[32] = {0};
    char path[512];
    int read_result;
    if (level_path(ctx, target, path, sizeof(path)) != 0 || level_out == NULL) return 1;
    if (ctx->ops.read_file == NULL) {
        *level_out = 0;
        return 0;
    }
    read_result = ctx->ops.read_file(ctx->opaque, path, value, sizeof(value));
    if (read_result == 1) {
        *level_out = 0;
        return 0;
    }
    if (read_result != 0) return 1;
    if (parse_level(value, level_out) != 0) {
        return 1;
    }
    return 0;
}

int cleaner_set_level(struct cleaner_context *ctx, enum cleaner_target target, int level) {
    char value[4];
    char path[512];
    if (level_path(ctx, target, path, sizeof(path)) != 0 || level < 0 || level > 3 || ctx->ops.write_file == NULL) return 1;
    snprintf(value, sizeof(value), "%d", level);
    return ctx->ops.write_file(ctx->opaque, path, value);
}
