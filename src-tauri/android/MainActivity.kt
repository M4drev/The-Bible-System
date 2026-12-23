package org.thebiblesystem.app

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

/** Tela cheia horizontal preservando o cliente de permissões e diálogos do Tauri. */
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
        @Suppress("DEPRECATION")
        window.statusBarColor = android.graphics.Color.rgb(28, 28, 28)
        @Suppress("DEPRECATION")
        window.navigationBarColor = android.graphics.Color.rgb(28, 28, 28)
        WindowCompat.getInsetsController(window, window.decorView).apply {
            isAppearanceLightStatusBars = false
            isAppearanceLightNavigationBars = false
        }
        onBackPressedDispatcher.addCallback(this, fullBack)
    }

    override fun onWebViewCreate(webView: WebView) {
        super.onWebViewCreate(webView)
        browser = webView
        // Wry termina de configurar o cliente após este hook. Aplicar no próximo ciclo.
        webView.post {
            val delegate = webView.webChromeClient
            webView.webChromeClient = object : WebChromeClient() {
                override fun onPermissionRequest(request: android.webkit.PermissionRequest) { delegate?.onPermissionRequest(request) ?: request.deny() }
                override fun onPermissionRequestCanceled(request: android.webkit.PermissionRequest) { delegate?.onPermissionRequestCanceled(request) }
                override fun onConsoleMessage(message: android.webkit.ConsoleMessage): Boolean = delegate?.onConsoleMessage(message) ?: false
                override fun onProgressChanged(view: WebView, progress: Int) { delegate?.onProgressChanged(view, progress) }
                override fun onReceivedTitle(view: WebView, title: String?) { delegate?.onReceivedTitle(view, title) }
                override fun onReceivedIcon(view: WebView, icon: android.graphics.Bitmap?) { delegate?.onReceivedIcon(view, icon) }
                override fun onJsAlert(view: WebView, url: String, message: String, result: android.webkit.JsResult): Boolean = delegate?.onJsAlert(view, url, message, result) ?: false
                override fun onJsConfirm(view: WebView, url: String, message: String, result: android.webkit.JsResult): Boolean = delegate?.onJsConfirm(view, url, message, result) ?: false
                override fun onJsPrompt(view: WebView, url: String, message: String, defaultValue: String, result: android.webkit.JsPromptResult): Boolean = delegate?.onJsPrompt(view, url, message, defaultValue, result) ?: false
                override fun onJsBeforeUnload(view: WebView, url: String, message: String, result: android.webkit.JsResult): Boolean = delegate?.onJsBeforeUnload(view, url, message, result) ?: false
                override fun onGeolocationPermissionsShowPrompt(origin: String, callback: android.webkit.GeolocationPermissions.Callback) { delegate?.onGeolocationPermissionsShowPrompt(origin, callback) ?: callback.invoke(origin, false, false) }
                override fun onGeolocationPermissionsHidePrompt() { delegate?.onGeolocationPermissionsHidePrompt() }
                override fun onShowFileChooser(view: WebView, callback: android.webkit.ValueCallback<Array<android.net.Uri>>, params: FileChooserParams): Boolean = delegate?.onShowFileChooser(view, callback, params) ?: false
                override fun onCreateWindow(view: WebView, dialog: Boolean, gesture: Boolean, result: android.os.Message): Boolean = delegate?.onCreateWindow(view, dialog, gesture, result) ?: false
                override fun onCloseWindow(view: WebView) { delegate?.onCloseWindow(view) }
                override fun onRequestFocus(view: WebView) { delegate?.onRequestFocus(view) }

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
