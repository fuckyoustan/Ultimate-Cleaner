#define _POSIX_C_SOURCE 200809L
#include "ultimate_cleaner.h"

#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int platform_read(void *opaque, const char *path, char *out, size_t size) {
    int fd;
    ssize_t count, extra;
    (void)opaque;
    if (path == NULL || out == NULL || size == 0) return -1;
    fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return errno == ENOENT ? 1 : -1;
    count = read(fd, out, size - 1);
    if (count < 0) { close(fd); return -1; }
    if ((size_t)count == size - 1) {
        char byte;
        extra = read(fd, &byte, 1);
        if (extra != 0) { close(fd); return -1; }
    }
    out[count] = '\0';
    close(fd);
    return 0;
}

static int platform_write(void *opaque, const char *path, const char *value) {
    int fd;
    size_t length;
    ssize_t written;
    (void)opaque;
    if (path == NULL || value == NULL) return -1;
    fd = open(path, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0) return -1;
    length = strlen(value);
    while (length > 0) {
        written = write(fd, value, length);
        if (written < 0) { if (errno == EINTR) continue; close(fd); return -1; }
        value += written;
        length -= (size_t)written;
    }
    return close(fd) == 0 ? 0 : -1;
}

static int wait_for_child(pid_t child, unsigned int timeout_ms) {
    unsigned int elapsed = 0;
    int status = 0;
    for (;;) {
        pid_t result = waitpid(child, &status, WNOHANG);
        if (result == child) break;
        if (result < 0) {
            if (errno == EINTR) continue;
            return -1;
        }
        struct timespec delay = {0, 10000000L};
        if (elapsed >= timeout_ms) {
            (void)kill(-child, SIGTERM);
            (void)kill(child, SIGTERM);
            nanosleep(&(struct timespec){0, 100000000L}, NULL);
            if (waitpid(child, &status, WNOHANG) == 0) {
                (void)kill(-child, SIGKILL);
                (void)kill(child, SIGKILL);
            }
            while (waitpid(child, &status, 0) < 0) {
                if (errno != EINTR) return -1;
            }
            return 124;
        }
        nanosleep(&delay, NULL);
        elapsed += 10;
    }
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    return 128 + (WIFSIGNALED(status) ? WTERMSIG(status) : 0);
}

static int platform_run(void *opaque, const char *const argv[], unsigned int timeout_ms) {
    pid_t child;
    (void)opaque;
    if (argv == NULL || argv[0] == NULL) return -1;
    child = fork();
    if (child < 0) return -1;
    if (child == 0) {
        (void)setpgid(0, 0);
        execvp(argv[0], (char *const *)argv);
        _exit(127);
    }
    (void)setpgid(child, child);
    return wait_for_child(child, timeout_ms == 0 ? 3000 : timeout_ms);
}

