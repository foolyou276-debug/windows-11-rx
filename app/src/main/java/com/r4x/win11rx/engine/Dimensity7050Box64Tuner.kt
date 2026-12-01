package com.r4x.win11rx.engine

import android.app.ActivityManager
import android.content.Context
import java.io.File

enum class Box64Profile(val label: String, val desc: String) {
    RX_TURBO("RX Turbo", "Maximum speed & smooth UI for Dimensity 7050"),
    HEAVY_APP("Heavy App", "Balanced speed + crash-free memory safety"),
    SAFE("Safe Mode", "High compatibility for older 32-bit/64-bit .exe apps")
}

enum class GraphicsBackend(val label: String, val code: Int) {
    VULKAN("Vulkan (Vortek + DXVK)", 0),
    OPENGL("OpenGL (VirGL + WineD3D)", 1)
}

data class RxLaunchConfig(
    val profile: Box64Profile = Box64Profile.HEAVY_APP,
    val graphics: GraphicsBackend = GraphicsBackend.VULKAN,
    val upscaleFactor: Int = 2,      // 1x, 2x, 3x, 4x
    val useAll8Cores: Boolean = true,
    val targetFps: Int = 60,         // 60 or 30 locked smooth pacing
    val autoRamBoost: Boolean = true,
    val directTouchMode: Boolean = true
)

/**
 * Custom Box64 & Mali-G68 MC4 Environment Tuner specifically calibrated for
 * OPPO F27 Pro+ 5G (MediaTek Dimensity 7050, ARMv8.2-A, 2x Cortex-A78 + 6x Cortex-A55, 8GB+4GB RAM).
 */
object Dimensity7050Box64Tuner {

    fun getTotalRamGb(context: Context): Int {
        val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
        val memInfo = ActivityManager.MemoryInfo()
        am.getMemoryInfo(memInfo)
        return ((memInfo.totalMem / (1024L * 1024L * 1024L)).toInt()).coerceAtLeast(4)
    }

    fun getFreeRamMb(context: Context): Long {
        val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
        val memInfo = ActivityManager.MemoryInfo()
        am.getMemoryInfo(memInfo)
        return memInfo.availMem / (1024L * 1024L)
    }

    fun computeInternalResolution(screenW: Int, screenH: Int, upscaleFactor: Int): Pair<Int, Int> {
        val factor = upscaleFactor.coerceIn(1, 4)
        // Base 16:9 / wide desktop scaled down cleanly for Mali-G68 MC4 GPU relief
        val baseW = if (screenW > screenH) 1280 else 1280
        val baseH = if (screenW > screenH) 720 else 720
        return when (factor) {
            1 -> Pair(1280, 720)
            2 -> Pair(960, 544)
            3 -> Pair(854, 480)
            else -> Pair(640, 360)
        }
    }

    fun buildEnvironment(context: Context, config: RxLaunchConfig, runtimeDir: File): Map<String, String> {
        val env = LinkedHashMap<String, String>()
        val totalRamGb = getTotalRamGb(context)
        val cacheDir = File(context.cacheDir, "rx_shader_cache").apply { mkdirs() }

        // 1. Custom Box64 Dynarec Tuning for ARMv8.2-A (Cortex-A78 @ 2.6GHz + Cortex-A55 @ 2.0GHz)
        env["BOX64_DYNAREC"] = "1"
        env["BOX64_DYNAREC_WAIT"] = "1"
        env["BOX64_DYNAREC_FASTNAN"] = "1"
        env["BOX64_DYNAREC_FASTROUND"] = "1"
        env["BOX64_DYNAREC_X87DOUBLE"] = "0"
        env["BOX64_DYNAREC_CALLRET"] = "1"
        env["BOX64_AVX"] = "1" // NEON-backed AVX translation on ARMv8.2-A

        when (config.profile) {
            Box64Profile.RX_TURBO -> {
                env["BOX64_DYNAREC_BIGBLOCK"] = "3"
                env["BOX64_DYNAREC_STRONGMEM"] = "0"
                env["BOX64_DYNAREC_SAFEFLAGS"] = "1"
                env["BOX64_DYNAREC_BLEEDING_EDGE"] = "1"
            }
            Box64Profile.HEAVY_APP -> {
                env["BOX64_DYNAREC_BIGBLOCK"] = "2"
                env["BOX64_DYNAREC_STRONGMEM"] = "1"
                env["BOX64_DYNAREC_SAFEFLAGS"] = "1"
                env["BOX64_DYNAREC_BLEEDING_EDGE"] = "0"
            }
            Box64Profile.SAFE -> {
                env["BOX64_DYNAREC_BIGBLOCK"] = "1"
                env["BOX64_DYNAREC_STRONGMEM"] = "2"
                env["BOX64_DYNAREC_SAFEFLAGS"] = "2"
                env["BOX64_DYNAREC_BLEEDING_EDGE"] = "0"
            }
        }

        // 2. All 8 Cores Scheduling (Cores 0-7)
        env["RX_CPU_AFFINITY"] = if (config.useAll8Cores) "0,1,2,3,4,5,6,7" else "4,5,6,7"
        env["WINE_CPU_TOPOLOGY"] = if (config.useAll8Cores) "8:0,1,2,3,4,5,6,7" else "4:4,5,6,7"

        // 3. Wine Low-Overhead Smoothness Settings
        env["WINEDEBUG"] = "-all"
        env["WINEESYNC"] = "1"
        env["WINEFSYNC"] = "0"
        env["WINEDLLOVERRIDES"] = "winemenubuilder.exe=d;mscoree=d;mshtml=d"
        env["WINEPREFIX"] = File(runtimeDir, "wineprefix").absolutePath

        // 4. Graphics Backend: Pre-bundled Vulkan (Vortek + DXVK) vs OpenGL (VirGL + WineD3D)
        val vramMb = if (totalRamGb >= 8) 3072 else 2048
        env["MESA_SHADER_CACHE_DISABLE"] = "false"
        env["MESA_SHADER_CACHE_DIR"] = cacheDir.absolutePath
        env["MESA_SHADER_CACHE_MAX_SIZE"] = "512M"

        if (config.graphics == GraphicsBackend.VULKAN) {
            env["RX_GRAPHICS_DRIVER"] = "vortek_mali_vulkan"
            env["VK_ICD_FILENAMES"] = File(runtimeDir, "drivers/vortek_icd.json").absolutePath
            env["DXVK_STATE_CACHE"] = "1"
            env["DXVK_STATE_CACHE_PATH"] = cacheDir.absolutePath
            env["DXVK_ASYNC"] = "1"
            env["DXVK_HUD"] = "0"
            env["DXVK_CONFIG"] = "dxgi.maxDeviceMemory=$vramMb;dxgi.maxSharedMemory=$vramMb;dxgi.syncInterval=1;"
            env["RX_BCN_EMULATION"] = "ASTC"
        } else {
            env["RX_GRAPHICS_DRIVER"] = "mesa_virgl_opengl"
            env["GALLIUM_DRIVER"] = "virpipe"
            env["MESA_GL_VERSION_OVERRIDE"] = "4.5"
            env["MESA_GLSL_VERSION_OVERRIDE"] = "450"
            env["WINE_D3D_CONFIG"] = "renderer=gl;VideoMemorySize=$vramMb"
        }

        // 5. Touch-Friendly DPI & Upscaler
        env["RX_UPSCALE_FACTOR"] = config.upscaleFactor.toString()
        env["RX_FRAME_CAP"] = config.targetFps.toString()
        env["WINE_DPI"] = "144" // 150% scaling for comfortable finger touch

        return env
    }
}
