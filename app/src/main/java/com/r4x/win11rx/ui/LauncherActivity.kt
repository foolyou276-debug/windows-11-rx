package com.r4x.win11rx.ui

import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.widget.Button
import android.widget.Switch
import android.widget.TextView
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import com.r4x.win11rx.R
import com.r4x.win11rx.engine.AutoRamBooster
import com.r4x.win11rx.engine.Box64Profile
import com.r4x.win11rx.engine.ContainerRuntimeManager
import com.r4x.win11rx.engine.Dimensity7050Box64Tuner
import com.r4x.win11rx.engine.GraphicsBackend

class LauncherActivity : AppCompatActivity() {

    private var selectedProfile = Box64Profile.HEAVY_APP
    private var selectedGraphics = GraphicsBackend.VULKAN
    private var selectedUpscale = 2
    private var useAll8Cores = true
    private var autoRamBoost = true
    private var targetFps = 60
    private var pickedExeUri: String = ""

    private val exePicker = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) {
            pickedExeUri = uri.toString()
            Toast.makeText(this, "Selected .exe ready for Windows 11 RX", Toast.LENGTH_SHORT).show()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_launcher)

        // Pre-unpack bundled runtime configs silently
        ContainerRuntimeManager.ensureRuntimeExtracted(this)

        val tvDeviceInfo = findViewById<TextView>(R.id.tvDeviceInfo)
        val tvRamStatus = findViewById<TextView>(R.id.tvRamStatus)
        val btnProfile = findViewById<Button>(R.id.btnProfile)
        val btnGraphics = findViewById<Button>(R.id.btnGraphics)
        val btnUpscale = findViewById<Button>(R.id.btnUpscale)
        val btnFpsLock = findViewById<Button>(R.id.btnFpsLock)
        val sw8Cores = findViewById<Switch>(R.id.sw8Cores)
        val swRamBoost = findViewById<Switch>(R.id.swRamBoost)
        val btnPickExe = findViewById<Button>(R.id.btnPickExe)
        val btnLaunch = findViewById<Button>(R.id.btnLaunchDesktop)

        val totalRam = Dimensity7050Box64Tuner.getTotalRamGb(this)
        val freeRam = Dimensity7050Box64Tuner.getFreeRamMb(this)
        val cores = Runtime.getRuntime().availableProcessors()
        tvDeviceInfo.text = "${Build.MODEL} • Dimensity 7050 Profile • $cores Cores (ARMv8.2-A)"
        tvRamStatus.text = "RAM: ${totalRam}GB Total • ${freeRam}MB Free • Mali-G68 MC4 Ready"

        fun refreshLabels() {
            btnProfile.text = "Box64: ${selectedProfile.label}"
            btnGraphics.text = "Graphics: ${selectedGraphics.label}"
            btnUpscale.text = "GPU Upscale: ${selectedUpscale}x (FSR/SGSR)"
            btnFpsLock.text = "Smooth Lock: ${targetFps} FPS (VSync)"
        }
        refreshLabels()

        btnProfile.setOnClickListener {
            selectedProfile = when (selectedProfile) {
                Box64Profile.RX_TURBO -> Box64Profile.HEAVY_APP
                Box64Profile.HEAVY_APP -> Box64Profile.SAFE
                Box64Profile.SAFE -> Box64Profile.RX_TURBO
            }
            refreshLabels()
        }

        btnGraphics.setOnClickListener {
            selectedGraphics = if (selectedGraphics == GraphicsBackend.VULKAN) {
                GraphicsBackend.OPENGL
            } else {
                GraphicsBackend.VULKAN
            }
            refreshLabels()
        }

        btnUpscale.setOnClickListener {
            selectedUpscale = if (selectedUpscale >= 4) 1 else selectedUpscale + 1
            refreshLabels()
        }

        btnFpsLock.setOnClickListener {
            targetFps = if (targetFps == 60) 30 else 60
            refreshLabels()
        }

        sw8Cores.setOnCheckedChangeListener { _, isChecked -> useAll8Cores = isChecked }
        swRamBoost.setOnCheckedChangeListener { _, isChecked -> autoRamBoost = isChecked }

        btnPickExe.setOnClickListener {
            exePicker.launch(arrayOf("*/*"))
        }

        btnLaunch.setOnClickListener {
            if (autoRamBoost) {
                val boost = AutoRamBooster.boostBeforeContainerLaunch(this)
                Toast.makeText(this, boost.statusMessage, Toast.LENGTH_SHORT).show()
            }
            val intent = Intent(this, DesktopActivity::class.java).apply {
                putExtra("profile", selectedProfile.name)
                putExtra("graphics", selectedGraphics.code)
                putExtra("upscale", selectedUpscale)
                putExtra("all8Cores", useAll8Cores)
                putExtra("targetFps", targetFps)
                putExtra("exeUri", pickedExeUri)
            }
            startActivity(intent)
        }
    }
}
