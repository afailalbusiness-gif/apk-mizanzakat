import json, os, shutil, urllib.request, zipfile, xml.sax.saxutils as x

with open('payload/config.json', 'r', encoding='utf-8') as f:
    cfg = json.load(f)

pkg = cfg['packageId']
app_name = cfg['appName']
ver_code = str(int(cfg.get('versionCode', 1)))
ver_name = str(cfg.get('versionName', '1.0'))
orient = cfg.get('orientation', 'portrait')
full_screen = bool(cfg.get('fullScreen', False))
allow_net = bool(cfg.get('allowInternet', True))
enable_media = bool(cfg.get('enableMediaEngine', False))
enable_bg = bool(cfg.get('enableBgService', False))
enable_tflite = bool(cfg.get('enableTflite', False))
entry_html = cfg.get('entryHtml', 'index.html').replace('\\', '/').replace('"', '')

root = 'android_proj'
if os.path.exists(root):
    shutil.rmtree(root)

pkg_path = os.path.join(*pkg.split('.'))
main_dir = os.path.join(root, 'app', 'src', 'main')
java_dir = os.path.join(main_dir, 'java', pkg_path)
assets_dir = os.path.join(main_dir, 'assets')
values_dir = os.path.join(main_dir, 'res', 'values')
xml_dir = os.path.join(main_dir, 'res', 'xml')
mipmap_dir = os.path.join(main_dir, 'res', 'mipmap-xxxhdpi')
ks_dir = os.path.join(root, 'keystore')
for d in (java_dir, assets_dir, values_dir, xml_dir, mipmap_dir, ks_dir):
    os.makedirs(d, exist_ok=True)

with zipfile.ZipFile('payload/site.zip', 'r') as zf:
    zf.extractall(assets_dir)
shutil.copy2('payload/icon.png', os.path.join(mipmap_dir, 'ic_launcher.png'))
shutil.copy2('keystore/debug.keystore', os.path.join(ks_dir, 'debug.keystore'))

if enable_tflite:
    def ensure_tflite_model(filename, urls):
        dest = os.path.join(assets_dir, filename)
        if os.path.exists(dest) and os.path.getsize(dest) > 50000:
            return
        for u in urls:
            try:
                req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=45) as resp:
                    data = resp.read()
                if len(data) > 50000 and data[:4] != b'<htm' and data[:5] != b'<!DOC':
                    with open(dest, 'wb') as out_f:
                        out_f.write(data)
                    return
            except Exception:
                pass

    ensure_tflite_model('yamnet.tflite', [
        'https://storage.googleapis.com/mediapipe-models/audio_classifier/yamnet/float32/latest/yamnet.tflite',
        'https://storage.googleapis.com/mediapipe-models/audio_classifier/yamnet/float32/1/yamnet.tflite'
    ])
    ensure_tflite_model('nsfw.tflite', [
        'https://github.com/mwshubham/JetpackCompose/raw/main/nsfw.tflite',
        'https://github.com/mwshubham/JetpackCompose/raw/master/nsfw.tflite',
        'https://github.com/devzwy/open_nsfw_android/raw/master/data/nsfw.tflite'
    ])

sdk = os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT')
if sdk:
    with open(os.path.join(root, 'local.properties'), 'w', encoding='utf-8') as f:
        f.write('sdk.dir=' + sdk.replace('\\', '/') + '\n')

with open(os.path.join(root, 'gradle.properties'), 'w', encoding='utf-8') as f:
    f.write('org.gradle.jvmargs=-Xmx3072m -Dfile.encoding=UTF-8\nandroid.useAndroidX=true\nandroid.enableJetifier=true\nandroid.nonTransitiveRClass=true\n')

with open(os.path.join(root, 'settings.gradle'), 'w', encoding='utf-8') as f:
    f.write('pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }\ndependencyResolutionManagement { repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS); repositories { google(); mavenCentral() } }\nrootProject.name = "StudioApp"\ninclude ":app"\n')

with open(os.path.join(root, 'build.gradle'), 'w', encoding='utf-8') as f:
    f.write('plugins { id "com.android.application" version "8.5.2" apply false; id "org.jetbrains.kotlin.android" version "1.9.24" apply false }\n')

min_sdk = '24' if (enable_media or enable_tflite) else '21'
ndk_block = 'ndk { abiFilters "arm64-v8a", "armeabi-v7a" }' if enable_media else ''
pack_block = 'packaging { jniLibs { useLegacyPackaging = true } }' if enable_media else ''
res_block = 'androidResources { noCompress += "tflite" }' if enable_tflite else ''
media_deps = 'implementation "io.github.junkfood02.youtubedl-android:library:0.18.1"\n    implementation "io.github.junkfood02.youtubedl-android:ffmpeg:0.18.1"' if enable_media else ''
tflite_deps = 'implementation "org.tensorflow:tensorflow-lite:2.14.0"\n    implementation "org.tensorflow:tensorflow-lite-task-vision:0.4.4"\n    implementation "org.tensorflow:tensorflow-lite-task-audio:0.4.4"' if enable_tflite else ''

app_gradle = '''plugins {
    id "com.android.application"
    id "org.jetbrains.kotlin.android"
}
android {
    namespace "__PKG__"
    compileSdk 34
    signingConfigs { debug { storeFile file("../keystore/debug.keystore"); storePassword "android"; keyAlias "androiddebugkey"; keyPassword "android" } }
    defaultConfig {
        applicationId "__PKG__"
        minSdk __MIN_SDK__
        targetSdk 34
        versionCode __VCODE__
        versionName "__VNAME__"
        __NDK__
    }
    buildTypes { debug { signingConfig signingConfigs.debug }; release { minifyEnabled false } }
    compileOptions { sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
    __PACK__
    __RES__
}
dependencies {
    implementation "androidx.core:core-ktx:1.13.1"
    __MEDIA_DEPS__
    __TFLITE_DEPS__
}
'''.replace('__PKG__', pkg).replace('__MIN_SDK__', min_sdk).replace('__VCODE__', ver_code).replace('__VNAME__', ver_name.replace('"', '')).replace('__NDK__', ndk_block).replace('__PACK__', pack_block).replace('__RES__', res_block).replace('__MEDIA_DEPS__', media_deps).replace('__TFLITE_DEPS__', tflite_deps)

with open(os.path.join(root, 'app', 'build.gradle'), 'w', encoding='utf-8') as f:
    f.write(app_gradle)

clean_name = app_name.replace('\n', ' ').replace('\r', ' ').strip() or 'App'
safe_name = x.escape(clean_name).replace("'", "\\'").replace('"', '\\"')
if safe_name.startswith('@') or safe_name.startswith('?'):
    safe_name = '\\' + safe_name

with open(os.path.join(values_dir, 'strings.xml'), 'w', encoding='utf-8') as f:
    f.write('<?xml version="1.0" encoding="utf-8"?>\n<resources><string name="app_name">' + safe_name + '</string></resources>\n')

with open(os.path.join(xml_dir, 'file_paths.xml'), 'w', encoding='utf-8') as f:
    f.write('<?xml version="1.0" encoding="utf-8"?>\n<paths><external-path name="external_files" path="." /><files-path name="internal_files" path="." /><cache-path name="cache_files" path="." /></paths>\n')

