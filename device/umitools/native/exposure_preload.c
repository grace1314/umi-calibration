#define _GNU_SOURCE

#include <dlfcn.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <unistd.h>

#include <rkaiq/uAPI2/rk_aiq_user_api2_imgproc.h>
#include <rkaiq/uAPI2/rk_aiq_user_api2_sysctl.h>

#define SOCKET_PATH "/run/umitools-exposure.sock"
#define CAMERA_COUNT 4
#define MIN_EXPOSURE_US 63
#define MAX_EXPOSURE_US 10000
#define AUTO_MAX_EXPOSURE_US 30000
#define MIN_GAIN 1.0f
#define MAX_GAIN 16.0f

typedef rk_aiq_sys_ctx_t *(*sysctl_init_fn)(
    const char *, const char *, rk_aiq_error_cb, rk_aiq_metas_cb);
typedef XCamReturn (*set_exp_time_range_fn)(const rk_aiq_sys_ctx_t *, paRange_t *);
typedef XCamReturn (*set_exp_gain_range_fn)(const rk_aiq_sys_ctx_t *, paRange_t *);
typedef XCamReturn (*set_exp_mode_fn)(const rk_aiq_sys_ctx_t *, opMode_t);
typedef XCamReturn (*set_exp_manual_time_fn)(const rk_aiq_sys_ctx_t *, float);
typedef XCamReturn (*set_exp_manual_gain_fn)(const rk_aiq_sys_ctx_t *, float);

struct camera_context {
    const char *logical_name;
    const char *sensor_marker;
    rk_aiq_sys_ctx_t *ctx;
};

static struct camera_context cameras[CAMERA_COUNT] = {
    /* Keep this mapping aligned with v4l2_isp.yaml after the ROS topic swap. */
    {"left", "m02_b_sc233hgs", NULL},
    {"right", "m03_b_sc233hgs", NULL},
    {"bright", "m04_b_sc233hgs", NULL},
    {"bleft", "m01_b_sc233hgs", NULL},
};

static pthread_mutex_t contexts_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_once_t server_once = PTHREAD_ONCE_INIT;

static struct camera_context *find_camera(const char *name) {
    for (int i = 0; i < CAMERA_COUNT; ++i) {
        if (strcmp(cameras[i].logical_name, name) == 0)
            return &cameras[i];
    }
    return NULL;
}

static void respond(int fd, const char *status, const char *message) {
    dprintf(fd, "{\"status\":\"%s\",\"message\":\"%s\"}\n", status, message);
}

