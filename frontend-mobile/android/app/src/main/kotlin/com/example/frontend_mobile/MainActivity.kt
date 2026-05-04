package com.example.frontend_mobile

import android.content.Intent
import android.database.Cursor
import android.net.Uri
import android.os.Bundle
import android.provider.MediaStore
import android.provider.OpenableColumns
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private var pendingPickerResult: MethodChannel.Result? = null
    private var pendingMediaType: String? = null
    private var pendingSource: String? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)

        MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            "voicevault/mobile_permissions"
        ).setMethodCallHandler { call, result ->
            handlePermissionCall(call, result)
        }

        MethodChannel(
            flutterEngine.dartExecutor.binaryMessenger,
            "voicevault/mobile_picker"
        ).setMethodCallHandler { call, result ->
            handlePickerCall(call, result)
        }
    }

    private fun handlePermissionCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "requestPermission" -> {
                // The app uses system pickers, so user-approved selection
                // happens without broad storage permission requests here.
                result.success("granted")
            }
            else -> result.notImplemented()
        }
    }

    private fun handlePickerCall(call: MethodCall, result: MethodChannel.Result) {
        if (pendingPickerResult != null) {
            result.error("picker_busy", "Another picker request is already active.", null)
            return
        }

        when (call.method) {
            "pickVideo" -> {
                pendingPickerResult = result
                pendingMediaType = "video"
                pendingSource = "gallery"

                val intent = Intent(Intent.ACTION_PICK, MediaStore.Video.Media.EXTERNAL_CONTENT_URI)
                startActivityForResult(intent, REQUEST_PICK_VIDEO)
            }
            "pickAudio" -> {
                pendingPickerResult = result
                pendingMediaType = "audio"
                pendingSource = "files"

                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "audio/*"
                }
                startActivityForResult(intent, REQUEST_PICK_AUDIO)
            }
            else -> result.notImplemented()
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)

        if (requestCode != REQUEST_PICK_VIDEO && requestCode != REQUEST_PICK_AUDIO) {
            return
        }

        val result = pendingPickerResult ?: return
        val mediaType = pendingMediaType ?: return
        val source = pendingSource ?: return

        pendingPickerResult = null
        pendingMediaType = null
        pendingSource = null

        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null) {
            result.success(null)
            return
        }

        try {
            contentResolver.openInputStream(uri).use { stream ->
                if (stream == null) {
                    result.error("picker_error", "Unable to open selected file.", null)
                    return
                }

                val payload = mapOf(
                    "filename" to resolveFileName(uri, mediaType),
                    "bytes" to stream.readBytes(),
                    "mediaType" to mediaType,
                    "source" to source,
                )
                result.success(payload)
            }
        } catch (error: Exception) {
            result.error("picker_error", error.message, null)
        }
    }

    private fun resolveFileName(uri: Uri, mediaType: String): String {
        val fallbackExtension = if (mediaType == "video") "mp4" else "m4a"
        var cursor: Cursor? = null

        return try {
            cursor = contentResolver.query(uri, null, null, null, null)
            if (cursor != null && cursor.moveToFirst()) {
                val nameIndex = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (nameIndex >= 0) {
                    cursor.getString(nameIndex) ?: "imported-media.$fallbackExtension"
                } else {
                    "imported-media.$fallbackExtension"
                }
            } else {
                "imported-media.$fallbackExtension"
            }
        } finally {
            cursor?.close()
        }
    }

    companion object {
        private const val REQUEST_PICK_VIDEO = 1001
        private const val REQUEST_PICK_AUDIO = 1002
    }
}
