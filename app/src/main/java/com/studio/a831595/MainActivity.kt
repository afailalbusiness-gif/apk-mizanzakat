package com.studio.a831595

import android.Manifest
import android.annotation.SuppressLint
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.util.Base64
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.webkit.*
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.core.view.WindowCompat
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

class MainActivity : AppCompatActivity() {
    private lateinit var webView: WebView
    private lateinit var swipeRefresh: SwipeRefreshLayout
    private var splashView: View? = null
    private val entryUrl = "file:///android_asset/index.html"
    private var lastValidUrl = entryUrl
    private val executor = Executors.newCachedThreadPool()
    private var fileCb: ValueCallback<Array<Uri>>? = null
    private var pendingPerm: PermissionRequest? = null
    private var pendingGeoOrigin: String? = null
    private var pendingGeoCb: GeolocationPermissions.Callback? = null

    companion object { private const val REQ_FILE = 1001; private const val REQ_WEB = 1002; private const val REQ_GEO = 1003 }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR
        
        
        try { val col = Color.parseColor("#000000"); window.statusBarColor = col; val lum = (0.299*Color.red(col)+0.587*Color.green(col)+0.114*Color.blue(col))/255.0; WindowCompat.getInsetsController(window, window.decorView).isAppearanceLightStatusBars = lum > 0.65 } catch (_: Exception) {}
        

        val root = FrameLayout(this)
        swipeRefresh = SwipeRefreshLayout(this).apply {
            isEnabled = false
            setColorSchemeColors(Color.parseColor("#000000"))
        }
        webView = WebView(this)
        webView.settings.apply {
            javaScriptEnabled = true; domStorageEnabled = true; databaseEnabled = true
            allowFileAccess = true; allowContentAccess = true; allowFileAccessFromFileURLs = true; allowUniversalAccessFromFileURLs = true
            useWideViewPort = true; loadWithOverviewMode = true; mediaPlaybackRequiresUserGesture = false
            setGeolocationEnabled(true)
        }
        val bridge = JsBridge()
        webView.addJavascriptInterface(bridge, "AndroidBridge")
        webView.addJavascriptInterface(bridge, "AndroidDL")

