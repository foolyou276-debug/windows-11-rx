package com.r4x.win11rx.input

import android.content.Context
import android.view.GestureDetector
import android.view.MotionEvent
import android.view.ScaleGestureDetector
import com.r4x.win11rx.nativebridge.RxNativeEngine

/**
 * 100% Finger-First Touch Controller for Windows 11 RX:
 * - Direct Touch Mode (default): tap anywhere to click directly.
 * - Trackpad Mode (1-tap switch): slide finger like a laptop touchpad for tiny Windows buttons.
 * - Gestures: 1-Tap = Left Click, Double-Tap = Open, Long-Press or 2-Finger Tap = Right Click,
 *   2-Finger Drag = Smooth Scroll, Pinch = Screen Zoom (1.0x - 3.0x).
 */
class FingerTouchController(
    context: Context,
    private val onActionToast: (String) -> Unit
) {
    var directTouchMode: Boolean = true
    var cursorX: Float = 0.5f
        private set
    var cursorY: Float = 0.5f
        private set
    var zoomLevel: Float = 1.0f
        private set

    private var lastX = 0f
    private var lastY = 0f
    private var twoFingerDownTime = 0L

    private val scaleDetector = ScaleGestureDetector(
        context,
        object : ScaleGestureDetector.SimpleOnScaleGestureListener() {
            override fun onScale(detector: ScaleGestureDetector): Boolean {
                zoomLevel = (zoomLevel * detector.scaleFactor).coerceIn(1.0f, 3.0f)
                RxNativeEngine.nativeUpdateCursor(cursorX, cursorY, zoomLevel)
                return true
            }
        }
    )

    private val gestureDetector = GestureDetector(
        context,
        object : GestureDetector.SimpleOnGestureListener() {
            override fun onSingleTapConfirmed(e: MotionEvent): Boolean {
                onActionToast("Left Click")
                return true
            }

            override fun onDoubleTap(e: MotionEvent): Boolean {
                onActionToast("Double Click (Open)")
                return true
            }

            override fun onLongPress(e: MotionEvent) {
                onActionToast("Right Click (Context Menu)")
            }
        }
    )

    fun onTouchEvent(event: MotionEvent, viewWidth: Int, viewHeight: Int): Boolean {
        if (viewWidth <= 0 || viewHeight <= 0) return false
        scaleDetector.onTouchEvent(event)
        gestureDetector.onTouchEvent(event)

        when (event.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                lastX = event.x
                lastY = event.y
                if (directTouchMode) {
                    cursorX = (event.x / viewWidth).coerceIn(0f, 1f)
                    cursorY = (event.y / viewHeight).coerceIn(0f, 1f)
                    RxNativeEngine.nativeUpdateCursor(cursorX, cursorY, zoomLevel)
                }
            }
            MotionEvent.ACTION_POINTER_DOWN -> {
                if (event.pointerCount == 2) {
                    twoFingerDownTime = System.currentTimeMillis()
                }
            }
            MotionEvent.ACTION_POINTER_UP -> {
                if (event.pointerCount == 2 && System.currentTimeMillis() - twoFingerDownTime < 220L) {
                    onActionToast("Right Click (2-Finger Tap)")
                }
            }
            MotionEvent.ACTION_MOVE -> {
                if (event.pointerCount == 1) {
                    if (directTouchMode) {
                        cursorX = (event.x / viewWidth).coerceIn(0f, 1f)
                        cursorY = (event.y / viewHeight).coerceIn(0f, 1f)
                    } else {
                        val dx = (event.x - lastX) / viewWidth * 1.45f
                        val dy = (event.y - lastY) / viewHeight * 1.45f
                        cursorX = (cursorX + dx).coerceIn(0f, 1f)
                        cursorY = (cursorY + dy).coerceIn(0f, 1f)
                    }
                    lastX = event.x
                    lastY = event.y
                    RxNativeEngine.nativeUpdateCursor(cursorX, cursorY, zoomLevel)
                }
            }
        }
        return true
    }

    fun resetZoom() {
        zoomLevel = 1.0f
        RxNativeEngine.nativeUpdateCursor(cursorX, cursorY, zoomLevel)
    }
}