net_perm = '<uses-permission android:name="android.permission.INTERNET" />' if allow_net else ''
bg_perms = '<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />\n    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC" />' if enable_bg else ''
notif_perm = '<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />\n    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />'
extract_attr = 'android:extractNativeLibs="true"' if enable_media else 'android:extractNativeLibs="false"'
service_decl = '<service android:name=".DownloadForegroundService" android:exported="false" android:foregroundServiceType="dataSync" />' if enable_bg else ''
theme = '@android:style/Theme.Material.Light.NoActionBar.Fullscreen' if full_screen else '@android:style/Theme.Material.Light.NoActionBar'

manifest = '''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    __NET__
    __NOTIF_PERM__
    __BG_PERMS__
    <application android:allowBackup="true" android:icon="@mipmap/ic_launcher" android:label="@string/app_name" android:usesCleartextTraffic="true" android:requestLegacyExternalStorage="true" __EXTRACT__ android:theme="__THEME__">
        <activity android:name=".MainActivity" android:screenOrientation="__ORIENT__" android:configChanges="orientation|screenSize|keyboardHidden" android:exported="true">
            <intent-filter><action android:name="android.intent.action.MAIN" /><category android:name="android.intent.category.LAUNCHER" /></intent-filter>
        </activity>
        __SERVICE__
        <provider android:name="androidx.core.content.FileProvider" android:authorities="${applicationId}.fileprovider" android:exported="false" android:grantUriPermissions="true">
            <meta-data android:name="android.support.FILE_PROVIDER_PATHS" android:resource="@xml/file_paths" />
        </provider>
    </application>
</manifest>
'''.replace('__NET__', net_perm).replace('__NOTIF_PERM__', notif_perm).replace('__BG_PERMS__', bg_perms).replace('__EXTRACT__', extract_attr).replace('__THEME__', theme).replace('__ORIENT__', orient).replace('__SERVICE__', service_decl)

with open(os.path.join(main_dir, 'AndroidManifest.xml'), 'w', encoding='utf-8') as f:
    f.write(manifest)

media_helper_kt = '''package __PKG__

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Base64
import androidx.core.app.NotificationCompat
import androidx.core.content.FileProvider
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream

object MediaHelper {
    const val CHANNEL_PROGRESS = "apk_studio_progress"
    const val CHANNEL_DONE = "apk_studio_done"

    fun ensureChannels(ctx: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            if (nm.getNotificationChannel(CHANNEL_PROGRESS) == null) {
                nm.createNotificationChannel(NotificationChannel(CHANNEL_PROGRESS, "التنزيلات الجارية", NotificationManager.IMPORTANCE_LOW))
            }
            if (nm.getNotificationChannel(CHANNEL_DONE) == null) {
                nm.createNotificationChannel(NotificationChannel(CHANNEL_DONE, "اكتمال التنزيلات", NotificationManager.IMPORTANCE_HIGH))
            }
        }
    }

    fun decodeIcon(ctx: Context, iconBase64: String?): Bitmap? {
        if (!iconBase64.isNullOrBlank()) {
            try {
                val clean = if (iconBase64.contains(",")) iconBase64.substringAfter(",") else iconBase64
                val bytes = Base64.decode(clean, Base64.DEFAULT)
                val bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                if (bmp != null) return bmp
            } catch (_: Exception) {}
        }
        return try {
            BitmapFactory.decodeResource(ctx.resources, ctx.applicationInfo.icon)
        } catch (_: Exception) { null }
    }

    fun guessMime(fileName: String, fallback: String? = null): String {
        val low = fileName.lowercase()
        return when {
            low.endsWith(".apk") -> "application/vnd.android.package-archive"
            low.endsWith(".mp4") -> "video/mp4"
            low.endsWith(".webm") -> "video/webm"
            low.endsWith(".mp3") -> "audio/mpeg"
            low.endsWith(".m4a") -> "audio/mp4"
            low.endsWith(".jpg") || low.endsWith(".jpeg") -> "image/jpeg"
            low.endsWith(".png") -> "image/png"
            !fallback.isNullOrBlank() -> fallback
            else -> "application/octet-stream"
        }
    }

    private fun scanSavedUri(ctx: Context, uri: Uri, mime: String) {
        try {
            ctx.contentResolver.query(uri, arrayOf("_data"), null, null, null)?.use { c ->
                if (c.moveToFirst()) {
                    val idx = c.getColumnIndex("_data")
                    if (idx >= 0) {
                        val path = c.getString(idx)
                        if (!path.isNullOrBlank()) {
                            MediaScannerConnection.scanFile(ctx, arrayOf(path), arrayOf(mime), null)
                        }
                    }
                }
            }
        } catch (_: Exception) {}
    }

    fun saveBytesToPublicStorage(ctx: Context, bytes: ByteArray, fileName: String, mime: String): Uri? {
        val safeName = fileName.ifBlank { "file_" + System.currentTimeMillis() }
        val resolvedMime = guessMime(safeName, mime)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val cv = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, safeName)
                put(MediaStore.MediaColumns.MIME_TYPE, resolvedMime)
                put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                put(MediaStore.MediaColumns.IS_PENDING, 1)
            }
            val uri = ctx.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv)
            if (uri != null) {
                ctx.contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
                cv.clear()
                cv.put(MediaStore.MediaColumns.IS_PENDING, 0)
                ctx.contentResolver.update(uri, cv, null, null)
                scanSavedUri(ctx, uri, resolvedMime)
            }
            uri
        } else {
            val dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
            if (!dir.exists()) dir.mkdirs()
            val out = File(dir, safeName)
            FileOutputStream(out).use { it.write(bytes) }
            MediaScannerConnection.scanFile(ctx, arrayOf(out.absolutePath), arrayOf(resolvedMime), null)
            FileProvider.getUriForFile(ctx, ctx.packageName + ".fileprovider", out)
        }
    }

    fun publishFileToPublicStorage(ctx: Context, srcFile: File, finalName: String? = null): Uri? {
        val safeName = (finalName ?: srcFile.name).ifBlank { srcFile.name }
        val resolvedMime = guessMime(safeName)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val cv = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, safeName)
                put(MediaStore.MediaColumns.MIME_TYPE, resolvedMime)
                put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                put(MediaStore.MediaColumns.IS_PENDING, 1)
            }
            val uri = ctx.contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv)
            if (uri != null) {
                ctx.contentResolver.openOutputStream(uri)?.use { os ->
                    FileInputStream(srcFile).use { it.copyTo(os) }
                }
                cv.clear()
                cv.put(MediaStore.MediaColumns.IS_PENDING, 0)
                ctx.contentResolver.update(uri, cv, null, null)
                scanSavedUri(ctx, uri, resolvedMime)
            }
            uri
        } else {
            val dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
            if (!dir.exists()) dir.mkdirs()
            val out = File(dir, safeName)
            FileInputStream(srcFile).use { ins -> FileOutputStream(out).use { ins.copyTo(it) } }
            MediaScannerConnection.scanFile(ctx, arrayOf(out.absolutePath), arrayOf(resolvedMime), null)
            FileProvider.getUriForFile(ctx, ctx.packageName + ".fileprovider", out)
        }
    }

    fun showProgressNotification(ctx: Context, notifId: Int, title: String, subtitle: String, progress: Int, iconBmp: Bitmap?) {
        ensureChannels(ctx)
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val builder = NotificationCompat.Builder(ctx, CHANNEL_PROGRESS)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle(title)
            .setContentText(subtitle)
            .setOnlyAlertOnce(true)
            .setOngoing(true)
            .setProgress(100, progress.coerceIn(0, 100), progress < 0)
        if (iconBmp != null) builder.setLargeIcon(iconBmp)
        nm.notify(notifId, builder.build())
    }

    fun showCompletedNotification(ctx: Context, notifId: Int, title: String, details: String, fileUri: Uri?, mime: String, iconBmp: Bitmap?) {
        ensureChannels(ctx)
        val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        val builder = NotificationCompat.Builder(ctx, CHANNEL_DONE)
            .setSmallIcon(android.R.drawable.stat_sys_download_done)
            .setContentTitle(title)
            .setContentText(details)
            .setStyle(NotificationCompat.BigTextStyle().bigText(details))
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
        if (iconBmp != null) builder.setLargeIcon(iconBmp)
        if (fileUri != null) {
            val viewIntent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(fileUri, mime)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            val flags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE else PendingIntent.FLAG_UPDATE_CURRENT
            builder.setContentIntent(PendingIntent.getActivity(ctx, notifId, viewIntent, flags))
        }
        nm.notify(notifId, builder.build())
    }
}
'''.replace('__PKG__', pkg)

