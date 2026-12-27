package app.atcut.editor

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.spec.X509EncodedKeySpec
import java.text.SimpleDateFormat
import java.util.Base64
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.UUID
import java.util.zip.CRC32
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/*
 * Speech to text and text to speech through CapCut's servers, ported from the desktop app's capcut_tts_api.
 * This is not an official API: it can change or be blocked at any time, and the audio leaves the phone.
 */

class CapCutException(message: String) : IOException(message)

data class Voice(val name: String, val type: String, val resource: String, val language: String)

/** A short line in the voice's own language, to hear it by. */
fun voiceSample(language: String): String = when (language.take(2)) {
    "vi" -> "Xin chào, đây là giọng đọc của tôi."
    "zh" -> "你好，这是我的声音。"
    "ja" -> "こんにちは、これが私の声です。"
    "es" -> "Hola, así suena mi voz."
    "pt" -> "Olá, é assim que soa a minha voz."
    "fr" -> "Bonjour, voici comment sonne ma voix."
    "de" -> "Hallo, so klingt meine Stimme."
    "th" -> "สวัสดี นี่คือเสียงของฉัน"
    "id" -> "Halo, beginilah suara saya."
    else -> "Hello, this is how my voice sounds."
}

class CapCut(private val cancelled: () -> Boolean = { false }) {
    private var host = 0

    // ----- public

    /** Lines of speech found in [audio] (mp3 or m4a). Times are milliseconds from the start of the file. */
    fun transcribe(audio: File, language: String, progress: (Int) -> Unit = {}): List<Cap> {
        progress(5)
        val upload = upload(audio)
        progress(45)
        val capJson = JSONObject()
            .put("adjust_endtime", 200).put("audio", upload.vid).put("audio_type", "vid").put("caption_type", 0)
            .put("client_request_id", uuid()).put("duration", upload.durationMs).put("enable_cache", true).put("enter_from", "asr")
            .put("language", language).put("max_lines", 1).put("md5", upload.md5)
            .put("pack_options", JSONObject().put("need_attribute", true))
            .put("songs_info", JSONArray().put(JSONObject().put("end_time", upload.durationMs - 10.334).put("id", "").put("start_time", 0)))
            .put("translation_language", "vi-VN").put("use_translation", false).put("words_per_line", 15)
        val body = task("cc_audio_subtitle_asr", JSONObject().put("cap_json", capJson).toString())
            .put("bind_id", uuid().uppercase(Locale.ROOT)).put("can_queue", true).put("enter_from", "asr")
        val babi = babi("editor-elements-captions-subtitle_recognition", "subtitle_recognition")
        val created = post("/lv/v1/common_task/new", query(babi, region = true), body.toString(), appid = false)
        val (id, token, bind) = taskIds(created)
        progress(55)
        val done = waitFor(id, token, bind, appid = false, timeoutMs = 420_000) { t ->
            val status = t.optString("status").lowercase(Locale.ROOT)
            if (status in FAILED) throw CapCutException("task $status")
            val found = findUtterances(t.opt("payload"), 0)
            if (found != null && status !in WAITING) found else if (status in DONE) throw CapCutException("no sentences in the answer") else null
        }
        progress(100)
        return parseUtterances(done)
    }