static int platform_capture(void *opaque, const char *const argv[], char *out, size_t size, unsigned int timeout_ms) {
    int pipes[2], status = 0;
    pid_t child;
    size_t used = 0;
    unsigned int elapsed = 0;
    int child_done = 0, pipe_done = 0;
    (void)opaque;
    if (argv == NULL || argv[0] == NULL || out == NULL || size == 0 || pipe(pipes) != 0) return -1;
    child = fork();
    if (child < 0) { close(pipes[0]); close(pipes[1]); return -1; }
    if (child == 0) {
        (void)setpgid(0, 0);
        close(pipes[0]);
        dup2(pipes[1], STDOUT_FILENO);
        close(pipes[1]);
        execvp(argv[0], (char *const *)argv);
        _exit(127);
    }
    (void)setpgid(child, child);
    close(pipes[1]);
    if (fcntl(pipes[0], F_SETFL, O_NONBLOCK) != 0) { close(pipes[0]); kill(child, SIGKILL); (void)wait_for_child(child, 1000); return -1; }
    out[0] = '\0';
    while (!child_done || !pipe_done) {
        struct pollfd descriptor = {pipes[0], POLLIN | POLLHUP, 0};
        int polled = poll(&descriptor, 1, 10);
        if (polled < 0 && errno != EINTR) { close(pipes[0]); kill(child, SIGKILL); (void)wait_for_child(child, 1000); return -1; }
        if (polled > 0 && (descriptor.revents & (POLLIN | POLLHUP))) {
            for (;;) {
                char chunk[4096];
                ssize_t count = read(pipes[0], chunk, sizeof(chunk));
                if (count > 0) {
                    size_t available = size - used - 1;
                    size_t copied = (size_t)count < available ? (size_t)count : available;
                    if (copied != 0) { memcpy(out + used, chunk, copied); used += copied; }
                    continue;
                }
                if (count == 0) pipe_done = 1;
                else if (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR) pipe_done = 1;
                break;
            }
        }
        if (!child_done) {
            pid_t waited = waitpid(child, &status, WNOHANG);
            if (waited == child) child_done = 1;
            else if (waited < 0 && errno != EINTR) { close(pipes[0]); return -1; }
        }
        if (elapsed >= (timeout_ms == 0 ? 3000 : timeout_ms) && (!child_done || !pipe_done)) {
            (void)kill(-child, SIGKILL);
            (void)kill(child, SIGKILL);
            if (!child_done) while (waitpid(child, &status, 0) < 0) { if (errno != EINTR) { close(pipes[0]); return -1; } }
            close(pipes[0]); out[used] = '\0'; return 124;
        }
        elapsed += 10;
    }
    close(pipes[0]);
    out[used] = '\0';
    return WIFEXITED(status) ? WEXITSTATUS(status) : (WIFSIGNALED(status) ? 128 + WTERMSIG(status) : 1);
}

static int platform_exists(void *opaque, const char *path) {
    struct stat info;
    (void)opaque;
    return path != NULL && lstat(path, &info) == 0;
}

static int platform_is_directory(void *opaque, const char *path) {
    struct stat info;
    (void)opaque;
    return path != NULL && stat(path, &info) == 0 && S_ISDIR(info.st_mode);
}

static int platform_resolve(void *opaque, const char *path, char *out, size_t size) {
    (void)opaque;
    if (path == NULL || out == NULL || size == 0 || strlen(path) >= size) return -1;
    strcpy(out, path);
    return 0;
}

static int platform_sleep(void *opaque, unsigned int milliseconds) {
    struct timespec delay;
    (void)opaque;
    delay.tv_sec = (time_t)(milliseconds / 1000);
    delay.tv_nsec = (long)(milliseconds % 1000) * 1000000L;
    while (nanosleep(&delay, &delay) != 0 && errno == EINTR) {}
    return 0;
}

static int platform_lock(void *opaque, const char *path, int *handle) {
    int fd;
    (void)opaque;
    if (path == NULL || handle == NULL) return -1;
    fd = open(path, O_RDWR | O_CREAT | O_CLOEXEC | O_NOFOLLOW, 0600);
    if (fd < 0) return -1;
    if (flock(fd, LOCK_EX | LOCK_NB) != 0) { close(fd); return errno == EWOULDBLOCK || errno == EAGAIN ? 75 : -1; }
    *handle = fd;
    return 0;
}

static void platform_unlock(void *opaque, const char *path, int handle) {
    (void)opaque;
    (void)path;
    if (handle >= 0) { (void)flock(handle, LOCK_UN); close(handle); }
}

static int platform_mkdir(void *opaque, const char *path) {
    (void)opaque;
    if (mkdir(path, 0755) == 0 || errno == EEXIST) return 0;
    return -1;
}

void cleaner_init_platform(struct cleaner_context *ctx, const char *module_path, const char *data_path) {
    if (ctx == NULL) return;
    memset(ctx, 0, sizeof(*ctx));
    ctx->module_path = module_path;
    ctx->data_path = data_path;
    ctx->ops.read_file = platform_read;
    ctx->ops.write_file = platform_write;
    ctx->ops.run_command = platform_run;
    ctx->ops.run_capture = platform_capture;
    ctx->ops.sleep_ms = platform_sleep;
    ctx->ops.path_exists = platform_exists;
    ctx->ops.path_is_directory = platform_is_directory;
    ctx->ops.resolve_path = platform_resolve;
    ctx->ops.acquire_lock = platform_lock;
    ctx->ops.release_lock = platform_unlock;
    ctx->ops.make_directory = platform_mkdir;
}
