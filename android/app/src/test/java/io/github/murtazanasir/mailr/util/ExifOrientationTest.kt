package io.github.murtazanasir.mailr.util

import org.junit.Assert.assertEquals
import org.junit.Test

class ExifOrientationTest {
    @Test fun invalidOrEmptyBytesReturnZeroDegrees() {
        assertEquals(0, exifRotationDegrees(ByteArray(0)))
        assertEquals(0, exifRotationDegrees("not an image".encodeToByteArray()))
    }
}