static void handle_client(int fd) {
    char command[256] = {0};
    ssize_t size = read(fd, command, sizeof(command) - 1);
    if (size <= 0)
        return;

    char name[32] = {0};
    char mode[16] = {0};
    int exposure_us = 0;
    float gain = 0.0f;
    if (sscanf(command, "SET %31s %15s %d %f", name, mode, &exposure_us, &gain) != 4) {
        respond(fd, "error", "expected SET <camera> <auto|manual> <microseconds> <gain>");
        return;
    }
    if (strcmp(mode, "auto") != 0 && strcmp(mode, "manual") != 0) {
        respond(fd, "error", "mode must be auto or manual");
        return;
    }
    if (strcmp(mode, "manual") == 0 &&
        (exposure_us < MIN_EXPOSURE_US || exposure_us > MAX_EXPOSURE_US)) {
        respond(fd, "error", "exposure is outside the hardware range");
        return;
    }
    if (strcmp(mode, "manual") == 0 && (gain < MIN_GAIN || gain > MAX_GAIN)) {
        respond(fd, "error", "gain is outside the supported range");
        return;
    }

    pthread_mutex_lock(&contexts_lock);
    struct camera_context *camera = find_camera(name);
    rk_aiq_sys_ctx_t *ctx = camera ? camera->ctx : NULL;
    pthread_mutex_unlock(&contexts_lock);
    if (!camera) {
        respond(fd, "error", "unknown camera");
        return;
    }
    if (!ctx) {
        respond(fd, "error", "camera context is not ready");
        return;
    }

    set_exp_mode_fn set_mode =
        (set_exp_mode_fn)dlsym(RTLD_NEXT, "rk_aiq_uapi2_setExpMode");
    set_exp_manual_time_fn set_manual_time =
        (set_exp_manual_time_fn)dlsym(RTLD_NEXT, "rk_aiq_uapi2_setExpManualTime");
    set_exp_manual_gain_fn set_manual_gain =
        (set_exp_manual_gain_fn)dlsym(RTLD_NEXT, "rk_aiq_uapi2_setExpManualGain");
    set_exp_time_range_fn set_time_range =
        (set_exp_time_range_fn)dlsym(RTLD_NEXT, "rk_aiq_uapi2_setExpTimeRange");
    set_exp_gain_range_fn set_gain_range =
        (set_exp_gain_range_fn)dlsym(RTLD_NEXT, "rk_aiq_uapi2_setExpGainRange");
    if (!set_mode || !set_manual_time || !set_manual_gain ||
        !set_time_range || !set_gain_range) {
        respond(fd, "error", "Rockchip AE control API is unavailable");
        return;
    }

    XCamReturn result;
    if (strcmp(mode, "manual") == 0) {
        result = set_mode(ctx, OP_MANUAL);
        if (result == XCAM_RETURN_NO_ERROR)
            result = set_manual_time(ctx, (float)exposure_us / 1000000.0f);
        if (result == XCAM_RETURN_NO_ERROR)
            result = set_manual_gain(ctx, gain);
    } else {
        paRange_t time_range = {
            .min = (float)MIN_EXPOSURE_US / 1000000.0f,
            .max = (float)AUTO_MAX_EXPOSURE_US / 1000000.0f,
        };
        paRange_t gain_range = {.min = MIN_GAIN, .max = MAX_GAIN};
        result = set_mode(ctx, OP_AUTO);
        if (result == XCAM_RETURN_NO_ERROR)
            result = set_time_range(ctx, &time_range);
        if (result == XCAM_RETURN_NO_ERROR)
            result = set_gain_range(ctx, &gain_range);
    }
    if (result != XCAM_RETURN_NO_ERROR) {
        char message[96];
        snprintf(message, sizeof(message), "Rockchip AIQ returned %d", result);
        respond(fd, "error", message);
        return;
    }
    respond(fd, "ok", strcmp(mode, "manual") == 0 ?
        "manual exposure and gain applied" : "automatic exposure enabled");
}

static void *socket_server(void *unused) {
    (void)unused;
    int server = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (server < 0)
        return NULL;

    struct sockaddr_un address = {0};
    address.sun_family = AF_UNIX;
    strncpy(address.sun_path, SOCKET_PATH, sizeof(address.sun_path) - 1);
    unlink(SOCKET_PATH);
    if (bind(server, (struct sockaddr *)&address, sizeof(address)) != 0 || listen(server, 8) != 0) {
        close(server);
        return NULL;
    }
    chmod(SOCKET_PATH, 0660);

    for (;;) {
        int client = accept4(server, NULL, NULL, SOCK_CLOEXEC);
        if (client < 0) {
            if (errno == EINTR)
                continue;
            break;
        }
        handle_client(client);
        close(client);
    }
    close(server);
    unlink(SOCKET_PATH);
    return NULL;
}

static void start_server(void) {
    pthread_t thread;
    if (pthread_create(&thread, NULL, socket_server, NULL) == 0)
        pthread_detach(thread);
}

rk_aiq_sys_ctx_t *rk_aiq_uapi2_sysctl_init(
    const char *sensor_name,
    const char *iq_file_dir,
    rk_aiq_error_cb error_callback,
    rk_aiq_metas_cb metas_callback) {
    static sysctl_init_fn original = NULL;
    if (!original)
        original = (sysctl_init_fn)dlsym(RTLD_NEXT, "rk_aiq_uapi2_sysctl_init");
    if (!original)
        return NULL;

    rk_aiq_sys_ctx_t *ctx = original(sensor_name, iq_file_dir, error_callback, metas_callback);
    if (ctx && sensor_name) {
        pthread_mutex_lock(&contexts_lock);
        for (int i = 0; i < CAMERA_COUNT; ++i) {
            if (strstr(sensor_name, cameras[i].sensor_marker)) {
                cameras[i].ctx = ctx;
                break;
            }
        }
        pthread_mutex_unlock(&contexts_lock);
        pthread_once(&server_once, start_server);
    }
    return ctx;
}
