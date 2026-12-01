cmake_minimum_required(VERSION 3.22.1)
project("win11rx_native")

add_library(
    win11rx_native
    SHARED
    rx_core_jni.cpp
)

# MediaTek Dimensity 7050 = ARMv8.2-A (2x Cortex-A78 @ 2.6GHz + 6x Cortex-A55 @ 2.0GHz)
target_compile_options(
    win11rx_native
    PRIVATE
    -O3
    -march=armv8.2-a+fp16+dotprod
    -mtune=cortex-a78
    -fvisibility=hidden
    -ffast-math
)

find_library(log-lib log)
find_library(android-lib android)
find_library(egl-lib EGL)
find_library(gles3-lib GLESv3)

target_link_libraries(
    win11rx_native
    ${android-lib}
    ${egl-lib}
    ${gles3-lib}
    ${log-lib}
)