with open(os.path.join(java_dir, 'MediaHelper.kt'), 'w', encoding='utf-8') as f:
    f.write(media_helper_kt)

if enable_media:
    media_engine_kt = '''package __PKG__

import android.content.Context
import com.yausername.ffmpeg.FFmpeg
import com.yausername.youtubedl_android.YoutubeDL
import com.yausername.youtubedl_android.YoutubeDLRequest
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

object MediaEngine {
    const val DEFAULT_UA = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"

    @Volatile
    private var initialized = false

    @Synchronized
    fun ensureInit(ctx: Context) {
        if (!initialized) {
            YoutubeDL.getInstance().init(ctx.applicationContext)
            FFmpeg.getInstance().init(ctx.applicationContext)
            initialized = true
        }
    }

    fun updateEngine(ctx: Context, channelName: String = "NIGHTLY"): String {
        ensureInit(ctx)
        val ch = if (channelName.uppercase() == "STABLE") YoutubeDL.UpdateChannel.STABLE else YoutubeDL.UpdateChannel.NIGHTLY
        val status = YoutubeDL.getInstance().updateYoutubeDL(ctx.applicationContext, ch)
        return JSONObject().put("ok", true).put("status", status?.name ?: "DONE").toString()
    }

    fun classifyError(rawMsg: String?): String {
        val raw = (rawMsg ?: "Unknown error").trim()
        val low = raw.lowercase()
        val code = when {
            low.contains("login") || low.contains("cookies") || low.contains("sign in") -> "LOGIN_REQUIRED"
            low.contains("rate-limit") || low.contains("429") || low.contains("too many requests") -> "RATE_LIMIT"
            low.contains("private") -> "PRIVATE_VIDEO"
            low.contains("404") || low.contains("not found") || low.contains("unavailable") -> "NOT_FOUND"
            low.contains("geo") || low.contains("country") -> "GEO_BLOCKED"
            low.contains("network") || low.contains("timed out") || low.contains("unable to resolve") -> "NETWORK_ERROR"
            else -> "EXTRACTION_ERROR"
        }
        val cleanLine = raw.lines()
            .filter { it.isNotBlank() && !it.trim().startsWith("WARNING:") }
            .firstOrNull { it.contains("ERROR:") }
            ?: raw.lines().lastOrNull { it.isNotBlank() && !it.trim().startsWith("WARNING:") }
            ?: raw
        val shortMsg = cleanLine.replace("ERROR:", "").trim().take(240)
        return JSONObject().put("ok", false).put("code", code).put("error", shortMsg).toString()
    }

    private fun applyCommonOptions(ctx: Context, req: YoutubeDLRequest, cookies: String?, userAgent: String?) {
        req.addOption("--no-warnings")
        req.addOption("--no-playlist")
        req.addOption("--user-agent", userAgent?.takeIf { it.isNotBlank() } ?: DEFAULT_UA)
        if (!cookies.isNullOrBlank()) {
            val cookieFile = File(ctx.cacheDir, "ytdl_cookies.txt")
            cookieFile.writeText(cookies)
            req.addOption("--cookies", cookieFile.absolutePath)
        }
    }

    fun extractInfoJson(ctx: Context, url: String, cookies: String? = null, userAgent: String? = null): String {
        ensureInit(ctx)
        val req = YoutubeDLRequest(url)
        applyCommonOptions(ctx, req, cookies, userAgent)
        val info = YoutubeDL.getInstance().getInfo(req)
        val root = JSONObject()
        root.put("ok", true)
        root.put("title", info.title ?: "")
        root.put("duration", info.duration)
        root.put("thumbnail", info.thumbnail ?: "")
        val fmts = JSONArray()
        (info.formats ?: emptyList()).forEach { f ->
            val o = JSONObject()
            o.put("formatId", f.formatId ?: "")
            o.put("ext", f.ext ?: "")
            o.put("height", f.height)
            o.put("fileSize", f.fileSize)
            fmts.put(o)
        }
        root.put("formats", fmts)
        return root.toString()
    }

    fun downloadMedia(
        ctx: Context,
        url: String,
        format: String,
        processId: String,
        cookies: String? = null,
        userAgent: String? = null,
        onProgress: (Float, Long, String) -> Unit
    ): File? {
        ensureInit(ctx)
        val workDir = File(ctx.cacheDir, "ytdl_" + processId)
        if (!workDir.exists()) workDir.mkdirs()
        val request = YoutubeDLRequest(url)
        applyCommonOptions(ctx, request, cookies, userAgent)
        request.addOption("-o", workDir.absolutePath + "/%(title).80s.%(ext)s")
        request.addOption("--no-mtime")
        if (format.isNotBlank()) request.addOption("-f", format)
        YoutubeDL.getInstance().execute(request, processId) { progress, eta, line ->
            onProgress(progress, eta, line ?: "")
        }
        return workDir.listFiles()?.firstOrNull { it.isFile && it.length() > 0 }
    }

    fun cancel(processId: String) {
        try { YoutubeDL.getInstance().destroyProcessById(processId) } catch (_: Exception) {}
    }
}
'''.replace('__PKG__', pkg)
    with open(os.path.join(java_dir, 'MediaEngine.kt'), 'w', encoding='utf-8') as f:
        f.write(media_engine_kt)

