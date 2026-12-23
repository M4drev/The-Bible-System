package org.thebiblesystem.playertest

import android.content.pm.ActivityInfo
import android.os.Bundle
import android.view.View
import android.view.ViewGroup
import android.webkit.WebChromeClient
import android.webkit.WebView
import android.widget.FrameLayout
import androidx.activity.OnBackPressedCallback
import androidx.core.view.ViewCompat
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat

/** Host exclusivo do APK de teste; o aplicativo principal ainda não usa este cliente. */
class MainActivity : TauriActivity() {
    private var browser: WebView? = null
    private var fullView: View? = null
    private var fullCallback: WebChromeClient.CustomViewCallback? = null
    private var previousOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
    private var previousBarsVisible = true
    private var previousBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_DEFAULT
    private val fullBack = object : OnBackPressedCallback(false) {
        override fun handleOnBackPressed() = leaveFullscreen()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        WindowCompat.setDecorFitsSystemWindows(window, true)
        onBackPressedDispatcher.addCallback(this, fullBack)
    }

    override fun onWebViewCreate(webView: WebView) {
        super.onWebViewCreate(webView)
        browser = webView
        // Wry termina de configurar o cliente após este hook. Aplicar no próximo ciclo.
        webView.post {
            webView.webChromeClient = object : WebChromeClient() {
                override fun onShowCustomView(view: View, callback: CustomViewCallback) {
                    if (fullView != null) {
                        callback.onCustomViewHidden()
                        return
                    }
                    previousOrientation = requestedOrientation
                    val controller = WindowCompat.getInsetsController(window, window.decorView)
                    previousBarsBehavior = controller.systemBarsBehavior
                    previousBarsVisible = ViewCompat.getRootWindowInsets(window.decorView)
                        ?.isVisible(WindowInsetsCompat.Type.systemBars()) ?: true
                    fullView = view
                    fullCallback = callback
                    webView.visibility = View.INVISIBLE
                    (window.decorView as FrameLayout).addView(view, FrameLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
                    WindowCompat.setDecorFitsSystemWindows(window, false)
                    controller.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                    controller.hide(WindowInsetsCompat.Type.systemBars())
                    requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                    fullBack.isEnabled = true
                }

                override fun onHideCustomView() = leaveFullscreen()
            }
        }
    }

    private fun leaveFullscreen() {
        val view = fullView ?: return
        fullView = null
        val callback = fullCallback
        fullCallback = null
        (window.decorView as FrameLayout).removeView(view)
        browser?.visibility = View.VISIBLE
        fullBack.isEnabled = false
        WindowCompat.setDecorFitsSystemWindows(window, true)
        val controller = WindowCompat.getInsetsController(window, window.decorView)
        controller.systemBarsBehavior = previousBarsBehavior
        if (previousBarsVisible) controller.show(WindowInsetsCompat.Type.systemBars())
        requestedOrientation = previousOrientation
        callback?.onCustomViewHidden()
    }

    override fun onDestroy() {
        leaveFullscreen()
        super.onDestroy()
    }
}
