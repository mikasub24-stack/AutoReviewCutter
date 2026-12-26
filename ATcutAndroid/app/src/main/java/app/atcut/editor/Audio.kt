package app.atcut.editor

import android.content.Context
import android.media.AudioFormat
import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaFormat
import android.net.Uri
import java.nio.ByteOrder
import java.util.concurrent.CancellationException
import kotlin.math.sqrt

/* Listens to a recording, to find where nothing is said. */
object Audio {
    /** Loudness (RMS, 0..1) of every [windowMs] of the sound between [fromMs] and [toMs]. Blocking. */
    fun levels(context: Context, uri: String, fromMs: Long, toMs: Long, windowMs: Int, cancelled: () -> Boolean = { false }): FloatArray {
        val extractor = MediaExtractor()
        var codec: MediaCodec? = null
        try {
            extractor.setDataSource(context, Uri.parse(uri), null)
            val track = (0 until extractor.trackCount).firstOrNull { extractor.getTrackFormat(it).getString(MediaFormat.KEY_MIME)?.startsWith("audio/") == true }
                ?: return FloatArray(0)
            val format = extractor.getTrackFormat(track)
            val mime = format.getString(MediaFormat.KEY_MIME) ?: return FloatArray(0)
            extractor.selectTrack(track)
            extractor.seekTo(fromMs * 1000, MediaExtractor.SEEK_TO_PREVIOUS_SYNC)
            val decoder = MediaCodec.createDecoderByType(mime)
            codec = decoder
            decoder.configure(format, null, null, 0)
            decoder.start()
            val windows = ((toMs - fromMs) / windowMs).toInt().coerceAtLeast(0)
            val sums = DoubleArray(windows)
            val counts = IntArray(windows)
            var rate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE)
            var channels = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
            var isFloat = false
            val info = MediaCodec.BufferInfo()
            var inputDone = false
            var idle = 0
            while (idle < 500) {
                if (cancelled()) throw CancellationException()
                if (!inputDone) {
                    val i = decoder.dequeueInputBuffer(10_000)
                    if (i >= 0) {
                        val size = extractor.readSampleData(decoder.getInputBuffer(i)!!, 0)
                        if (size < 0 || extractor.sampleTime > toMs * 1000) {
                            decoder.queueInputBuffer(i, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM)
                            inputDone = true
                        } else {
                            decoder.queueInputBuffer(i, 0, size, extractor.sampleTime, 0)
                            extractor.advance()
                        }
                    }
                }
                val o = decoder.dequeueOutputBuffer(info, 10_000)
                if (o == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    val f = decoder.outputFormat
                    rate = f.getInteger(MediaFormat.KEY_SAMPLE_RATE)
                    channels = f.getInteger(MediaFormat.KEY_CHANNEL_COUNT)
                    isFloat = f.containsKey(MediaFormat.KEY_PCM_ENCODING) && f.getInteger(MediaFormat.KEY_PCM_ENCODING) == AudioFormat.ENCODING_PCM_FLOAT
                } else if (o >= 0) {
                    idle = 0
                    val buffer = decoder.getOutputBuffer(o)!!
                    buffer.position(info.offset)
                    buffer.limit(info.offset + info.size)
                    val startMs = info.presentationTimeUs / 1000
                    val view = buffer.slice().order(ByteOrder.nativeOrder())
                    val shorts = if (isFloat) null else view.asShortBuffer()
                    val floats = if (isFloat) view.asFloatBuffer() else null
                    val total = shorts?.limit() ?: floats!!.limit()
                    val perFrame = channels.coerceAtLeast(1)
                    // Every fourth frame is plenty to hear whether someone speaks.
                    var k = 0
                    while (k < total) {
                        val v = shorts?.let { it.get(k) / 32768f } ?: floats!!.get(k)
                        val ms = startMs + (k / perFrame) * 1000L / rate
                        val w = (ms - fromMs) / windowMs
                        if (ms >= fromMs && w < windows) {
                            sums[w.toInt()] += (v * v).toDouble()
                            counts[w.toInt()]++
                        }
                        k += perFrame * 4
                    }
                    decoder.releaseOutputBuffer(o, false)
                    if (info.flags and MediaCodec.BUFFER_FLAG_END_OF_STREAM != 0) break
                } else if (inputDone) {
                    idle++
                }
            }
            return FloatArray(windows) { if (counts[it] == 0) 0f else sqrt(sums[it] / counts[it]).toFloat() }
        } finally {
            codec?.release()
            extractor.release()
        }
    }
}