if enable_tflite:
    ai_scanner_kt = '''package __PKG__

import android.content.Context
import android.graphics.Bitmap
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.media.MediaMetadataRetriever
import org.json.JSONArray
import org.json.JSONObject
import org.tensorflow.lite.DataType
import org.tensorflow.lite.Interpreter
import org.tensorflow.lite.task.audio.classifier.AudioClassifier
import org.tensorflow.lite.support.image.TensorImage
import org.tensorflow.lite.task.vision.classifier.ImageClassifier
import java.io.FileInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.nio.MappedByteBuffer
import java.nio.channels.FileChannel
import kotlin.math.max
import kotlin.math.min

object AiContentScanner {
    private fun loadMappedAsset(ctx: Context, assetName: String): MappedByteBuffer {
        val fd = ctx.assets.openFd(assetName)
        FileInputStream(fd.fileDescriptor).use { fis ->
            return fis.channel.map(FileChannel.MapMode.READ_ONLY, fd.startOffset, fd.declaredLength)
        }
    }

    fun scanAudio(ctx: Context, filePath: String, modelAsset: String, blockedCsv: String, threshold: Float): JSONObject {
        val out = JSONObject()
        val blockedSet = blockedCsv.split(",").map { it.trim().lowercase() }.filter { it.isNotEmpty() }.toSet()
        val classifier = AudioClassifier.createFromFile(ctx, modelAsset)
        try {
            val pcm = decodeAudioTo16kMono(filePath, 30)
            val tensorAudio = classifier.createInputTensorAudio()
            val windowSize = tensorAudio.tensorBuffer.flatSize.coerceAtLeast(15600)
            var topLabel = ""
            var topScore = 0f
            var flagged = false
            val matches = JSONArray()
            var offset = 0
            while (offset < pcm.size) {
                val end = min(offset + windowSize, pcm.size)
                val slice = FloatArray(windowSize)
                for (i in offset until end) slice[i - offset] = pcm[i]
                tensorAudio.load(slice, 0, slice.size)
                val res = classifier.classify(tensorAudio)
                res.firstOrNull()?.categories?.forEach { cat ->
                    val lbl = (cat.label ?: cat.displayName ?: "").lowercase()
                    if (cat.score > topScore) { topScore = cat.score; topLabel = lbl }
                    if (cat.score >= threshold && blockedSet.any { b -> lbl.contains(b) }) {
                        flagged = true
                        matches.put(JSONObject().put("label", lbl).put("score", cat.score.toDouble()))
                    }
                }
                if (flagged) break
                offset += windowSize
            }
            out.put("blocked", flagged)
            out.put("topLabel", topLabel)
            out.put("score", topScore.toDouble())
            out.put("matches", matches)
        } finally {
            classifier.close()
        }
        return out
    }

    fun scanVideoFrames(ctx: Context, filePath: String, modelAsset: String, blockedCsv: String, threshold: Float, maxFrames: Int = 8): JSONObject {
        val out = JSONObject()
        val blockedSet = blockedCsv.split(",").map { it.trim().lowercase() }.filter { it.isNotEmpty() }.toSet()
        var taskClassifier: ImageClassifier? = null
        var rawInterpreter: Interpreter? = null
        try {
            taskClassifier = ImageClassifier.createFromFile(ctx, modelAsset)
        } catch (_: Exception) {
            rawInterpreter = Interpreter(loadMappedAsset(ctx, modelAsset))
        }

        val retriever = MediaMetadataRetriever()
        try {
            retriever.setDataSource(filePath)
            val durMs = (retriever.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 5000L).coerceAtLeast(1000L)
            var topLabel = ""
            var topScore = 0f
            var flagged = false
            val matches = JSONArray()
            val count = max(1, maxFrames)
            for (i in 0 until count) {
                val timeUs = (durMs * 1000L * (i + 1)) / (count + 1)
                val bmp: Bitmap = retriever.getFrameAtTime(timeUs, MediaMetadataRetriever.OPTION_CLOSEST_SYNC) ?: continue
                try {
                    if (taskClassifier != null) {
                        val res = taskClassifier.classify(TensorImage.fromBitmap(bmp))
                        res.firstOrNull()?.categories?.forEach { cat ->
                            val lbl = (cat.label ?: cat.displayName ?: "").lowercase()
                            if (cat.score > topScore) { topScore = cat.score; topLabel = lbl }
                            if (cat.score >= threshold && blockedSet.any { b -> lbl.contains(b) }) {
                                flagged = true
                                matches.put(JSONObject().put("frame", i).put("label", lbl).put("score", cat.score.toDouble()))
                            }
                        }
                    } else if (rawInterpreter != null) {
                        val inTensor = rawInterpreter.getInputTensor(0)
                        val shape = inTensor.shape()
                        val h = if (shape.size >= 3) shape[1] else 224
                        val w = if (shape.size >= 3) shape[2] else 224
                        val scaled = Bitmap.createScaledBitmap(bmp, w, h, true)
                        val isFloat = inTensor.dataType() == DataType.FLOAT32
                        val bufSize = w * h * 3 * (if (isFloat) 4 else 1)
                        val inputBuf = ByteBuffer.allocateDirect(bufSize).order(ByteOrder.nativeOrder())
                        val pixels = IntArray(w * h)
                        scaled.getPixels(pixels, 0, w, 0, 0, w, h)
                        for (px in pixels) {
                            val r = ((px shr 16) and 0xFF).toFloat()
                            val g = ((px shr 8) and 0xFF).toFloat()
                            val b = (px and 0xFF).toFloat()
                            if (isFloat) {
                                inputBuf.putFloat(b - 104f)
                                inputBuf.putFloat(g - 117f)
                                inputBuf.putFloat(r - 123f)
                            } else {
                                inputBuf.put(r.toInt().toByte())
                                inputBuf.put(g.toInt().toByte())
                                inputBuf.put(b.toInt().toByte())
                            }
                        }
                        if (scaled != bmp) scaled.recycle()
                        val outArr = Array(1) { FloatArray(2) }
                        rawInterpreter.run(inputBuf, outArr)
                        val nsfwScore = outArr[0][1]
                        if (nsfwScore > topScore) { topScore = nsfwScore; topLabel = if (nsfwScore >= threshold) "nsfw" else "sfw" }
                        if (nsfwScore >= threshold && (blockedSet.isEmpty() || blockedSet.any { it.contains("nsfw") || it.contains("nudity") || it.contains("explicit") })) {
                            flagged = true
                            matches.put(JSONObject().put("frame", i).put("label", "nsfw").put("score", nsfwScore.toDouble()))
                        }
                    }
                } finally {
                    bmp.recycle()
                }
                if (flagged) break
            }
            out.put("blocked", flagged)
            out.put("topLabel", topLabel)
            out.put("score", topScore.toDouble())
            out.put("matches", matches)
        } finally {
            try { retriever.release() } catch (_: Exception) {}
            try { taskClassifier?.close() } catch (_: Exception) {}
            try { rawInterpreter?.close() } catch (_: Exception) {}
        }
        return out
    }

    private fun decodeAudioTo16kMono(path: String, maxSeconds: Int): FloatArray {
        val extractor = MediaExtractor()
        extractor.setDataSource(path)
        var trackIndex = -1
        var format: MediaFormat? = null
        for (i in 0 until extractor.trackCount) {
            val f = extractor.getTrackFormat(i)
            val mime = f.getString(MediaFormat.KEY_MIME) ?: ""
            if (mime.startsWith("audio/")) { trackIndex = i; format = f; break }
        }
        if (trackIndex < 0 || format == null) { extractor.release(); return FloatArray(0) }
        extractor.selectTrack(trackIndex)
        val mime = format.getString(MediaFormat.KEY_MIME) ?: "audio/mp4a-latm"
        val srcRate = if (format.containsKey(MediaFormat.KEY_SAMPLE_RATE)) format.getInteger(MediaFormat.KEY_SAMPLE_RATE) else 44100
        val channels = if (format.containsKey(MediaFormat.KEY_CHANNEL_COUNT)) format.getInteger(MediaFormat.KEY_CHANNEL_COUNT) else 1
        val codec = MediaCodec.createDecoderByType(mime)
        codec.configure(format, null, null, 0)
        codec.start()

        val targetLimit = 16000 * maxSeconds
        val outSamples = ArrayList<Float>(min(targetLimit, 16000 * 10))
        val info = MediaCodec.BufferInfo()
        var inputDone = false
        var outputDone = false
        val step = (srcRate.toDouble() / 16000.0).coerceAtLeast(1.0)
        var sampleCursor = 0.0

        try {
            while (!outputDone && outSamples.size < targetLimit) {
                if (!inputDone) {
                    val inIdx = codec.dequeueInputBuffer(10000L)
                    if (inIdx >= 0) {
                        val buf = codec.getInputBuffer(inIdx)
                        val sz = if (buf != null) extractor.readSampleData(buf, 0) else -1
                        if (sz < 0) {
                            codec.queueInputBuffer(inIdx, 0, 0, 0L, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                            inputDone = true
                        } else {
                            codec.queueInputBuffer(inIdx, 0, sz, extractor.sampleTime, 0)
                            extractor.advance()
                        }
                    }
                }
                val outIdx = codec.dequeueOutputBuffer(info, 10000L)
                if (outIdx >= 0) {
                    val outBuf = codec.getOutputBuffer(outIdx)
                    if (outBuf != null && info.size > 0) {
                        outBuf.position(info.offset)
                        outBuf.limit(info.offset + info.size)
                        val shorts = outBuf.order(ByteOrder.LITTLE_ENDIAN).asShortBuffer()
                        val frameCount = shorts.remaining() / channels.coerceAtLeast(1)
                        var idx = sampleCursor.toInt()
                        while (idx < frameCount && outSamples.size < targetLimit) {
                            var sum = 0f
                            for (c in 0 until channels) sum += shorts.get(idx * channels + c) / 32768.0f
                            outSamples.add(sum / channels.coerceAtLeast(1))
                            sampleCursor += step
                            idx = sampleCursor.toInt()
                        }
                        sampleCursor -= frameCount
                        if (sampleCursor < 0.0) sampleCursor = 0.0
                    }
                    codec.releaseOutputBuffer(outIdx, false)
                    if ((info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) outputDone = true
                }
            }
        } finally {
            try { codec.stop(); codec.release() } catch (_: Exception) {}
            try { extractor.release() } catch (_: Exception) {}
        }
        return outSamples.toFloatArray()
    }
}
'''.replace('__PKG__', pkg)
    with open(os.path.join(java_dir, 'AiContentScanner.kt'), 'w', encoding='utf-8') as f:
        f.write(ai_scanner_kt)

