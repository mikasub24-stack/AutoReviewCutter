# -*- coding: utf-8 -*-
"""Ngon ngu cua «Trinh doc van ban»: danh sach giong Microsoft theo ngon ngu, nhan giong, van ban mau, nhan dang chu viet cua van ban.
Ten giong trong STATIC la ten THAT cua Microsoft (Edge online / Azure Neural), da doi chieu voi danh sach cong bo cua thu vien edge-tts.
Danh sach that dang chay co the nhieu hon / khac di (Microsoft them bot giong theo thoi gian): nut «Lam moi danh sach giong» trong tab tai
danh sach hien hanh tu Microsoft va luu lai; khi co danh sach tai ve thi dung no thay cho STATIC."""
import unicodedata

# ---------------------------------------------------------------- giong co san: "<locale>: Ten.gioi_tinh ..."  (ShortName day du = <locale>-<Ten>Neural)
_STATIC = """
vi-VN: HoaiMy.f NamMinh.m
en-US: Aria.f Jenny.f Michelle.f Guy.m Christopher.m Eric.m Roger.m Steffan.m
en-GB: Sonia.f Libby.f Ryan.m Thomas.m
en-AU: Natasha.f William.m
en-CA: Clara.f Liam.m
en-IN: Neerja.f Prabhat.m
en-IE: Emily.f Connor.m
en-NZ: Molly.f Mitchell.m
en-SG: Luna.f Wayne.m
en-ZA: Leah.f Luke.m
en-PH: Rosa.f James.m
en-HK: Yan.f Sam.m
zh-CN: Xiaoxiao.f Xiaoyi.f Yunjian.m Yunxi.m Yunxia.m Yunyang.m liaoning-Xiaobei.f shaanxi-Xiaoni.f
zh-TW: HsiaoChen.f HsiaoYu.f YunJhe.m
zh-HK: HiuMaan.f HiuGaai.f WanLung.m
ja-JP: Nanami.f Keita.m
ko-KR: SunHi.f InJoon.m
th-TH: Premwadee.f Niwat.m
id-ID: Gadis.f Ardi.m
ms-MY: Yasmin.f Osman.m
fil-PH: Blessica.f Angelo.m
km-KH: Sreymom.f Piseth.m
lo-LA: Keomany.f Chanthavong.m
my-MM: Nilar.f Thiha.m
hi-IN: Swara.f Madhur.m
bn-IN: Tanishaa.f Bashkar.m
bn-BD: Nabanita.f Pradeep.m
ta-IN: Pallavi.f Valluvar.m
te-IN: Shruti.f Mohan.m
mr-IN: Aarohi.f Manohar.m
gu-IN: Dhwani.f Niranjan.m
kn-IN: Sapna.f Gagan.m
ml-IN: Sobhana.f Midhun.m
ur-PK: Uzma.f Asad.m
ne-NP: Hemkala.f Sagar.m
si-LK: Thilini.f Sameera.m
ar-SA: Zariyah.f Hamed.m
ar-EG: Salma.f Shakir.m
ar-AE: Fatima.f Hamdan.m
ar-MA: Mouna.f Jamal.m
ar-IQ: Rana.f Bassel.m
ar-JO: Sana.f Taim.m
ar-LB: Layla.f Rami.m
ar-KW: Noura.f Fahed.m
ar-QA: Amal.f Moaz.m
fa-IR: Dilara.f Farid.m
he-IL: Hila.f Avri.m
tr-TR: Emel.f Ahmet.m
az-AZ: Banu.f Babek.m
kk-KZ: Aigul.f Daulet.m
uz-UZ: Madina.f Sardor.m
mn-MN: Yesui.f Bataa.m
ka-GE: Eka.f Giorgi.m
ru-RU: Svetlana.f Dmitry.m
uk-UA: Polina.f Ostap.m
bg-BG: Kalina.f Borislav.m
sr-RS: Sophie.f Nicholas.m
hr-HR: Gabrijela.f Srecko.m
sk-SK: Viktoria.f Lukas.m
sl-SI: Petra.f Rok.m
cs-CZ: Vlasta.f Antonin.m
pl-PL: Zofia.f Marek.m
hu-HU: Noemi.f Tamas.m
ro-RO: Alina.f Emil.m
el-GR: Athina.f Nestoras.m
fr-FR: Denise.f Eloise.f Henri.m
fr-CA: Sylvie.f Antoine.m Jean.m
fr-BE: Charline.f Gerard.m
fr-CH: Ariane.f Fabrice.m
de-DE: Katja.f Amala.f Conrad.m Killian.m
de-AT: Ingrid.f Jonas.m
de-CH: Leni.f Jan.m
es-ES: Elvira.f Alvaro.m
es-MX: Dalia.f Jorge.m
es-AR: Elena.f Tomas.m
es-CO: Salome.f Gonzalo.m
es-US: Paloma.f Alonso.m
es-CL: Catalina.f Lorenzo.m
es-PE: Camila.f Alex.m
es-VE: Paola.f Sebastian.m
es-UY: Valentina.f Mateo.m
pt-BR: Francisca.f Antonio.m
pt-PT: Raquel.f Duarte.m
it-IT: Elsa.f Isabella.f Diego.m
nl-NL: Colette.f Fenna.f Maarten.m
nl-BE: Dena.f Arnaud.m
sv-SE: Sofie.f Mattias.m
nb-NO: Pernille.f Finn.m
da-DK: Christel.f Jeppe.m
fi-FI: Noora.f Harri.m
et-EE: Anu.f Kert.m
lv-LV: Everita.f Nils.m
lt-LT: Ona.f Leonas.m
is-IS: Gudrun.f Gunnar.m
ga-IE: Orla.f Colm.m
cy-GB: Nia.f Aled.m
ca-ES: Joana.f Enric.m
gl-ES: Sabela.f Roi.m
mk-MK: Marija.f Aleksandar.m
sq-AL: Anila.f Ilir.m
bs-BA: Vesna.f Goran.m
mt-MT: Grace.f Joseph.m
af-ZA: Adri.f Willem.m
am-ET: Mekdes.f Ameha.m
sw-KE: Zuri.f Rafiki.m
so-SO: Ubax.f Muuse.m
zu-ZA: Thando.f Themba.m
jv-ID: Siti.f Dimas.m
su-ID: Tuti.f Jajang.m
ps-AF: Latifa.f GulNawaz.m
"""


