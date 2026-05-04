package com.example.frontend_mobile

import android.database.Cursor
import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private var pendingPickerResult: MethodChannel.Result? = null

    private val videoPicker =
        registerForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
            handlePickedUri(uri, mediaType = "video", source = "gallery")
        }

    private val audioPicker =
        registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
            handlePickedUri(uri, mediaType = "audio", source = "files")
        }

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
                // System pickers are user-approved access points, so no broad
                // storage permission is required for this flow.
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
                videoPicker.launch(
                    PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.VideoOnly)
                )
            }
            "pickAudio" -> {
                pendingPickerResult = result
                audioPicker.launch(arrayOf("audio/*"))
            }
            else -> result.notImplemented()
        }
    }

    private fun handlePickedUri(uri: Uri?, mediaType: String, source: String) {
        val result = pendingPickerResult ?: return
        pendingPickerResult = null

        if (uri == null) {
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
}
