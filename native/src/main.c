#include "ultimate_cleaner.h"

#include <stdlib.h>

int main(int argc, char **argv) {
    const char *module_path = getenv("MODPATH");
    struct cleaner_context ctx = {0};
    if (module_path == NULL || module_path[0] == '\0') module_path = "/data/adb/modules/UltimateCleaner";
    cleaner_init_platform(&ctx, module_path, "/data/local/tmp");
    return cleaner_main(argc, argv, &ctx);
}