def _parse_static():
    out = []
    for line in _STATIC.strip().splitlines():
        loc, _, names = line.partition(":")
        for tok in names.split():
            nm, g = tok.rsplit(".", 1)
            out.append(("%s-%sNeural" % (loc.strip(), nm), g))
    return out


STATIC = _parse_static()                     # [(ShortName, 'f'|'m')]

# ---------------------------------------------------------------- ten ngon ngu (nhom): khoa -> nhan hien thi
LANG_NAMES = {
    "vi": "Tiếng Việt", "en": "Tiếng Anh (English)",
    "zh-CN": "Tiếng Trung — Phổ thông, Trung Quốc (中文)", "zh-TW": "Tiếng Trung — Đài Loan (國語)",
    "zh-HK": "Tiếng Quảng Đông — Hồng Kông (粵語)", "yue-CN": "Tiếng Quảng Đông (粵語)", "wuu-CN": "Tiếng Ngô — Thượng Hải (吴语)",
    "ja": "Tiếng Nhật (日本語)", "ko": "Tiếng Hàn (한국어)", "th": "Tiếng Thái (ไทย)", "id": "Tiếng Indonesia (Bahasa Indonesia)",
    "ms": "Tiếng Mã Lai (Bahasa Melayu)", "fil": "Tiếng Philippines (Filipino)", "km": "Tiếng Khmer (ខ្មែរ)", "lo": "Tiếng Lào (ລາວ)",
    "my": "Tiếng Myanmar (မြန်မာ)", "hi": "Tiếng Hindi (हिन्दी)", "bn": "Tiếng Bengal (বাংলা)", "ta": "Tiếng Tamil (தமிழ்)",
    "te": "Tiếng Telugu (తెలుగు)", "mr": "Tiếng Marathi (मराठी)", "gu": "Tiếng Gujarati (ગુજરાતી)", "kn": "Tiếng Kannada (ಕನ್ನಡ)",
    "ml": "Tiếng Malayalam (മലയാളം)", "ur": "Tiếng Urdu (اردو)", "ne": "Tiếng Nepal (नेपाली)", "si": "Tiếng Sinhala (සිංහල)",
    "ar": "Tiếng Ả Rập (العربية)", "fa": "Tiếng Ba Tư (فارسی)", "he": "Tiếng Do Thái (עברית)", "tr": "Tiếng Thổ Nhĩ Kỳ (Türkçe)",
    "az": "Tiếng Azerbaijan", "kk": "Tiếng Kazakh", "uz": "Tiếng Uzbek", "mn": "Tiếng Mông Cổ", "ka": "Tiếng Gruzia",
    "ru": "Tiếng Nga (Русский)", "uk": "Tiếng Ukraina (Українська)", "bg": "Tiếng Bulgaria (Български)", "sr": "Tiếng Serbia",
    "hr": "Tiếng Croatia (Hrvatski)", "sk": "Tiếng Slovakia (Slovenčina)", "sl": "Tiếng Slovenia (Slovenščina)", "cs": "Tiếng Séc (Čeština)",
    "pl": "Tiếng Ba Lan (Polski)", "hu": "Tiếng Hungary (Magyar)", "ro": "Tiếng Romania (Română)", "el": "Tiếng Hy Lạp (Ελληνικά)",
    "fr": "Tiếng Pháp (Français)", "de": "Tiếng Đức (Deutsch)", "es": "Tiếng Tây Ban Nha (Español)", "pt": "Tiếng Bồ Đào Nha (Português)",
    "it": "Tiếng Ý (Italiano)", "nl": "Tiếng Hà Lan (Nederlands)", "sv": "Tiếng Thụy Điển (Svenska)", "nb": "Tiếng Na Uy (Norsk)",
    "da": "Tiếng Đan Mạch (Dansk)", "fi": "Tiếng Phần Lan (Suomi)", "et": "Tiếng Estonia (Eesti)", "lv": "Tiếng Latvia (Latviešu)",
    "lt": "Tiếng Litva (Lietuvių)", "is": "Tiếng Iceland (Íslenska)", "ga": "Tiếng Ireland (Gaeilge)", "cy": "Tiếng Wales (Cymraeg)",
    "ca": "Tiếng Catalan (Català)", "gl": "Tiếng Galicia (Galego)", "eu": "Tiếng Basque (Euskara)", "mk": "Tiếng Macedonia", "sq": "Tiếng Albania (Shqip)",
    "bs": "Tiếng Bosnia", "mt": "Tiếng Malta (Malti)", "af": "Tiếng Afrikaans", "am": "Tiếng Amharic (አማርኛ)", "sw": "Tiếng Swahili (Kiswahili)",
    "so": "Tiếng Somali", "zu": "Tiếng Zulu (isiZulu)", "jv": "Tiếng Java (Basa Jawa)", "su": "Tiếng Sunda (Basa Sunda)", "ps": "Tiếng Pashto (پښتو)",
    "hy": "Tiếng Armenia (Հայերեն)",
}
PRIORITY = ["vi", "en", "zh-CN", "zh-TW", "zh-HK", "yue-CN", "ja", "ko", "th"]          # dung dau danh sach ngon ngu
VI_NAMES = {"HoaiMy": "Hoài My", "NamMinh": "Nam Minh"}
DIALECT = {"liaoning": "Liêu Ninh", "shaanxi": "Thiểm Tây", "henan": "Hà Nam", "shandong": "Sơn Đông", "sichuan": "Tứ Xuyên"}