    /** MP3 (or WAV) bytes of [text] read by [voice]. */
    fun speak(text: String, voice: Voice, rate: Float = 1f): ByteArray {
        // Microsoft's voices are in the list too, but CapCut will not read them.
        if (EdgeVoice.reads(voice.type)) return EdgeVoice(cancelled).speak(text, voice.type, rate)
        val ssml = "<speak version=\"1.0\" xmlns=\"http://www.w3.org/2001/10/synthesis\" xml:lang=\"en-US\">\n" +
            "    <voice name=\"${voice.type}\" mock_tone_info=\"\" platform=\"sami\" resource_id=\"${voice.resource}\" emotion=\"\" emotion_scale=\"0\" style=\"\" role=\"\" " +
            "moyin_emotion=\"\" is_clone_tone=\"false\" need_subtitle_timestamp=\"false\">\n" +
            "        <prosody rate=\"$rate\">${xml(text)}</prosody>\n    </voice>\n</speak>"
        val extra = "{\"benefit_info\":{}}"
        val babi = babi("editor-feature-text_to_speech", "text_to_speech")
        val sign = rsa("appid:${DEVICE.getValue("aid")}&did:${DEVICE.getValue("device_id")}&creditDisable:false&ssml:${md5(ssml)}&extraInfo:$extra")
        val payload = JSONObject().put("audio_format", "mp3").put("babi_param", babi).put("credit_disable", false).put("extra_info", extra)
            .put("need_merge_voice", false).put("need_subtitle_timestamp", false).put("scene", "text_to_speech").put("ssml", ssml).put("sign", sign)
        val body = task("sami_text_to_speech", payload.toString()).put("bind_id", uuid()).put("can_queue", true).put("enter_from", "text_to_speech")
        val created = post("/lv/v1/common_task/new", query(babi, region = true), body.toString(), appid = true)
        val (id, token, bind) = taskIds(created)
        val url = findAudioUrl(created) ?: waitFor(id, token, bind, appid = true, key = "sami_text_to_speech", timeoutMs = 120_000) { t ->
            val status = t.optString("status").lowercase(Locale.ROOT)
            if (status in FAILED) throw CapCutException("task $status ${t.optString("err_msg")}")
            findAudioUrl(t)
        }
        val audio = http("GET", url, mapOf("User-Agent" to "Mozilla/5.0"), null)
        if (audio.size < 300) throw CapCutException("voice file is empty")
        return audio
    }

    // ----- tasks

    private fun task(key: String, payload: String) = JSONObject().put(
        "tasks",
        JSONArray().put(JSONObject().put("context", uuid()).put("payload", payload).put("req_key", key).put("task_version", "v3")),
    )

    private fun babi(detail: String, key: String) = JSONObject().put("feature_entrance", "editor").put("feature_entrance_detail", detail)
        .put("feature_key", key).put("scenario", "video_editor").toString()

    private fun taskIds(response: JSONObject): Triple<String, String, String> {
        val first = response.optJSONObject("data")?.optJSONArray("tasks")?.optJSONObject(0)
            ?: throw CapCutException("request refused: ${response.toString().take(200)}")
        val id = first.optString("id")
        val token = first.optString("token")
        if (id.isEmpty() || token.isEmpty()) throw CapCutException("request refused: ${first.toString().take(200)}")
        return Triple(id, token, first.optString("bind_id"))
    }

    private fun <T> waitFor(id: String, token: String, bind: String, appid: Boolean, key: String = "cc_audio_subtitle_asr", timeoutMs: Long, read: (JSONObject) -> T?): T {
        val end = System.currentTimeMillis() + timeoutMs
        var polls = 0
        var slowed = 0
        while (System.currentTimeMillis() < end) {
            pause(longArrayOf(1500, 2500, 3000, 4000, 5000, 6000)[minOf(polls++, 5)])
            val body = JSONObject().put(
                "tasks",
                JSONArray().put(JSONObject().put("bind_id", bind).put("id", id).put("req_key", key).put("task_version", "v3").put("token", token)),
            )
            val answer = try {
                post("/lv/v1/common_task/query", query(null, region = false), body.toString(), appid)
            } catch (e: CapCutException) {
                // 3100 / 429: asked too often. Rest, then ask about the same task again.
                if (slowed < 5 && (e.message!!.contains("3100") || e.message!!.contains("429"))) {
                    pause(8000L * ++slowed)
                    continue
                }
                throw e
            }
            val task = answer.optJSONObject("data")?.optJSONArray("tasks")?.optJSONObject(0) ?: continue
            read(task)?.let { return it }
        }
        throw CapCutException("no result after ${timeoutMs / 1000} s")
    }

    // ----- upload

    private class Uploaded(val vid: String, val md5: String, val durationMs: Long)