if enable_bg:
    fg_media_call = '''val file = MediaEngine.downloadMedia(this, url, format, processId, cookies, userAgent) { prog, eta, line ->
                    val pct = prog.toInt().coerceIn(0, 100)
                    MediaHelper.showProgressNotification(this, notifId, title, "جاري التنزيل... " + pct + "%", pct, iconBmp)
                    sendProgress(callbackId, prog, eta, line)
                }
                if (file != null) {
                    val uri = MediaHelper.publishFileToPublicStorage(this, file)
                    val mime = MediaHelper.guessMime(file.name)
                    MediaHelper.showCompletedNotification(this, notifId + 1000, title, "تم الحفظ في Downloads: " + file.name, uri, mime, iconBmp)
                    sendResult(callbackId, JSONObject().put("ok", true).put("fileName", file.name).put("path", file.absolutePath).put("uri", uri?.toString() ?: "").toString())
                } else {
                    sendResult(callbackId, JSONObject().put("ok", false).put("code", "NO_FILE").put("error", "لم يتم إنتاج ملف").toString())
                }''' if enable_media else '''sendResult(callbackId, JSONObject().put("ok", false).put("code", "DISABLED").put("error", "محرك الوسائط غير مفعّل").toString())'''

    fg_service_kt = '''package __PKG__

import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

class DownloadForegroundService : Service() {
    companion object {
        const val ACTION_HTTP = "HTTP_DOWNLOAD"
        const val ACTION_MEDIA = "MEDIA_DOWNLOAD"
        @Volatile var activeCallback: ((String, String) -> Unit)? = null
        @Volatile var activeProgress: ((String, Float, Long, String) -> Unit)? = null
    }

    private val executor = Executors.newFixedThreadPool(2)

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent == null) { stopSelf(startId); return START_NOT_STICKY }
        val notifId = (System.currentTimeMillis() % 50000).toInt() + 100
        val title = intent.getStringExtra("title") ?: "جاري التنزيل..."
        val infoText = intent.getStringExtra("infoText") ?: ""
        val iconBase64 = intent.getStringExtra("iconBase64")
        val iconBmp = MediaHelper.decodeIcon(this, iconBase64)
        MediaHelper.ensureChannels(this)

        val initNotif = NotificationCompat.Builder(this, MediaHelper.CHANNEL_PROGRESS)
            .setSmallIcon(android.R.drawable.stat_sys_download)
            .setContentTitle(title)
            .setContentText(infoText.ifBlank { "بدء التحميل..." })
            .setOngoing(true)
            .apply { if (iconBmp != null) setLargeIcon(iconBmp) }
            .build()

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(notifId, initNotif, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            startForeground(notifId, initNotif)
        }

        val action = intent.action ?: ACTION_HTTP
        val url = intent.getStringExtra("url") ?: ""
        val fileName = intent.getStringExtra("fileName") ?: "download.bin"
        val format = intent.getStringExtra("format") ?: ""
        val cookies = intent.getStringExtra("cookies")
        val userAgent = intent.getStringExtra("userAgent")
        val callbackId = intent.getStringExtra("callbackId") ?: ""
        val processId = intent.getStringExtra("processId") ?: callbackId

        executor.execute {
            try {
                if (action == ACTION_MEDIA) {
                    __FG_MEDIA_CALL__
                } else {
                    val conn = (URL(url).openConnection() as HttpURLConnection).apply {
                        instanceFollowRedirects = true
                        connectTimeout = 20000
                        readTimeout = 30000
                    }
                    conn.connect()
                    val total = conn.contentLengthLong
                    val tmpFile = File(cacheDir, fileName)
                    conn.inputStream.use { ins ->
                        FileOutputStream(tmpFile).use { fos ->
                            val buf = ByteArray(16384)
                            var downloaded = 0L
                            var lastPct = -1
                            while (true) {
                                val r = ins.read(buf)
                                if (r <= 0) break
                                fos.write(buf, 0, r)
                                downloaded += r
                                val pct = if (total > 0) ((downloaded * 100L) / total).toInt() else -1
                                if (pct != lastPct) {
                                    lastPct = pct
                                    val sub = if (pct >= 0) "جاري التنزيل... " + pct + "%" else "تم تنزيل " + (downloaded / 1024) + " KB"
                                    MediaHelper.showProgressNotification(this, notifId, title, sub, pct, iconBmp)
                                }
                            }
                        }
                    }
                    val uri = MediaHelper.publishFileToPublicStorage(this, tmpFile, fileName)
                    val sizeMb = String.format("%.2f MB", tmpFile.length() / 1048576.0)
                    tmpFile.delete()
                    val mime = MediaHelper.guessMime(fileName)
                    val doneMsg = if (infoText.isNotBlank()) infoText + " (" + sizeMb + ")" else "تم التنزيل: " + fileName + " (" + sizeMb + ")"
                    MediaHelper.showCompletedNotification(this, notifId + 1000, title, doneMsg, uri, mime, iconBmp)
                    sendResult(callbackId, JSONObject().put("ok", true).put("fileName", fileName).put("uri", uri?.toString() ?: "").toString())
                }
            } catch (e: Exception) {
                val errJson = __ERR_JSON__
                MediaHelper.showCompletedNotification(this, notifId + 1000, title, "فشل التنزيل", null, "*/*", iconBmp)
                sendResult(callbackId, errJson)
            } finally {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.N) stopForeground(STOP_FOREGROUND_REMOVE) else @Suppress("DEPRECATION") stopForeground(true)
                stopSelf(startId)
            }
        }
        return START_NOT_STICKY
    }

    private fun sendProgress(cb: String, p: Float, eta: Long, line: String) {
        if (cb.isNotBlank()) activeProgress?.invoke(cb, p, eta, line)
    }

    private fun sendResult(cb: String, json: String) {
        if (cb.isNotBlank()) activeCallback?.invoke(cb, json)
    }
}
'''.replace('__PKG__', pkg).replace('__FG_MEDIA_CALL__', fg_media_call).replace('__ERR_JSON__', 'MediaEngine.classifyError(e.message)' if enable_media else 'JSONObject().put("ok", false).put("code", "DOWNLOAD_ERROR").put("error", e.message ?: "failed").toString()')
    with open(os.path.join(java_dir, 'DownloadForegroundService.kt'), 'w', encoding='utf-8') as f:
        f.write(fg_service_kt)