def lang_key(short):
    """'zh-TW-HsiaoChenNeural' -> 'zh-TW' (tieng Trung tach theo vung); 'fr-CA-SylvieNeural' -> 'fr'."""
    p = str(short).split("-")
    if len(p) >= 3 and p[0] in ("zh", "yue", "wuu"):
        return p[0] + "-" + p[1]
    return p[0].lower() if p else ""


def voice_lang(short):
    """Ma ngon ngu cua giong: 'zh-TW-HsiaoChenNeural' -> 'zh', 'ja-JP-NanamiNeural' -> 'ja'."""
    return str(short).split("-")[0].lower()


def lang_name(key):
    return LANG_NAMES.get(key) or LANG_NAMES.get(key.split("-")[0]) or ("Ngôn ngữ khác (%s)" % key)


def voice_label(short, gender=None):
    """Nhan giong trong o chon, on dinh theo ten giong (cai dat da luu van khop sau khi lam moi danh sach):
    'Hoài My — Nữ · tiếng Việt', 'Aria — Nữ · en-US', 'Xiaoxiao — Nữ · zh-CN', 'Xiaobei — Nữ · zh-CN Liêu Ninh'."""
    parts = str(short).split("-")
    if len(parts) < 3:
        return str(short)
    loc = parts[0] + "-" + parts[1]
    nm = parts[-1]
    if nm.endswith("Neural"):
        nm = nm[:-6]
    multi = nm.endswith("Multilingual")
    if multi:
        nm = nm[:-12]
    nm = VI_NAMES.get(nm, nm) + (" (đa ngữ)" if multi else "")
    tag = "tiếng Việt" if loc == "vi-VN" else loc
    dia = " ".join(DIALECT.get(x, x) for x in parts[2:-1])
    if dia:
        tag += " " + dia
    if gender in ("f", "m"):
        return "%s — %s · %s" % (nm, "Nữ" if gender == "f" else "Nam", tag)
    return "%s · %s" % (nm, tag)