    private fun upload(file: File): Uploaded {
        val data = file.readBytes()
        val crc = CRC32().apply { update(data) }.value.toString(16).padStart(8, '0')
        val sign = post("/lv/v1/upload_sign", query(null, region = false), "{\"biz\":\"cc_pc_text_recognize\",\"key_version\":\"v5\"}", appid = true)
        val c = sign.optJSONObject("data") ?: throw CapCutException("upload refused: ${sign.toString().take(200)}")
        val creds = Credentials(c.getString("access_key_id"), c.getString("secret_access_key"), c.getString("session_token"))
        val domain = c.getString("domain")
        val space = encode(c.getString("space_name"))
        val applyUrl = "https://$domain/top/v1?Action=ApplyUploadInner&SpaceName=$space&UseQuic=false&Version=2020-11-19&device_platform=win"
        val apply = json(http("GET", applyUrl, vodHeaders("GET", applyUrl, ByteArray(0), creds), null), "apply upload")
        val node = apply.getJSONObject("Result").getJSONObject("InnerUploadAddress").getJSONArray("UploadNodes").getJSONObject(0)
        val store = node.getJSONArray("StoreInfos").getJSONObject(0)
        val base = "https://${node.getString("UploadHost")}/upload/v1/${store.getString("StoreUri")}"
        val uploadId = encode(store.getString("UploadID"))
        val auth = store.getString("Auth")
        check(json(http("POST", "$base?uploadid=$uploadId&part_number=0&phase=transfer", binaryHeaders(auth, crc), data, 300_000), "send audio"))
        check(json(http("POST", "$base?uploadmode=part&phase=finish&uploadid=$uploadId", binaryHeaders(auth, ""), "0:$crc".toByteArray()), "finish upload"))
        val commitUrl = "https://$domain/top/v1?Action=CommitUploadInner&SpaceName=$space&Version=2020-11-19&device_platform=win"
        val commitBody = JSONObject()
            .put("Functions", JSONArray().put(JSONObject().put("Input", JSONObject().put("SnapshotTime", 0.0)).put("Name", "Snapshot")))
            .put("SessionKey", node.getString("SessionKey")).toString().toByteArray()
        val commit = json(http("POST", commitUrl, vodHeaders("POST", commitUrl, commitBody, creds), commitBody, 120_000), "commit upload")
        val result = commit.getJSONObject("Result").getJSONArray("Results").getJSONObject(0)
        val meta = result.optJSONObject("VideoMeta") ?: JSONObject()
        val vid = result.optString("Vid").ifEmpty { node.optString("Vid") }
        val duration = (meta.optDouble("Duration", 0.0) * 1000).toLong()
        return Uploaded(vid, meta.optString("Md5").ifEmpty { md5(data) }, if (duration > 0) duration else 10_000)
    }

    private fun check(response: JSONObject) {
        // The store answers {"code": 2000, ...} or {"success": 0} when a step worked.
        val code = response.optInt("code", 2000)
        if (code != 2000 && code != 0) throw CapCutException("upload: ${response.toString().take(200)}")
    }

    private class Credentials(val id: String, val secret: String, val token: String)

