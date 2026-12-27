package app.atcut.editor

import android.opengl.EGL14
import android.opengl.EGLConfig
import android.opengl.GLES20
import android.util.Log
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** A picture program the graphics driver refuses shows as a black preview, so each one is compiled by itself. */
@RunWith(AndroidJUnit4::class)
class ShaderTest {
    @Test
    fun everyShaderCompilesOnThisDevice() {
        val display = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY)
        val version = IntArray(2)
        assertTrue(EGL14.eglInitialize(display, version, 0, version, 1))
        val configs = arrayOfNulls<EGLConfig>(1)
        val count = IntArray(1)
        val wanted = intArrayOf(EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT, EGL14.EGL_SURFACE_TYPE, EGL14.EGL_PBUFFER_BIT, EGL14.EGL_NONE)
        assertTrue(EGL14.eglChooseConfig(display, wanted, 0, configs, 0, 1, count, 0) && count[0] > 0)
        val context = EGL14.eglCreateContext(display, configs[0], EGL14.EGL_NO_CONTEXT, intArrayOf(EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE), 0)
        val surface = EGL14.eglCreatePbufferSurface(display, configs[0], intArrayOf(EGL14.EGL_WIDTH, 16, EGL14.EGL_HEIGHT, 16, EGL14.EGL_NONE), 0)
        assertTrue(EGL14.eglMakeCurrent(display, surface, surface, context))
        val bad = mutableListOf<String>()
        try {
            for ((name, vertex, fragment) in SHADER_PROGRAMS) {
                val problem = build(vertex, fragment)
                Log.i("ATCUT", "shader $name ${problem ?: "ok"}".replace('\n', ' '))
                if (problem != null) bad += "$name: $problem"
            }
        } finally {
            EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT)
            EGL14.eglDestroySurface(display, surface)
            EGL14.eglDestroyContext(display, context)
        }
        assertTrue(bad.joinToString(" ; "), bad.isEmpty())
    }

    /** Null when the two compile and link, else what the driver says. */
    private fun build(vertex: String, fragment: String): String? {
        val program = GLES20.glCreateProgram()
        val status = IntArray(1)
        for ((type, source) in listOf(GLES20.GL_VERTEX_SHADER to vertex, GLES20.GL_FRAGMENT_SHADER to fragment)) {
            val shader = GLES20.glCreateShader(type)
            GLES20.glShaderSource(shader, source)
            GLES20.glCompileShader(shader)
            GLES20.glGetShaderiv(shader, GLES20.GL_COMPILE_STATUS, status, 0)
            if (status[0] == 0) return GLES20.glGetShaderInfoLog(shader).trim().ifEmpty { "does not compile (no message)" }
            GLES20.glAttachShader(program, shader)
        }
        GLES20.glLinkProgram(program)
        GLES20.glGetProgramiv(program, GLES20.GL_LINK_STATUS, status, 0)
        return if (status[0] == 0) GLES20.glGetProgramInfoLog(program).trim().ifEmpty { "does not link (no message)" } else null
    }
}
