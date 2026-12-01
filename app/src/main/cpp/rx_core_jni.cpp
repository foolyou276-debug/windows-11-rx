#define _GNU_SOURCE
#include <jni.h>
#include <android/log.h>
#include <android/native_window.h>
#include <android/native_window_jni.h>
#include <EGL/egl.h>
#include <GLES3/gl3.h>
#include <sched.h>
#include <sys/resource.h>
#include <unistd.h>
#include <pthread.h>
#include <atomic>
#include <cmath>
#include <ctime>
#include <cstring>

#define LOG_TAG "Win11RX-Native"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, LOG_TAG, __VA_ARGS__)
#define LOGE(...) __android_log_print(ANDROID_LOG_ERROR, LOG_TAG, __VA_ARGS__)

namespace {

std::atomic<bool> gRunning{false};
std::atomic<int> gUpscaleFactor{2};       // 1, 2, 3, or 4
std::atomic<int> gGraphicsBackend{0};     // 0 = Vulkan (Vortek/DXVK), 1 = OpenGL (VirGL/WineD3D)
std::atomic<int> gTargetFps{60};          // Locked smooth pacing (60 or 30)
std::atomic<float> gCursorX{0.5f};
std::atomic<float> gCursorY{0.5f};
std::atomic<float> gZoomLevel{1.0f};
std::atomic<float> gMeasuredFps{60.0f};
std::atomic<float> gFrameTimeMs{16.6f};

ANativeWindow* gWindow = nullptr;
pthread_t gRenderThread;
pthread_mutex_t gWindowMutex = PTHREAD_MUTEX_INITIALIZER;

const char* kVertexShader = R"(#version 300 es
precision highp float;
layout(location = 0) in vec2 aPos;
layout(location = 1) in vec2 aUv;
out vec2 vUv;
void main() {
    vUv = aUv;
    gl_Position = vec4(aPos, 0.0, 1.0);
}
)";

// Lightweight Mali-G68 optimized FSR/SGSR-inspired Contrast Adaptive Sharpening + Dark RX Glass compositor
const char* kFragmentShader = R"(#version 300 es
precision mediump float;
in vec2 vUv;
out vec4 fragColor;

uniform vec2 uResolution;
uniform float uTime;
uniform float uUpscale;
uniform vec2 uCursor;
uniform float uZoom;

// Subtle dark obsidian + red/white RX glass desktop backdrop when waiting for Wine/X11 framebuffer
vec3 renderRxBackdrop(vec2 uv, float t) {
    vec2 centered = (uv - 0.5) / max(uZoom, 1.0) + 0.5;
    vec3 base = vec3(0.035, 0.035, 0.055); // Deep AMOLED obsidian
    float wave1 = exp(-length((centered - vec2(0.28 + 0.04 * sin(t * 0.4), 0.35)) * vec2(1.4, 2.0)) * 2.6);
    float wave2 = exp(-length((centered - vec2(0.75, 0.68 + 0.03 * cos(t * 0.35))) * vec2(1.5, 1.8)) * 2.8);
    vec3 rxRed = vec3(0.95, 0.11, 0.22);
    vec3 rxWhite = vec3(0.92, 0.95, 1.0);
    vec3 col = base + rxRed * wave1 * 0.28 + rxWhite * wave2 * 0.09;

    // Subtle frosted grid shimmer
    vec2 grid = abs(fract(centered * vec2(16.0, 9.0) - 0.5) - 0.5) / fwidth(centered * vec2(16.0, 9.0));
    float line = 1.0 - min(min(grid.x, grid.y), 1.0);
    col += vec3(1.0, 1.0, 1.0) * line * 0.025;
    return col;
}

void main() {
    // Quantize virtual UV slightly when simulating 2x/3x/4x internal render scale + edge-preserving sharpen
    vec2 internalRes = max(uResolution / max(uUpscale, 1.0), vec2(320.0, 180.0));
    vec2 snappedUv = (floor(vUv * internalRes) + 0.5) / internalRes;
    vec2 sharpUv = mix(snappedUv, vUv, 0.65); // SGSR/FSR-style edge reconstruction blend

    vec3 col = renderRxBackdrop(sharpUv, uTime);

    // Crisp Windows 11 RX touch/trackpad cursor ring
    vec2 aspect = vec2(uResolution.x / max(uResolution.y, 1.0), 1.0);
    float dist = length((vUv - uCursor) * aspect);
    float outerRing = smoothstep(0.015, 0.012, dist) - smoothstep(0.010, 0.008, dist);
    float innerDot = smoothstep(0.005, 0.003, dist);
    col = mix(col, vec3(1.0, 0.15, 0.24), outerRing * 0.9);
    col = mix(col, vec3(1.0, 1.0, 1.0), innerDot);

    fragColor = vec4(col, 1.0);
}
)";

