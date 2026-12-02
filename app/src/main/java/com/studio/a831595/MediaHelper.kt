package com.studio.a831595

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.ContentValues
import android.content.Context
import android.media.MediaScannerConnection
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import androidx.core.app.NotificationCompat
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream

object MediaHelper {
    private const val CH_DONE = "apk_studio_downloads_done"
    private fun ensureChannel(ctx: Context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            if (nm.getNotificationChannel(CH_DONE) == null) {
                nm.createNotificationChannel(NotificationChannel(CH_DONE, "Downloads", NotificationManager.IMPORTANCE_DEFAULT))
            }
        }
    }
    fun showCompletedNotification(ctx: Context, title: String, subtitle: String) {
        try {
            ensureChannel(ctx)
            val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            val notif = NotificationCompat.Builder(ctx, CH_DONE)
                .setSmallIcon(android.R.drawable.stat_sys_download_done)
                .setContentTitle(title).setContentText(subtitle).setAutoCancel(true).build()
            nm.notify((System.currentTimeMillis() % 100000).toInt(), notif)
        } catch (_: Exception) {}
    }
    fun guessMime(fileName: String): String {
        val l = fileName.lowercase()
        return when {
            l.endsWith(".mp4") -> "video/mp4"
            l.endsWith(".mp3") -> "audio/mpeg"
            l.endsWith(".m4a") -> "audio/mp4"
            l.endsWith(".png") -> "image/png"
            l.endsWith(".jpg") || l.endsWith(".jpeg") -> "image/jpeg"
            l.endsWith(".pdf") -> "application/pdf"
            l.endsWith(".zip") -> "application/zip"
            else -> "application/octet-stream"
        }
    }
    fun saveBytesToDownloads(ctx: Context, bytes: ByteArray, fileName: String, mime: String?): String {
        val safeName = fileName.replace(Regex("[^a-zA-Z0-9._-]"), "_").ifBlank { "file.bin" }
        val resolvedMime = mime?.takeIf { it.isNotBlank() } ?: guessMime(safeName)
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            val cv = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, safeName)
                put(MediaStore.Downloads.MIME_TYPE, resolvedMime)
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
                put(MediaStore.Downloads.IS_PENDING, 1)
            }
            val resolver = ctx.contentResolver
            val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, cv) ?: throw RuntimeException("MediaStore failed")
            resolver.openOutputStream(uri)?.use { it.write(bytes) }
            cv.clear(); cv.put(MediaStore.Downloads.IS_PENDING, 0); resolver.update(uri, cv, null, null)
            uri.toString()
        } else {
            val dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS)
            if (!dir.exists()) dir.mkdirs()
            val out = File(dir, safeName)
            FileOutputStream(out).use { it.write(bytes) }
            MediaScannerConnection.scanFile(ctx, arrayOf(out.absolutePath), arrayOf(resolvedMime), null)
            out.absolutePath
        }
    }
    fun copyFileToPublicStorage(ctx: Context, src: File, fileName: String, mime: String?): String {
        val bytes = FileInputStream(src).use { it.readBytes() }
        return saveBytesToDownloads(ctx, bytes, fileName, mime)
    }
}
