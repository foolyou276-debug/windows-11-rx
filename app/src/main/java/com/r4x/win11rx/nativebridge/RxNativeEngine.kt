package com.r4x.win11rx.nativebridge

import android.view.Surface

object RxNativeEngine {
    init {
        System.loadLibrary("win11rx_native")
    }

    external fun nativePinAll8Cores(): Boolean
    external fun nativeAttachSurface(surface: Surface, upscaleFactor: Int, graphicsBackend: Int)
    external fun nativeDetachSurface()
    external fun nativeSetUpscale(factor: Int)
    external fun nativeSetTargetFps(fps: Int)
    external fun nativeUpdateCursor(normX: Float, normY: Float, zoom: Float)
    external fun nativeGetFps(): Float
    external fun nativeGetFrameTimeMs(): Float
}