    private fun vodHeaders(method: String, url: String, body: ByteArray, c: Credentials): Map<String, String> {
        val now = Date()
        fun utc(pattern: String) = SimpleDateFormat(pattern, Locale.US).apply { timeZone = TimeZone.getTimeZone("UTC") }.format(now)
        val amz = utc("yyyyMMdd'T'HHmmss'Z'")
        val day = amz.substring(0, 8)
        val parsed = URL(url)
        val pairs = (parsed.query ?: "").split('&').filter { it.isNotEmpty() }.map { it.substringBefore('=') to it.substringAfter('=', "") }
        val canonicalQuery = pairs.sortedWith(compareBy({ it.first }, { it.second })).joinToString("&") { "${it.first}=${it.second}" }
        val signed = "x-amz-date;x-amz-security-token"
        val canonical = listOf(method, parsed.path, canonicalQuery, "x-amz-date:$amz\nx-amz-security-token:${c.token}\n", signed, sha256(body)).joinToString("\n")
        val scope = "$day/$REGION/vod/aws4_request"
        val toSign = listOf("AWS4-HMAC-SHA256", amz, scope, sha256(canonical.toByteArray())).joinToString("\n")
        var key = hmac("AWS4${c.secret}".toByteArray(), day)
        key = hmac(key, REGION)
        key = hmac(key, "vod")
        key = hmac(key, "aws4_request")
        val signature = hex(hmac(key, toSign))
        return commonVodHeaders() + mapOf(
            "Authorization" to "AWS4-HMAC-SHA256 Credential=${c.id}/$scope, SignedHeaders=$signed, Signature=$signature",
            "X-Amz-Date" to amz, "X-Amz-Expires" to "31536000", "X-Amz-Security-Token" to c.token,
        )
    }

    private fun binaryHeaders(auth: String, crc: String): Map<String, String> {
        val h = commonVodHeaders() + ("Authorization" to auth)
        return if (crc.isEmpty()) h else h + ("X-Upload-Content-CRC32" to crc)
    }

    private fun commonVodHeaders() = mapOf(
        "User-Agent" to "BDFileUpload(${System.currentTimeMillis()})",
        "store-country-code" to DEVICE.getValue("loc").lowercase(Locale.ROOT), "store-country-code-src" to "did",
        "is-dispatch-us-ttp" to "0", "is-app-region-us-ttp" to "0",
        "tdid" to DEVICE.getValue("tdid"), "pf" to DEVICE.getValue("pf"),
    )

    // ----- signed API calls

    private fun query(babi: String?, region: Boolean): String {
        val keys = mutableListOf("app_name", "device_type", "os_version", "channel", "version_name", "device_brand", "device_id", "iid", "version_code", "device_platform", "aid")
        if (region) keys += "region"
        val parts = keys.map { "$it=${encode(DEVICE.getValue(it))}" }.toMutableList()
        if (babi != null) parts += "babi_param=${encode(babi)}"
        return parts.joinToString("&")
    }

    private fun post(path: String, query: String, body: String, appid: Boolean): JSONObject {
        var last: IOException? = null
        repeat(HOSTS.size) {
            val base = "https://${HOSTS[host]}$path"
            val now = (System.currentTimeMillis() / 1000).toString()
            val d = DEVICE
            val headers = mutableMapOf(
                "content-type" to "application/json", "appvr" to d.getValue("appvr"), "ch" to d.getValue("channel"),
                "device-time" to now, "lan" to d.getValue("lan"), "loc" to d.getValue("loc"), "pf" to d.getValue("pf"), "sign-ver" to "1",
                "tdid" to d.getValue("tdid"), "x-ss-stub" to md5(body), "x-ss-dp" to d.getValue("aid"), "x-khronos" to now,
                "x-tt-trace-id" to uuid().replace("-", "").let { s -> "00-$s-${s.substring(0, 16)}-01" },
                "user-agent" to "Cronet/TTNetVersion:1d7cc3b1 2025-07-16 QuicVersion:52c2b40d 2025-04-03",
                "store-country-code" to d.getValue("loc").lowercase(Locale.ROOT), "store-country-code-src" to "did",
                "is-dispatch-us-ttp" to "0", "is-app-region-us-ttp" to "0",
                "sign" to md5("9e2c|${base.takeLast(7)}|${d.getValue("pf")}|${d.getValue("appvr")}|$now|${d.getValue("tdid")}|11ac"),
            )
            if (appid) {
                headers["app-sdk-version"] = d.getValue("appvr")
                headers["appid"] = d.getValue("aid")
            }
            try {
                val answer = json(http("POST", "$base?$query", headers, body.toByteArray()), path.substringAfterLast('/'))
                val ret = answer.opt("ret")?.toString() ?: "0"
                if (ret != "0" && ret.isNotEmpty()) throw CapCutException("CapCut $ret: ${answer.optString("errmsg").take(160)}")
                return answer
            } catch (e: CapCutException) {
                throw e
            } catch (e: IOException) {
                last = e
                host = (host + 1) % HOSTS.size
            }
        }
        throw CapCutException("cannot reach CapCut: ${last?.message}")
    }