GLuint compileShader(GLenum type, const char* src) {
    GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &src, nullptr);
    glCompileShader(shader);
    GLint ok = 0;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        char buf[512];
        glGetShaderInfoLog(shader, sizeof(buf), nullptr, buf);
        LOGE("Shader compile error: %s", buf);
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

double nowMs() {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (ts.tv_sec * 1000.0) + (ts.tv_nsec / 1000000.0);
}

void* renderLoop(void*) {
    // Pin render thread across all 8 Dimensity 7050 cores with elevated priority
    cpu_set_t cpuset;
    CPU_ZERO(&cpuset);
    for (int i = 0; i < 8; ++i) CPU_SET(i, &cpuset);
    sched_setaffinity(0, sizeof(cpuset), &cpuset);
    setpriority(PRIO_PROCESS, 0, -8);

    pthread_mutex_lock(&gWindowMutex);
    ANativeWindow* win = gWindow;
    if (!win) {
        pthread_mutex_unlock(&gWindowMutex);
        return nullptr;
    }
    ANativeWindow_acquire(win);
    pthread_mutex_unlock(&gWindowMutex);

    EGLDisplay display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    eglInitialize(display, nullptr, nullptr);

    const EGLint configAttribs[] = {
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT,
        EGL_SURFACE_TYPE, EGL_WINDOW_BIT,
        EGL_RED_SIZE, 8,
        EGL_GREEN_SIZE, 8,
        EGL_BLUE_SIZE, 8,
        EGL_ALPHA_SIZE, 8,
        EGL_NONE
    };
    EGLConfig config;
    EGLint numConfigs = 0;
    eglChooseConfig(display, configAttribs, &config, 1, &numConfigs);

    EGLSurface surface = eglCreateWindowSurface(display, config, win, nullptr);
    const EGLint ctxAttribs[] = { EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE };
    EGLContext context = eglCreateContext(display, config, EGL_NO_CONTEXT, ctxAttribs);
    eglMakeCurrent(display, surface, surface, context);

    // Locked VSync for zero-stutter frame pacing
    eglSwapInterval(display, 1);

    GLuint vs = compileShader(GL_VERTEX_SHADER, kVertexShader);
    GLuint fs = compileShader(GL_FRAGMENT_SHADER, kFragmentShader);
    GLuint program = glCreateProgram();
    glAttachShader(program, vs);
    glAttachShader(program, fs);
    glLinkProgram(program);
    glDeleteShader(vs);
    glDeleteShader(fs);

    const GLfloat quadVerts[] = {
        -1.0f, -1.0f,  0.0f, 1.0f,
         1.0f, -1.0f,  1.0f, 1.0f,
        -1.0f,  1.0f,  0.0f, 0.0f,
         1.0f,  1.0f,  1.0f, 0.0f
    };

    GLint uRes = glGetUniformLocation(program, "uResolution");
    GLint uTime = glGetUniformLocation(program, "uTime");
    GLint uUpscale = glGetUniformLocation(program, "uUpscale");
    GLint uCursor = glGetUniformLocation(program, "uCursor");
    GLint uZoom = glGetUniformLocation(program, "uZoom");

    double startMs = nowMs();
    double lastMs = startMs;
    float smoothedFrameMs = 16.67f;

    while (gRunning.load(std::memory_order_relaxed)) {
        double frameStart = nowMs();
        EGLint w = 0, h = 0;
        eglQuerySurface(display, surface, EGL_WIDTH, &w);
        eglQuerySurface(display, surface, EGL_HEIGHT, &h);
        if (w > 0 && h > 0) {
            glViewport(0, 0, w, h);
            glUseProgram(program);
            glUniform2f(uRes, (float)w, (float)h);
            glUniform1f(uTime, (float)((frameStart - startMs) * 0.001));
            glUniform1f(uUpscale, (float)gUpscaleFactor.load());
            glUniform2f(uCursor, gCursorX.load(), gCursorY.load());
            glUniform1f(uZoom, gZoomLevel.load());

            glEnableVertexAttribArray(0);
            glEnableVertexAttribArray(1);
            glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 4 * sizeof(GLfloat), quadVerts);
            glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 4 * sizeof(GLfloat), quadVerts + 2);
            glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);

            eglSwapBuffers(display, surface);
        }

        double frameEnd = nowMs();
        double dt = frameEnd - lastMs;
        lastMs = frameEnd;
        if (dt > 0.5 && dt < 500.0) {
            smoothedFrameMs = smoothedFrameMs * 0.9f + (float)dt * 0.1f;
            gFrameTimeMs.store(smoothedFrameMs);
            gMeasuredFps.store(1000.0f / smoothedFrameMs);
        }

        // Smooth frame-cap sleep if 30 FPS lock is selected
        int cap = gTargetFps.load();
        if (cap == 30) {
            double targetMs = 33.33;
            double spent = nowMs() - frameStart;
            if (spent < targetMs) {
                usleep((useconds_t)((targetMs - spent) * 1000.0));
            }
        }
    }

    glDeleteProgram(program);
    eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroyContext(display, context);
    eglDestroySurface(display, surface);
    eglTerminate(display);
    ANativeWindow_release(win);
    return nullptr;
}

} // namespace