def build_catalog(entries):
    """entries: [(ShortName, nhan)] -> [(khoa_ngon_ngu, ten_ngon_ngu, [(nhan, ShortName)])], ngon ngu theo thu tu uu tien roi A-Z. Nhan trung nhau duoc them ten that de khong de nhau."""
    groups = {}
    for short, label in entries:
        short = str(short)
        if short.count("-") < 2:
            continue
        g = groups.setdefault(lang_key(short), [])
        if any(s == short for _, s in g):
            continue
        if any(l == label for l, _ in g):
            label = "%s [%s]" % (label, short)
        g.append((label, short))
    order = [k for k in PRIORITY if k in groups] + sorted((k for k in groups if k not in PRIORITY), key=lambda k: lang_name(k).replace("Tiếng ", "").casefold())
    return [(k, lang_name(k), groups[k]) for k in order]


# ---------------------------------------------------------------- van ban mau (nghe thu khi o van ban de trong, thu nhanh giong)
SAMPLES = {
    "vi": "Xin chào, đây là giọng đọc thử.", "en": "Hello, this is a voice test.",
    "zh-CN": "你好，这是语音试听。", "zh-TW": "你好，這是語音試聽。", "zh-HK": "你好，呢個係語音試聽。",
    "ja": "こんにちは、これは音声のテストです。", "ko": "안녕하세요, 음성 테스트입니다.", "th": "สวัสดีครับ นี่คือการทดสอบเสียง",
    "id": "Halo, ini adalah uji suara.", "ms": "Helo, ini ialah ujian suara.", "fil": "Kumusta, ito ay pagsubok ng boses.",
    "hi": "नमस्ते, यह आवाज़ का परीक्षण है।", "ar": "مرحباً، هذا اختبار للصوت.", "fa": "سلام، این یک آزمایش صدا است.",
    "he": "שלום, זוהי בדיקת קול.", "tr": "Merhaba, bu bir ses testidir.", "ru": "Здравствуйте, это проверка голоса.",
    "uk": "Вітаю, це перевірка голосу.", "pl": "Cześć, to jest test głosu.", "cs": "Dobrý den, toto je test hlasu.",
    "el": "Γεια σας, αυτή είναι μια δοκιμή φωνής.", "fr": "Bonjour, ceci est un test de la voix.", "de": "Hallo, das ist ein Test der Stimme.",
    "es": "Hola, esta es una prueba de voz.", "pt": "Olá, este é um teste de voz.", "it": "Ciao, questo è un test della voce.",
    "nl": "Hallo, dit is een stemtest.", "sv": "Hej, det här är ett rösttest.", "bn": "নমস্কার, এটি একটি কণ্ঠস্বর পরীক্ষা।",
    "ta": "வணக்கம், இது ஒரு குரல் சோதனை.",
}