    private fun http(method: String, url: String, headers: Map<String, String>, body: ByteArray?, timeoutMs: Int = 60_000): ByteArray {
        if (cancelled()) throw CapCutException("cancelled")
        val c = URL(url).openConnection() as HttpURLConnection
        try {
            c.requestMethod = method
            c.connectTimeout = 15_000
            c.readTimeout = timeoutMs
            headers.forEach { (k, v) -> c.setRequestProperty(k, v) }
            if (body != null) {
                c.doOutput = true
                c.setFixedLengthStreamingMode(body.size)
                c.outputStream.use { out ->
                    var at = 0
                    while (at < body.size) {
                        if (cancelled()) throw CapCutException("cancelled")
                        val n = minOf(32 * 1024, body.size - at)
                        out.write(body, at, n)
                        at += n
                    }
                }
            }
            val code = c.responseCode
            if (code >= 400) throw CapCutException("HTTP $code ${c.errorStream?.readBytes()?.decodeToString()?.take(200) ?: ""}")
            return c.inputStream.use { it.readBytes() }
        } finally {
            c.disconnect()
        }
    }

    private fun json(bytes: ByteArray, what: String): JSONObject = try {
        JSONObject(bytes.decodeToString())
    } catch (e: org.json.JSONException) {
        throw CapCutException("$what: unexpected answer ${bytes.decodeToString().take(120)}")
    }

    private fun pause(ms: Long) {
        val end = System.currentTimeMillis() + ms
        while (System.currentTimeMillis() < end) {
            if (cancelled()) throw CapCutException("cancelled")
            Thread.sleep(100)
        }
    }