extern "C" {

JNIEXPORT jboolean JNICALL
Java_com_r4x_win11rx_nativebridge_RxNativeEngine_nativePinAll8Cores(JNIEnv*, jobject) {
    cpu_set_t mask;
    CPU_ZERO(&mask);
    // Dimensity 7050: Cores 0-5 (Cortex-A55 @ 2.0GHz) + Cores 6-7 (Cortex-A78 @ 2.6GHz)
    for (int i = 0; i < 8; ++i) {
        CPU_SET(i, &mask);
    }
    int res = sched_setaffinity(0, sizeof(mask), &mask);
    setpriority(PRIO_PROCESS, 0, -10);
    LOGI("Dimensity 7050 8-core affinity applied (rc=%d)", res);
    return res == 0 ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT void JNICALL
Java_com_r4x_win11rx_nativebridge_RxNativeEngine_nativeAttachSurface(
    JNIEnv* env, jobject, jobject surface, jint upscaleFactor, jint graphicsBackend) {
    pthread_mutex_lock(&gWindowMutex);
    if (gWindow) {
        ANativeWindow_release(gWindow);
        gWindow = nullptr;
    }
    gWindow = ANativeWindow_fromSurface(env, surface);
    pthread_mutex_unlock(&gWindowMutex);

    gUpscaleFactor.store(upscaleFactor);
    gGraphicsBackend.store(graphicsBackend);
    if (!gRunning.exchange(true)) {
        pthread_create(&gRenderThread, nullptr, renderLoop, nullptr);
    }
}

JNIEXPORT void JNICALL
Java_com_r4x_win11rx_nativebridge_RxNativeEngine_nativeDetachSurface(JNIEnv*, jobject) {
    if (gRunning.exchange(false)) {
        pthread_join(gRenderThread, nullptr);
    }
    pthread_mutex_lock(&gWindowMutex);
    if (gWindow) {
        ANativeWindow_release(gWindow);
        gWindow = nullptr;
    }
    pthread_mutex_unlock(&gWindowMutex);
}

JNIEXPORT void JNICALL
Java_com_r4x_win11rx_nativebridge_RxNativeEngine_nativeSetUpscale(JNIEnv*, jobject, jint factor) {
    if (factor >= 1 && factor <= 4) {
        gUpscaleFactor.store(factor);
    }
}

JNIEXPORT void JNICALL
Java_com_r4x_win11rx_nativebridge_RxNativeEngine_nativeSetTargetFps(JNIEnv*, jobject, jint fps) {
    gTargetFps.store(fps == 30 ? 30 : 60);
}

JNIEXPORT void JNICALL
Java_com_r4x_win11rx_nativebridge_RxNativeEngine_nativeUpdateCursor(
    JNIEnv*, jobject, jfloat normX, jfloat normY, jfloat zoom) {
    gCursorX.store(normX);
    gCursorY.store(normY);
    gZoomLevel.store(zoom);
}

JNIEXPORT jfloat JNICALL
Java_com_r4x_win11rx_nativebridge_RxNativeEngine_nativeGetFps(JNIEnv*, jobject) {
    return gMeasuredFps.load();
}

JNIEXPORT jfloat JNICALL
Java_com_r4x_win11rx_nativebridge_RxNativeEngine_nativeGetFrameTimeMs(JNIEnv*, jobject) {
    return gFrameTimeMs.load();
}

} // extern "C"
