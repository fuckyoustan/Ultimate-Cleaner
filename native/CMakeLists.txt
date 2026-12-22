cmake_minimum_required(VERSION 3.16)
project(ultimate_cleaner C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

add_library(cleaner_core
    src/cli.c
    src/config.c
    src/platform.c
    src/apps.c
    src/memory.c
    src/file_cleaner.c
)
target_include_directories(cleaner_core PUBLIC include)
if(CMAKE_C_COMPILER_ID MATCHES "Clang|GNU")
    target_compile_options(cleaner_core PRIVATE -Wall -Wextra -Werror -pedantic)
endif()

add_executable(ultimate-cleaner src/main.c)
target_link_libraries(ultimate-cleaner PRIVATE cleaner_core)

include(CTest)
if(BUILD_TESTING)
    add_executable(test_cli tests/test_cli.c)
    target_link_libraries(test_cli PRIVATE cleaner_core)
    add_test(NAME cli_config COMMAND test_cli)
    add_executable(test_apps tests/test_apps.c)
    target_link_libraries(test_apps PRIVATE cleaner_core)
    add_test(NAME app_protection COMMAND test_apps)
    add_executable(test_memory tests/test_memory.c)
    target_link_libraries(test_memory PRIVATE cleaner_core)
    add_test(NAME memory_compaction COMMAND test_memory)
    add_executable(test_file_cleaner tests/test_file_cleaner.c)
    target_link_libraries(test_file_cleaner PRIVATE cleaner_core)
    add_test(NAME file_cleaner_safety COMMAND test_file_cleaner)
endif()
