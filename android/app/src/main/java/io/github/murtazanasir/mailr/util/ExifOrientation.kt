package io.github.murtazanasir.mailr.util

import android.media.ExifInterface

/** Clockwise rotation in degrees (0, 90, 180, or 270) reported by the image's EXIF header. */
internal fun exifRotationDegrees(bytes: ByteArray): Int = catching {
    when (ExifInterface(bytes.inputStream()).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL)) {
        ExifInterface.ORIENTATION_ROTATE_90 -> 90
        ExifInterface.ORIENTATION_ROTATE_180 -> 180
        ExifInterface.ORIENTATION_ROTATE_270 -> 270
        else -> 0
    }
}.getOrDefault(0)