    companion object {
        private val HOSTS = listOf("editor-api-sg.capcutapi.com", "edit-api-sg.capcut.com")
        private const val REGION = "sdwdmwlll"
        private const val PUBLIC_KEY = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAmTd34Lw4b7IuldSXh/zYCMla+ITdGG5TeWz6ad+OySd4r+IrY45AoqrYUxhQ2dl+7z+i7r/5vEa8rr39BYfB8AGMQLmZA8HmgpWBsqrn/V6daUALkKnkLb70Fn32CJigIuGXAYqxUdGuI340aC+0v5Es3puJsHyzf01/AelE4Cdc6bZhQrASJLBh8R3BQToYClmDVSDUQk28o8sl/guAZ4n303Vj+6Siv1HayPCdV6kpVVnMBAG4+umUbwGmn132N3fgpzLarFF3XyWmS1zhD/J07iM/rP8GDO9IskHNHd2phrO0G6KzrcFAnTBHjVv+hCBEfzN/no3FNA9AuC36mwIDAQAB"
        private val DEVICE = mapOf(
            "aid" to "359289",
            "app_name" to "CapCut",
            "appvr" to "8.7.0",
            "version_name" to "8.7.0",
            "version_code" to "8.7.0",
            "channel" to "capcutpc_google",
            "device_platform" to "mac",
            "device_type" to "MacBookPro17,4",
            "device_brand" to "MacBookPro17,4",
            "os_version" to "15.7.4",
            "device_id" to "76471456455646328721",
            "iid" to "76471456455646328721",
            "region" to "VN",
            "loc" to "VN",
            "lan" to "vi-VN",
            "pf" to "3",
            "tdid" to "76471456455646328721",
        )
        private val DONE = setOf("success", "succeed", "succeeded", "finished", "done", "completed", "complete", "ok")
        private val FAILED = setOf("failed", "fail", "error", "canceled", "cancelled", "timeout", "expired", "rejected")
        private val WAITING = setOf("pending", "running", "queued", "processing", "waiting")

        private fun uuid() = UUID.randomUUID().toString()
        private fun encode(s: String) = URLEncoder.encode(s, "UTF-8")
        fun hex(b: ByteArray) = b.joinToString("") { "%02x".format(it.toInt() and 255) }
        fun md5(s: String) = md5(s.toByteArray())
        fun md5(b: ByteArray) = hex(MessageDigest.getInstance("MD5").digest(b))
        fun sha256(b: ByteArray) = hex(MessageDigest.getInstance("SHA-256").digest(b))
        private fun hmac(key: ByteArray, message: String): ByteArray =
            Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(key, "HmacSHA256")) }.doFinal(message.toByteArray())

        private fun rsa(message: String): String {
            val key = KeyFactory.getInstance("RSA").generatePublic(X509EncodedKeySpec(Base64.getDecoder().decode(PUBLIC_KEY)))
            val cipher = Cipher.getInstance("RSA/ECB/PKCS1Padding").apply { init(Cipher.ENCRYPT_MODE, key) }
            return Base64.getEncoder().encodeToString(cipher.doFinal(message.toByteArray()))
        }

        private fun xml(s: String) = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;").replace("'", "&apos;")

        /** The sentence list can sit anywhere in the answer, often inside a JSON string. */
        fun findUtterances(value: Any?, depth: Int): JSONArray? {
            if (depth > 4) return null
            if (value is String) {
                val t = value.trim()
                return when {
                    t.startsWith("{") -> runCatching { findUtterances(JSONObject(t), depth) }.getOrNull()
                    else -> null
                }
            }
            if (value is JSONObject) {
                value.optJSONArray("utterances")?.let { return it }
                for (k in value.keys()) findUtterances(value.opt(k), depth + 1)?.let { return it }
            }
            if (value is JSONArray) for (i in 0 until value.length()) findUtterances(value.opt(i), depth + 1)?.let { return it }
            return null
        }

        fun parseUtterances(list: JSONArray): List<Cap> = (0 until list.length()).mapNotNull { i ->
            val u = list.optJSONObject(i) ?: return@mapNotNull null
            val text = u.optString("text").trim()
            val start = u.optLong("start_time")
            val end = u.optLong("end_time")
            if (text.isEmpty() || end <= start) return@mapNotNull null
            val words = u.optJSONArray("words")?.let { w ->
                (0 until w.length()).mapNotNull { j ->
                    val o = w.optJSONObject(j) ?: return@mapNotNull null
                    val t = o.optString("text").trim()
                    if (t.isEmpty()) null else Word(o.optLong("start_time"), o.optLong("end_time"), t)
                }
            }.orEmpty()
            Cap(start, end, text, words)
        }

        /** First link in the answer that looks like the voice file (nested JSON strings included). */
        fun findAudioUrl(value: Any?): String? {
            var best: Pair<Int, String>? = null
            fun walk(v: Any?, path: String, depth: Int) {
                if (depth > 8) return
                when (v) {
                    is JSONObject -> for (k in v.keys()) walk(v.opt(k), "$path.$k", depth + 1)
                    is JSONArray -> for (i in 0 until v.length()) walk(v.opt(i), path, depth + 1)
                    is String -> {
                        val t = v.trim()
                        if (t.startsWith("{")) runCatching { walk(JSONObject(t), path, depth + 1) }
                        else if (t.startsWith("[")) runCatching { walk(JSONArray(t), path, depth + 1) }
                        else if (t.startsWith("http")) {
                            val p = path.lowercase(Locale.ROOT)
                            var score = 0
                            if ("audio" in p) score += 3
                            if (Regex("\\.(mp3|wav|m4a|aac|ogg)|audio", RegexOption.IGNORE_CASE).containsMatchIn(t)) score += 3
                            if ("url" in p) score += 1
                            if (listOf("cover", "image", "icon", "avatar").any { it in p }) score -= 6
                            if (score > (best?.first ?: 0)) best = score to t
                        }
                    }
                }
            }
            walk(value, "", 0)
            return best?.second
        }
    }
}
