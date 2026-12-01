package com.r4x.win11rx.ui

import android.annotation.SuppressLint
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsController
import android.view.WindowManager
import android.view.inputmethod.InputMethodManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.r4x.win11rx.R
import com.r4x.win11rx.engine.Dimensity7050Box64Tuner
import com.r4x.win11rx.input.FingerTouchController
import com.r4x.win11rx.nativebridge.RxNativeEngine

class DesktopActivity : AppCompatActivity(), SurfaceHolder.Callback {

    private lateinit var surfaceView: SurfaceView
    private lateinit var tvHud: TextView
    private lateinit var tvTouchAction: TextView
    private lateinit var startMenuPanel: LinearLayout
    private lateinit var floatingBar: LinearLayout
    private lateinit var touchController: FingerTouchController

    private var upscaleFactor = 2
    private var graphicsCode = 0
    private var targetFps = 60

    private val hudHandler = Handler(Looper.getMainLooper())
    private val hudRunnable = object : Runnable {
        override fun run() {
            val fps = RxNativeEngine.nativeGetFps().toInt()
            val ms = String.format("%.1f", RxNativeEngine.nativeGetFrameTimeMs())
            val freeMb = Dimensity7050Box64Tuner.getFreeRamMb(this@DesktopActivity)
            val gfx = if (graphicsCode == 0) "VULKAN" else "OPENGL"
            tvHud.text = "WIN 11 RX  |  ${fps} FPS (${ms}ms)  |  $gfx ${upscaleFactor}x  |  Free RAM: ${freeMb}MB"
            hudHandler.postDelayed(this, 600L)
        }
    }

    @SuppressLint("ClickableViewAccessibility")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        setContentView(R.layout.activity_desktop)
        enableImmersiveMode()

        upscaleFactor = intent.getIntExtra("upscale", 2)
        graphicsCode = intent.getIntExtra("graphics", 0)
        targetFps = intent.getIntExtra("targetFps", 60)
        val useAll8Cores = intent.getBooleanExtra("all8Cores", true)

        if (useAll8Cores) {
            RxNativeEngine.nativePinAll8Cores()
        }
        RxNativeEngine.nativeSetTargetFps(targetFps)

        surfaceView = findViewById(R.id.rxDesktopSurface)
        tvHud = findViewById(R.id.tvLiveHud)
        tvTouchAction = findViewById(R.id.tvTouchAction)
        startMenuPanel = findViewById(R.id.startMenuPanel)
        floatingBar = findViewById(R.id.floatingTouchBar)

        touchController = FingerTouchController(this) { action ->
            tvTouchAction.text = action
            tvTouchAction.visibility = View.VISIBLE
            tvTouchAction.removeCallbacks(hideActionRunnable)
            tvTouchAction.postDelayed(hideActionRunnable, 1100L)
        }

        surfaceView.holder.addCallback(this)
        surfaceView.setOnTouchListener { v, event ->
            touchController.onTouchEvent(event, v.width, v.height)
        }

        // Taskbar Start Button
        findViewById<Button>(R.id.btnStartMenu).setOnClickListener {
            startMenuPanel.visibility = if (startMenuPanel.visibility == View.VISIBLE) View.GONE else View.VISIBLE
        }

        // Floating Mini Bar Controls
        val btnTouchMode = findViewById<Button>(R.id.btnToggleTouchMode)
        btnTouchMode.setOnClickListener {
            touchController.directTouchMode = !touchController.directTouchMode
            btnTouchMode.text = if (touchController.directTouchMode) "Touch" else "Trackpad"
        }

        val btnLiveUpscale = findViewById<Button>(R.id.btnLiveUpscale)
        btnLiveUpscale.text = "${upscaleFactor}x"
        btnLiveUpscale.setOnClickListener {
            upscaleFactor = if (upscaleFactor >= 4) 1 else upscaleFactor + 1
            RxNativeEngine.nativeSetUpscale(upscaleFactor)
            btnLiveUpscale.text = "${upscaleFactor}x"
        }

        findViewById<Button>(R.id.btnKeyboard).setOnClickListener {
            val imm = getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager
            imm.toggleSoftInput(InputMethodManager.SHOW_FORCED, 0)
        }

        findViewById<Button>(R.id.btnRightClick).setOnClickListener {
            tvTouchAction.text = "Right Click Sent"
            tvTouchAction.visibility = View.VISIBLE
            tvTouchAction.postDelayed(hideActionRunnable, 900L)
        }

        findViewById<Button>(R.id.btnResetZoom).setOnClickListener {
            touchController.resetZoom()
        }

        findViewById<Button>(R.id.btnExitDesktop).setOnClickListener {
            finish()
        }

        // Start Menu quick actions
        findViewById<Button>(R.id.btnCloseStart).setOnClickListener {
            startMenuPanel.visibility = View.GONE
        }
    }

    private val hideActionRunnable = Runnable {
        tvTouchAction.visibility = View.GONE
    }

    private fun enableImmersiveMode() {
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.R) {
            window.insetsController?.let { controller ->
                controller.hide(WindowInsets.Type.statusBars() or WindowInsets.Type.navigationBars())
                controller.systemBarsBehavior =
                    WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            }
        }
    }

    override fun surfaceCreated(holder: SurfaceHolder) {
        RxNativeEngine.nativeAttachSurface(holder.surface, upscaleFactor, graphicsCode)
        hudHandler.post(hudRunnable)
    }

    override fun surfaceChanged(holder: SurfaceHolder, format: Int, width: Int, height: Int) {}

    override fun surfaceDestroyed(holder: SurfaceHolder) {
        hudHandler.removeCallbacks(hudRunnable)
        RxNativeEngine.nativeDetachSurface()
    }

    override fun onDestroy() {
        hudHandler.removeCallbacks(hudRunnable)
        RxNativeEngine.nativeDetachSurface()
        super.onDestroy()
    }
}