media_init_block = '''try {
            MediaEngine.ensureInit(this)
            val prefs = getSharedPreferences("apk_studio_prefs", MODE_PRIVATE)
            val now = System.currentTimeMillis()
            if (now - prefs.getLong("ytdl_last_upd", 0L) > 86400000L) {
                MediaEngine.updateEngine(this, "NIGHTLY")
                prefs.edit().putLong("ytdl_last_upd", now).apply()
            }
        } catch (_: Exception) {}''' if enable_media else ''

update_ytdl_impl = '''try {
                emitBridgeResult(callbackId, MediaEngine.updateEngine(this@MainActivity, "NIGHTLY"))
            } catch (e: Exception) {
                emitBridgeResult(callbackId, MediaEngine.classifyError(e.message))
            }''' if enable_media else 'emitBridgeResult(callbackId, JSONObject().put("ok", false).put("code", "DISABLED").put("error", "محرك الوسائط غير مفعّل").toString())'

extract_info_impl = '''try {
                emitBridgeResult(callbackId, MediaEngine.extractInfoJson(this@MainActivity, url, cookies, userAgent))
            } catch (e: Exception) {
                emitBridgeResult(callbackId, MediaEngine.classifyError(e.message))
            }''' if enable_media else 'emitBridgeResult(callbackId, JSONObject().put("ok", false).put("code", "DISABLED").put("error", "محرك الوسائط غير مفعّل").toString())'

start_dl_impl = ('''val intent = Intent(this@MainActivity, DownloadForegroundService::class.java).apply {
                action = DownloadForegroundService.ACTION_MEDIA
                putExtra("url", url)
                putExtra("format", format)
                putExtra("title", title.ifBlank { "تنزيل الوسائط" })
                putExtra("cookies", cookies)
                putExtra("userAgent", userAgent)
                putExtra("callbackId", callbackId)
                putExtra("processId", callbackId)
            }
            ContextCompat.startForegroundService(this@MainActivity, intent)''' if enable_bg else '''try {
                val notifId = (System.currentTimeMillis() % 50000).toInt() + 200
                val iconBmp = MediaHelper.decodeIcon(this@MainActivity, null)
                val file = MediaEngine.downloadMedia(this@MainActivity, url, format, callbackId, cookies, userAgent) { prog, eta, line ->
                    val pct = prog.toInt().coerceIn(0, 100)
                    MediaHelper.showProgressNotification(this@MainActivity, notifId, title.ifBlank { "تنزيل الوسائط" }, "جاري التنزيل... " + pct + "%", pct, iconBmp)
                    emitBridgeProgress(callbackId, prog, eta, line)
                }
                if (file != null) {
                    val uri = MediaHelper.publishFileToPublicStorage(this@MainActivity, file)
                    MediaHelper.showCompletedNotification(this@MainActivity, notifId + 1000, title.ifBlank { file.name }, "تم الحفظ في Downloads: " + file.name, uri, MediaHelper.guessMime(file.name), iconBmp)
                    emitBridgeResult(callbackId, JSONObject().put("ok", true).put("fileName", file.name).put("path", file.absolutePath).put("uri", uri?.toString() ?: "").toString())
                } else {
                    emitBridgeResult(callbackId, JSONObject().put("ok", false).put("code", "NO_FILE").put("error", "لم يتم إنتاج ملف").toString())
                }
            } catch (e: Exception) {
                emitBridgeResult(callbackId, MediaEngine.classifyError(e.message))
            }''') if enable_media else 'emitBridgeResult(callbackId, JSONObject().put("ok", false).put("code", "DISABLED").put("error", "محرك الوسائط غير مفعّل").toString())'

cancel_dl_impl = 'MediaEngine.cancel(processId)' if enable_media else ''

scan_ai_impl = '''try {
                val f = File(filePath)
                if (!f.exists()) {
                    emitBridgeResult(callbackId, JSONObject().put("ok", false).put("code", "NOT_FOUND").put("error", "الملف غير موجود").toString())
                    return@execute
                }
                val result = JSONObject().put("ok", true)
                var blocked = false
                if (audioModel.isNotBlank()) {
                    val aRes = AiContentScanner.scanAudio(this@MainActivity, filePath, audioModel, audioBlockedCsv, threshold)
                    result.put("audio", aRes)
                    if (aRes.optBoolean("blocked", false)) blocked = true
                }
                if (!blocked && visionModel.isNotBlank()) {
                    val vRes = AiContentScanner.scanVideoFrames(this@MainActivity, filePath, visionModel, visionBlockedCsv, threshold)
                    result.put("vision", vRes)
                    if (vRes.optBoolean("blocked", false)) blocked = true
                }
                result.put("blocked", blocked)
                if (blocked) {
                    f.delete()
                    result.put("deleted", true)
                } else {
                    val uri = MediaHelper.publishFileToPublicStorage(this@MainActivity, f)
                    result.put("uri", uri?.toString() ?: "")
                }
                emitBridgeResult(callbackId, result.toString())
            } catch (e: Exception) {
                emitBridgeResult(callbackId, JSONObject().put("ok", false).put("code", "SCAN_ERROR").put("error", e.message ?: "scan failed").toString())
            }''' if enable_tflite else 'emitBridgeResult(callbackId, JSONObject().put("ok", false).put("code", "DISABLED").put("error", "الذكاء الاصطناعي المحلي غير مفعّل").toString())'