def sample_text(short):
    """Cau mau dung ngon ngu cua giong ('' neu chua co cau mau cho ngon ngu nay)."""
    k = lang_key(short)
    return SAMPLES.get(k) or SAMPLES.get(k.split("-")[0]) or ""


# ---------------------------------------------------------------- nhan dang chu viet cua van ban -> nhac khi chon sai giong
_RANGES = [("han", 0x4E00, 0x9FFF), ("han", 0x3400, 0x4DBF), ("han", 0xF900, 0xFAFF), ("han", 0x20000, 0x2FA1F),
           ("kana", 0x3040, 0x30FF), ("kana", 0x31F0, 0x31FF), ("kana", 0xFF66, 0xFF9F),
           ("hangul", 0xAC00, 0xD7AF), ("hangul", 0x1100, 0x11FF), ("hangul", 0x3130, 0x318F),
           ("thai", 0x0E00, 0x0E7F), ("lao", 0x0E80, 0x0EFF), ("khmer", 0x1780, 0x17FF), ("myanmar", 0x1000, 0x109F),
           ("deva", 0x0900, 0x097F), ("beng", 0x0980, 0x09FF), ("gujr", 0x0A80, 0x0AFF), ("taml", 0x0B80, 0x0BFF),
           ("telu", 0x0C00, 0x0C7F), ("knda", 0x0C80, 0x0CFF), ("mlym", 0x0D00, 0x0D7F), ("sinh", 0x0D80, 0x0DFF),
           ("arab", 0x0600, 0x06FF), ("arab", 0x0750, 0x077F), ("arab", 0xFB50, 0xFDFF), ("arab", 0xFE70, 0xFEFF),
           ("hebr", 0x0590, 0x05FF), ("cyrl", 0x0400, 0x052F), ("grek", 0x0370, 0x03FF), ("geor", 0x10A0, 0x10FF),
           ("ethi", 0x1200, 0x137F), ("armn", 0x0530, 0x058F)]
# ngon ngu cua giong -> chu viet no doc duoc (khong co trong bang = chu Latin)
LANG_SCRIPT = {"zh": "han", "yue": "han", "wuu": "han", "ja": "ja", "ko": "hangul", "th": "thai", "lo": "lao", "km": "khmer", "my": "myanmar",
               "hi": "deva", "mr": "deva", "ne": "deva", "bn": "beng", "ta": "taml", "te": "telu", "gu": "gujr", "kn": "knda", "ml": "mlym", "si": "sinh",
               "ar": "arab", "fa": "arab", "ur": "arab", "ps": "arab", "he": "hebr", "ru": "cyrl", "uk": "cyrl", "bg": "cyrl", "sr": "cyrl",
               "mk": "cyrl", "kk": "cyrl", "mn": "cyrl", "el": "grek", "ka": "geor", "am": "ethi", "hy": "armn"}
FAMILY_LANG = {"han": "zh-CN", "ja": "ja", "hangul": "ko", "thai": "th", "lao": "lo", "khmer": "km", "myanmar": "my", "deva": "hi", "beng": "bn",
               "taml": "ta", "telu": "te", "gujr": "gu", "knda": "kn", "mlym": "ml", "sinh": "si", "arab": "ar", "hebr": "he", "cyrl": "ru",
               "grek": "el", "geor": "ka", "ethi": "am", "armn": "hy"}