        swipeRefresh.setOnChildScrollUpCallback { _, _ -> webView.scrollY > 0 }
        swipeRefresh.setOnRefreshListener { webView.reload() }

        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView?, request: WebResourceRequest?): Boolean {
                val u = request?.url?.toString() ?: return false
                if (u.startsWith("file://")) return false
                if (u.startsWith("http://") || u.startsWith("https://")) {
                    val h = Uri.parse(u).host ?: ""; val lh = Uri.parse(lastValidUrl).host ?: ""; if (lastValidUrl.startsWith("http") && h.isNotBlank() && lh.isNotBlank() && h != lh) { try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(u))); return true } catch (_: Exception) {} }
                    lastValidUrl = u; return false
                }
                try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(u))) } catch (_: Exception) {}
                return true
            }
            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url); swipeRefresh.isRefreshing = false
                if (url != null && !url.endsWith("offline.html")) lastValidUrl = url
                dismissSplash()
            }
            override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: WebResourceError?) {
                super.onReceivedError(view, request, error); swipeRefresh.isRefreshing = false
                if (request?.isForMainFrame == true) {
                    val reqU = request.url?.toString() ?: ""
                    if (!reqU.endsWith("offline.html")) {
                        lastValidUrl = reqU.ifBlank { entryUrl }
                        view?.loadUrl("file:///android_asset/offline.html")
                    }
                    dismissSplash()
                }
            }
        }

        /* Complete DownloadListener supporting blob:, data:, http:, https: with URLUtil.guessFileName */
        webView.setDownloadListener { url, _, cd, mime, _ ->
            val guessed = URLUtil.guessFileName(url, cd, mime)
            if (url.startsWith("data:")) {
                saveDataUrl(url, guessed)
                return@setDownloadListener
            }
            if (url.startsWith("blob:")) {
                val qUrl = JSONObject.quote(url)
                val qName = JSONObject.quote(guessed)
                webView.evaluateJavascript("(function(){fetch(" + qUrl + ").then(function(r){return r.blob();}).then(function(bl){var fr=new FileReader();fr.onloadend=function(){AndroidBridge.saveFile(fr.result," + qName + ");};fr.readAsDataURL(bl);});})()", null)
                return@setDownloadListener
            }
            startHttpDownload(url, guessed)
        }

        webView.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(wv: WebView?, cb: ValueCallback<Array<Uri>>?, params: FileChooserParams?): Boolean {
                fileCb?.onReceiveValue(null); fileCb = cb
                return try {
                    val i = Intent(Intent.ACTION_GET_CONTENT).apply { addCategory(Intent.CATEGORY_OPENABLE); type = "*/*" }
                    startActivityForResult(Intent.createChooser(i, "Select File"), REQ_FILE); true
                } catch (_: Exception) { fileCb = null; false }
            }
            override fun onPermissionRequest(request: PermissionRequest?) {
                if (request == null) return
                val need = mutableListOf<String>()
                if (request.resources.contains(PermissionRequest.RESOURCE_VIDEO_CAPTURE) && ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) need.add(Manifest.permission.CAMERA)
                if (request.resources.contains(PermissionRequest.RESOURCE_AUDIO_CAPTURE) && ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) need.add(Manifest.permission.RECORD_AUDIO)
                if (need.isEmpty()) runOnUiThread { request.grant(request.resources) } else { pendingPerm = request; ActivityCompat.requestPermissions(this@MainActivity, need.toTypedArray(), REQ_WEB) }
            }
            override fun onGeolocationPermissionsShowPrompt(origin: String?, cb: GeolocationPermissions.Callback?) {
                if (ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) cb?.invoke(origin, true, false)
                else { pendingGeoOrigin = origin; pendingGeoCb = cb; ActivityCompat.requestPermissions(this@MainActivity, arrayOf(Manifest.permission.ACCESS_FINE_LOCATION), REQ_GEO) }
            }
            override fun onJsAlert(v: WebView?, u: String?, m: String?, r: JsResult?): Boolean {
                AlertDialog.Builder(this@MainActivity).setMessage(m ?: "").setPositiveButton(android.R.string.ok) { _, _ -> r?.confirm() }.setOnCancelListener { r?.cancel() }.show(); return true
            }
            override fun onJsConfirm(v: WebView?, u: String?, m: String?, r: JsResult?): Boolean {
                AlertDialog.Builder(this@MainActivity).setMessage(m ?: "").setPositiveButton(android.R.string.ok) { _, _ -> r?.confirm() }.setNegativeButton(android.R.string.cancel) { _, _ -> r?.cancel() }.show(); return true
            }
        }

        swipeRefresh.addView(webView)
        root.addView(swipeRefresh)
        
        setContentView(root)
        webView.loadUrl(entryUrl)

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() { if (webView.canGoBack()) webView.goBack() else finish() }
        })
    }

    private fun dismissSplash() {
        val sv = splashView ?: return; splashView = null
        sv.animate().alpha(0f).setDuration(260).withEndAction { (sv.parent as? FrameLayout)?.removeView(sv) }.start()
    }
    private fun saveDataUrl(dataUrl: String, fileName: String) {
        executor.execute {
            try {
                val idx = dataUrl.indexOf(',')
                val header = if (idx > 0) dataUrl.substring(0, idx) else ""
                val mime = Regex("data:([^;]+)").find(header)?.groupValues?.getOrNull(1)
                val payload = if (idx > 0) dataUrl.substring(idx + 1) else dataUrl
                val bytes = if (header.contains(";base64")) Base64.decode(payload, Base64.DEFAULT) else Uri.decode(payload).toByteArray()
                MediaHelper.saveBytesToDownloads(this, bytes, fileName, mime)
                MediaHelper.showCompletedNotification(this, fileName, "Saved to Downloads")
                runOnUiThread { Toast.makeText(this, "Saved: " + fileName, Toast.LENGTH_SHORT).show() }
            } catch (_: Exception) {}
        }
    }
    private fun startHttpDownload(url: String, fileName: String) {
        executor.execute {
            try {
                val conn = (URL(url).openConnection() as HttpURLConnection).apply { connectTimeout=20000; readTimeout=60000; instanceFollowRedirects=true }
                val tmp = File(cacheDir, "dl_" + System.currentTimeMillis())
                conn.inputStream.use { inp -> FileOutputStream(tmp).use { out -> inp.copyTo(out) } }
                MediaHelper.copyFileToPublicStorage(this, tmp, fileName, conn.contentType)
                tmp.delete()
                MediaHelper.showCompletedNotification(this, fileName, "Saved to Downloads")
                runOnUiThread { Toast.makeText(this, "Downloaded: " + fileName, Toast.LENGTH_SHORT).show() }
            } catch (_: Exception) {}
        }
    }
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQ_FILE) {
            val cb = fileCb; fileCb = null
            val uri = data?.data
            cb?.onReceiveValue(if (resultCode == RESULT_OK && uri != null) arrayOf(uri) else null)
        }
    }
    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQ_WEB) {
            val req = pendingPerm; pendingPerm = null
            if (req != null) runOnUiThread { if (grantResults.all { it == PackageManager.PERMISSION_GRANTED }) req.grant(req.resources) else req.deny() }
        } else if (requestCode == REQ_GEO) {
            val cb = pendingGeoCb; val orig = pendingGeoOrigin; pendingGeoCb = null; pendingGeoOrigin = null
            cb?.invoke(orig, grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED, false)
        }
    }

    inner class JsBridge {
        @JavascriptInterface fun saveFile(dataUrl: String, fileName: String) { saveDataUrl(dataUrl, fileName) }
        @JavascriptInterface fun showToast(msg: String) { runOnUiThread { Toast.makeText(this@MainActivity, msg, Toast.LENGTH_SHORT).show() } }
        @JavascriptInterface fun vibrate(ms: Long) {
            try {
                val v = getSystemService(Context.VIBRATOR_SERVICE) as Vibrator
                if (Build.VERSION.SDK_INT >= 26) v.vibrate(VibrationEffect.createOneShot(ms.coerceIn(10,1000), VibrationEffect.DEFAULT_AMPLITUDE))
                else @Suppress("DEPRECATION") v.vibrate(ms.coerceIn(10,1000))
            } catch (_: Exception) {}
        }
        @JavascriptInterface fun shareText(title: String, text: String) {
            val i = Intent(Intent.ACTION_SEND).apply { type = "text/plain"; putExtra(Intent.EXTRA_SUBJECT, title); putExtra(Intent.EXTRA_TEXT, text) }
            startActivity(Intent.createChooser(i, title))
        }
        @JavascriptInterface fun retryLastPage() { runOnUiThread { webView.loadUrl(lastValidUrl.ifBlank { entryUrl }) } }
        @JavascriptInterface fun getCapabilities(): String = JSONObject().apply {
            put("appName", "APK Studio Pro")
            put("packageId", "com.studio.a831595")
            put("versionName", "1.0.0")
            put("mediaEngine", false)
            put("bgService", false)
            put("tflite", false)
            put("blobDownload", true)
        }.toString()
        @JavascriptInterface fun extractMediaInfo(url: String, cbName: String) {
            
        }
        @JavascriptInterface fun startMediaDownload(url: String, formatSelector: String, title: String, cbName: String) {
            
        }
        @JavascriptInterface fun scanMediaWithAi(filePath: String, aMod: String, iMod: String, aF: String, vF: String, thr: Double, cbName: String) {
            
        }
    }
}