http_dl_impl = '''val intent = Intent(this@MainActivity, DownloadForegroundService::class.java).apply {
                action = DownloadForegroundService.ACTION_HTTP
                putExtra("url", url)
                putExtra("fileName", safeName)
                putExtra("title", title.ifBlank { safeName })
                putExtra("infoText", infoText)
                putExtra("iconBase64", iconBase64)
            }
            ContextCompat.startForegroundService(this@MainActivity, intent)''' if enable_bg else '''executor.execute {
                val notifId = (System.currentTimeMillis() % 50000).toInt() + 300
                val iconBmp = MediaHelper.decodeIcon(this@MainActivity, iconBase64)
                val showTitle = title.ifBlank { safeName }
                try {
                    val conn = (URL(url).openConnection() as HttpURLConnection).apply {
                        instanceFollowRedirects = true
                        connectTimeout = 20000
                        readTimeout = 30000
                    }
                    conn.connect()
                    val total = conn.contentLengthLong
                    val tmpFile = File(cacheDir, safeName)
                    conn.inputStream.use { ins ->
                        FileOutputStream(tmpFile).use { fos ->
                            val buf = ByteArray(16384)
                            var downloaded = 0L
                            var lastPct = -1
                            while (true) {
                                val r = ins.read(buf)
                                if (r <= 0) break
                                fos.write(buf, 0, r)
                                downloaded += r
                                val pct = if (total > 0) ((downloaded * 100L) / total).toInt() else -1
                                if (pct != lastPct) {
                                    lastPct = pct
                                    val sub = if (pct >= 0) "جاري التنزيل... " + pct + "%" else "تم تنزيل " + (downloaded / 1024) + " KB"
                                    MediaHelper.showProgressNotification(this@MainActivity, notifId, showTitle, sub, pct, iconBmp)
                                }
                            }
                        }
                    }
                    val uri = MediaHelper.publishFileToPublicStorage(this@MainActivity, tmpFile, safeName)
                    val sizeMb = String.format("%.2f MB", tmpFile.length() / 1048576.0)
                    tmpFile.delete()
                    val mime = MediaHelper.guessMime(safeName)
                    val doneMsg = if (infoText.isNotBlank()) infoText + " (" + sizeMb + ")" else "تم التنزيل: " + safeName + " (" + sizeMb + ")"
                    MediaHelper.showCompletedNotification(this@MainActivity, notifId + 1000, showTitle, doneMsg, uri, mime, iconBmp)
                    runOnUiThread { Toast.makeText(this@MainActivity, "تم التنزيل: " + safeName, Toast.LENGTH_LONG).show() }
                } catch (e: Exception) {
                    MediaHelper.showCompletedNotification(this@MainActivity, notifId + 1000, showTitle, "فشل التنزيل: " + (e.message ?: "خطأ"), null, "*/*", iconBmp)
                }
            }'''

fg_hook_setup = '''DownloadForegroundService.activeCallback = { cb, json -> emitBridgeResult(cb, json) }
        DownloadForegroundService.activeProgress = { cb, p, eta, line -> emitBridgeProgress(cb, p, eta, line) }''' if enable_bg else ''