FAMILY_NAME = {"latin": "chữ Latin (tiếng Việt / Anh / Pháp…)", "han": "tiếng Trung (chữ Hán)", "ja": "tiếng Nhật", "hangul": "tiếng Hàn",
               "thai": "tiếng Thái", "lao": "tiếng Lào", "khmer": "tiếng Khmer", "myanmar": "tiếng Myanmar", "deva": "tiếng Hindi / Nepal (Devanagari)",
               "beng": "tiếng Bengal", "taml": "tiếng Tamil", "telu": "tiếng Telugu", "gujr": "tiếng Gujarati", "knda": "tiếng Kannada",
               "mlym": "tiếng Malayalam", "sinh": "tiếng Sinhala", "arab": "tiếng Ả Rập / Ba Tư (chữ Ả Rập)", "hebr": "tiếng Do Thái",
               "cyrl": "tiếng Nga / Slav (chữ Kirin)", "grek": "tiếng Hy Lạp", "geor": "tiếng Gruzia", "ethi": "tiếng Amharic", "armn": "tiếng Armenia"}
_VI_ONLY = set("ăắằẳẵặâấầẩẫậđêếềểễệôốồổỗộơớờởỡợưứừửữựạảãẹẻẽịỉĩọỏõụủũỳỵỷỹ" + "ăắằẳẵặâấầẩẫậđêếềểễệôốồổỗộơớờởỡợưứừửữựạảãẹẻẽịỉĩọỏõụủũỳỵỷỹ".upper())


def script_of(ch):
    cp = ord(ch)
    if cp < 0x0250 or 0x1E00 <= cp <= 0x1EFF:
        return "latin"
    for name, lo, hi in _RANGES:
        if lo <= cp <= hi:
            return name
    return "other"


def text_family(text, sample=3000):
    """Chu viet chiem da so cua van ban: (ho, ti le) voi ho = 'latin' | 'han' | 'ja' | 'hangul' | 'thai' | 'arab' | 'cyrl'...; (None, ti le) khi lan lon / qua ngan."""
    cnt, n = {}, 0
    for ch in text:
        if ch.isalpha():
            s = script_of(ch)
            cnt[s] = cnt.get(s, 0) + 1
            n += 1
            if n >= sample:
                break
    if n < 4:
        return None, 0.0
    cjk = cnt.pop("han", 0) + cnt.get("kana", 0)
    kana = cnt.pop("kana", 0)
    if cjk:
        cnt["cjk"] = cjk
    top, c = max(cnt.items(), key=lambda kv: kv[1])
    share = c / n
    if share < 0.5 or top == "other":
        return None, share
    if top == "cjk":
        top = "ja" if kana >= 0.1 * cjk else "han"
    if top == "latin" and (share < 0.9 or n < 20):                 # chu Latin chi dang tin khi du dai + thuan (tranh bao nham cau ngan co ten rieng)
        return None, share
    return top, share


def family_ok(fam, vlang):
    """Giong ngon ngu `vlang` (vd 'zh', 'ja') doc duoc van ban ho chu `fam` khong?"""
    sc = LANG_SCRIPT.get(vlang, "latin")
    if fam == "han":
        return sc in ("han", "ja")                                  # chu Han thuan: giong Trung hoac Nhat deu doc duoc
    if fam == "ja":
        return sc == "ja"
    return sc == fam


def suggest_lang(fam, text):
    """Khoa nhom ngon ngu nen dung cho van ban ho chu `fam` (vd 'han' -> 'zh-CN', 'latin' -> 'vi' neu co dau tieng Viet, khong thi 'en')."""
    if fam == "latin":
        letters = [c for c in text[:3000] if c.isalpha()]
        vi = sum(1 for c in letters if c in _VI_ONLY)
        return "vi" if letters and vi / len(letters) >= 0.03 else "en"
    if fam == "cyrl" and any(c in text for c in "іїєґІЇЄҐ"):
        return "uk"
    if fam == "arab" and sum(text.count(c) for c in "پچژگ") >= 3:
        return "fa"
    return FAMILY_LANG.get(fam, "")
