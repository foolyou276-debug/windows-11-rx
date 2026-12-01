package com.r4x.win11rx.engine

import android.content.Context
import java.io.File
import java.io.FileOutputStream

data class RuntimeBundleStatus(
    val isExtracted: Boolean,
    val hasBox64Binary: Boolean,
    val hasWineBinary: Boolean,
    val hasVulkanDriver: Boolean,
    val hasOpenGlDriver: Boolean,
    val runtimeDir: File
)

/**
 * Unpacks pre-bundled Windows 11 RX runtime components (Box64, Wine WoW64, Vulkan Vortek/DXVK,
 * OpenGL VirGL/WineD3D) from APK assets into private executable storage on first run.
 */
object ContainerRuntimeManager {

    fun getRuntimeDir(context: Context): File =
        File(context.filesDir, "win11rx_runtime").apply { mkdirs() }

    fun ensureRuntimeExtracted(context: Context): RuntimeBundleStatus {
        val dir = getRuntimeDir(context)
        val marker = File(dir, ".rx_bundle_v1_ready")
        if (!marker.exists()) {
            copyAssetFolder(context, "rx_runtime", dir)
            // Ensure binaries are executable
            File(dir, "bin").listFiles()?.forEach { it.setExecutable(true, false) }
            marker.writeText("ready")
        }

        return RuntimeBundleStatus(
            isExtracted = marker.exists(),
            hasBox64Binary = File(dir, "bin/box64").exists(),
            hasWineBinary = File(dir, "bin/wine").exists(),
            hasVulkanDriver = File(dir, "drivers/vortek_icd.json").exists(),
            hasOpenGlDriver = File(dir, "drivers/virgl_config.json").exists(),
            runtimeDir = dir
        )
    }

    fun launchWindowsExe(
        context: Context,
        config: RxLaunchConfig,
        exePath: String
    ): Result<Process> {
        val status = ensureRuntimeExtracted(context)
        val box64 = File(status.runtimeDir, "bin/box64")
        val wine = File(status.runtimeDir, "bin/wine")
        if (!box64.exists() || !wine.exists()) {
            return Result.failure(
                IllegalStateException("Pre-bundled Box64/Wine binaries not attached yet — run CI with runtime bundle enabled.")
            )
        }
        val envMap = Dimensity7050Box64Tuner.buildEnvironment(context, config, status.runtimeDir)
        return try {
            val pb = ProcessBuilder(box64.absolutePath, wine.absolutePath, exePath)
            pb.environment().putAll(envMap)
            pb.directory(status.runtimeDir)
            pb.redirectErrorStream(true)
            Result.success(pb.start())
        } catch (t: Throwable) {
            Result.failure(t)
        }
    }

    private fun copyAssetFolder(context: Context, assetPath: String, destDir: File) {
        val assets = context.assets
        val items = assets.list(assetPath) ?: return
        if (items.isEmpty()) {
            destDir.parentFile?.mkdirs()
            assets.open(assetPath).use { input ->
                FileOutputStream(destDir).use { output -> input.copyTo(output) }
            }
        } else {
            destDir.mkdirs()
            for (item in items) {
                copyAssetFolder(context, "$assetPath/$item", File(destDir, item))
            }
        }
    }
}