main_activity_kt = '''package __PKG__

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.util.Base64
import android.view.KeyEvent
import android.webkit.JavascriptInterface
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import org.json.JSONObject
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private lateinit var w: WebView
    private val executor = Executors.newCachedThreadPool()
    private var fileUploadCallback: ValueCallback<Array<Uri>>? = null
    private val FILE_CHOOSER_REQ = 1001

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        requestNotificationPermissionIfNeeded()
        MediaHelper.ensureChannels(this)
        __FG_HOOK_SETUP__
        executor.execute { __MEDIA_INIT__ }

        w = WebView(this)
        setContentView(w)
        val s = w.settings
        s.javaScriptEnabled = true
        s.domStorageEnabled = true
        s.databaseEnabled = true
        s.allowFileAccess = true
        s.allowContentAccess = true
        s.allowFileAccessFromFileURLs = true
        s.allowUniversalAccessFromFileURLs = true
        s.useWideViewPort = true
        s.loadWithOverviewMode = true
        s.setSupportMultipleWindows(false)

        val bridge = JsBridge()
        w.addJavascriptInterface(bridge, "AndroidBridge")
        w.addJavascriptInterface(bridge, "AndroidDL")

        w.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(v: WebView?, u: String?): Boolean {
                if (u.isNullOrBlank()) return false
                if (u.startsWith("http://") || u.startsWith("https://") || u.startsWith("file://")) return false
                try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(u))) } catch (_: Exception) {}
                return true
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
                view?.evaluateJavascript(
                    "(function(){if(window._dlHooked)return;window._dlHooked=true;" +
                    "document.addEventListener('click',function(e){" +
                    "var a=e.target.closest('a');" +
                    "if(!a||!a.href)return;" +
                    "if(a.href.indexOf('blob:')===0){" +
                    "e.preventDefault();" +
                    "var fn=a.getAttribute('download')||('file_'+Date.now());" +
                    "fetch(a.href).then(function(r){return r.blob();}).then(function(bl){" +
                    "var fr=new FileReader();fr.onloadend=function(){AndroidBridge.saveFile(fr.result,fn);};fr.readAsDataURL(bl);" +
                    "});}" +
                    "},true);})();", null
                )
            }
        }

        w.setDownloadListener { url, _, cd, mime, _ ->
            if (url.startsWith("data:")) {
                saveDataUrl(url, URLUtil.guessFileName(url, cd, mime), null, null, null)
                return@setDownloadListener
            }
            if (url.startsWith("blob:")) {
                val qUrl = JSONObject.quote(url)
                w.evaluateJavascript("(function(){fetch(" + qUrl + ").then(function(r){return r.blob();}).then(function(bl){var fr=new FileReader();fr.onloadend=function(){AndroidBridge.saveFile(fr.result,'download');};fr.readAsDataURL(bl);});})()", null)
                return@setDownloadListener
            }
            val guessed = URLUtil.guessFileName(url, cd, mime)
            startDirectHttpDownload(url, guessed, guessed, "جاري التنزيل داخل التطبيق", null)
        }

        w.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                webView: WebView?,
                filePathCallback: ValueCallback<Array<Uri>>?,
                fileChooserParams: FileChooserParams?
            ): Boolean {
                fileUploadCallback?.onReceiveValue(null)
                fileUploadCallback = filePathCallback
                return try {
                    val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
                        addCategory(Intent.CATEGORY_OPENABLE)
                        type = "*/*"
                        if (fileChooserParams?.mode == FileChooserParams.MODE_OPEN_MULTIPLE) {
                            putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                        }
                    }
                    startActivityForResult(Intent.createChooser(intent, "اختر ملفاً"), FILE_CHOOSER_REQ)
                    true
                } catch (_: Exception) {
                    fileUploadCallback = null
                    false
                }
            }
        }

        w.loadUrl("file:///android_asset/__ENTRY__")
    }

    private fun requestNotificationPermissionIfNeeded() {
        if (Build.VERSION.SDK_INT >= 33) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2001)
            }
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode == FILE_CHOOSER_REQ) {
            var results: Array<Uri>? = null
            if (resultCode == RESULT_OK && data != null) {
                val clip = data.clipData
                if (clip != null && clip.itemCount > 0) {
                    results = Array(clip.itemCount) { i -> clip.getItemAt(i).uri }
                } else if (data.data != null) {
                    results = arrayOf(data.data!!)
                } else {
                    results = WebChromeClient.FileChooserParams.parseResult(resultCode, data)
                }
            }
            fileUploadCallback?.onReceiveValue(results)
            fileUploadCallback = null
            return
        }
        super.onActivityResult(requestCode, resultCode, data)
    }

    inner class JsBridge {
        @JavascriptInterface
        fun getCapabilities(): String {
            return JSONObject()
                .put("mediaEngine", __CAP_MEDIA__)
                .put("bgService", __CAP_BG__)
                .put("tflite", __CAP_TFLITE__)
                .put("packageId", packageName)
                .toString()
        }

        @JavascriptInterface
        fun updateYoutubeDL(callbackId: String) {
            executor.execute { __UPDATE_YTDL__ }
        }

        @JavascriptInterface
        fun extractMediaInfo(url: String, callbackId: String) {
            extractMediaInfoEx(url, "", "", callbackId)
        }

        @JavascriptInterface
        fun extractMediaInfoEx(url: String, cookies: String?, userAgent: String?, callbackId: String) {
            executor.execute { __EXTRACT_INFO__ }
        }

        @JavascriptInterface
        fun startMediaDownload(url: String, format: String, title: String, callbackId: String) {
            startMediaDownloadEx(url, format, title, "", "", callbackId)
        }

        @JavascriptInterface
        fun startMediaDownloadEx(url: String, format: String, title: String, cookies: String?, userAgent: String?, callbackId: String) {
            executor.execute { __START_DL__ }
        }

        @JavascriptInterface
        fun cancelDownload(processId: String) {
            __CANCEL_DL__
        }

        @JavascriptInterface
        fun scanMediaWithAi(
            filePath: String,
            audioModel: String,
            visionModel: String,
            audioBlockedCsv: String,
            visionBlockedCsv: String,
            threshold: Float,
            callbackId: String
        ) {
            executor.execute { __SCAN_AI__ }
        }

        @JavascriptInterface
        fun downloadFileWithNotification(url: String, fileName: String, title: String, infoText: String, iconBase64: String?) {
            startDirectHttpDownload(url, fileName, title, infoText, iconBase64)
        }

        @JavascriptInterface
        fun saveFile(dataUrl: String, fileName: String) {
            saveDataUrl(dataUrl, fileName, null, null, null)
        }

        @JavascriptInterface
        fun saveFileWithInfo(dataUrl: String, fileName: String, title: String, infoText: String, iconBase64: String?) {
            saveDataUrl(dataUrl, fileName, title, infoText, iconBase64)
        }
    }

    private fun startDirectHttpDownload(url: String, fileName: String, title: String, infoText: String, iconBase64: String?) {
        val safeName = fileName.ifBlank { "download_" + System.currentTimeMillis() + ".bin" }
        runOnUiThread { Toast.makeText(this, "بدأ التنزيل في شريط الإشعارات...", Toast.LENGTH_SHORT).show() }
        __HTTP_DL__
    }

    private fun saveDataUrl(dataUrl: String, fileName: String, title: String?, infoText: String?, iconBase64: String?) {
        executor.execute {
            try {
                val comma = dataUrl.indexOf(',')
                if (comma < 0) return@execute
                val header = dataUrl.substring(0, comma)
                val b64 = dataUrl.substring(comma + 1)
                var mime = "application/octet-stream"
                if (header.startsWith("data:") && header.contains(";")) mime = header.substring(5, header.indexOf(';'))
                val bytes = Base64.decode(b64, Base64.DEFAULT)
                val safeName = fileName.ifBlank { "file_" + System.currentTimeMillis() }
                val uri = MediaHelper.saveBytesToPublicStorage(this, bytes, safeName, mime)
                val notifId = (System.currentTimeMillis() % 50000).toInt() + 400
                val iconBmp = MediaHelper.decodeIcon(this, iconBase64)
                val sizeMb = String.format("%.2f MB", bytes.size / 1048576.0)
                val showTitle = title?.takeIf { it.isNotBlank() } ?: safeName
                val showInfo = infoText?.takeIf { it.isNotBlank() }?.let { it + " (" + sizeMb + ")" } ?: ("تم الحفظ: " + safeName + " (" + sizeMb + ")")
                MediaHelper.showCompletedNotification(this, notifId, showTitle, showInfo, uri, MediaHelper.guessMime(safeName, mime), iconBmp)
                runOnUiThread { Toast.makeText(this, "تم الحفظ: " + safeName, Toast.LENGTH_LONG).show() }
            } catch (_: Exception) {
                runOnUiThread { Toast.makeText(this, "تعذر الحفظ", Toast.LENGTH_SHORT).show() }
            }
        }
    }

    private fun emitBridgeProgress(callbackId: String, progress: Float, eta: Long, line: String) {
        val safeLine = JSONObject.quote(line)
        val safeId = JSONObject.quote(callbackId)
        w.post {
            w.evaluateJavascript("if(window.__onAndroidProgress)window.__onAndroidProgress(" + safeId + "," + progress + "," + eta + "," + safeLine + ");", null)
        }
    }

    private fun emitBridgeResult(callbackId: String, jsonStr: String) {
        val safeId = JSONObject.quote(callbackId)
        val safeJson = JSONObject.quote(jsonStr)
        w.post {
            w.evaluateJavascript("if(window.__onAndroidBridgeResult)window.__onAndroidBridgeResult(" + safeId + "," + safeJson + ");", null)
        }
    }

    override fun onKeyDown(k: Int, e: KeyEvent?): Boolean {
        if (k == KeyEvent.KEYCODE_BACK && w.canGoBack()) { w.goBack(); return true }
        return super.onKeyDown(k, e)
    }
}
'''.replace('__PKG__', pkg).replace('__ENTRY__', entry_html).replace('__FG_HOOK_SETUP__', fg_hook_setup).replace('__MEDIA_INIT__', media_init_block).replace('__CAP_MEDIA__', 'true' if enable_media else 'false').replace('__CAP_BG__', 'true' if enable_bg else 'false').replace('__CAP_TFLITE__', 'true' if enable_tflite else 'false').replace('__UPDATE_YTDL__', update_ytdl_impl).replace('__EXTRACT_INFO__', extract_info_impl).replace('__START_DL__', start_dl_impl).replace('__CANCEL_DL__', cancel_dl_impl).replace('__SCAN_AI__', scan_ai_impl).replace('__HTTP_DL__', http_dl_impl)

with open(os.path.join(java_dir, 'MainActivity.kt'), 'w', encoding='utf-8') as f:
    f.write(main_activity_kt)
