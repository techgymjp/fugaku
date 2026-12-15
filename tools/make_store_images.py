"""Google Play 用のストア画像を 15 言語で作る（techgymjp/play-publisher の置き場所に出力）。

  docs/store/play/<Play の言語コード>/screenshots/1-title.jpg … 5-result.jpg   1920×1080
  docs/store/play/<Play の言語コード>/feature-graphic.png                       1024×500
  docs/store/play/icon-512.png                                                  512×512

元になるゲーム画面（キャプションなし）は Playwright で撮影し、引数のフォルダに
<ゲームの言語>-1-title.png … <ゲームの言語>-5-result.png の名前で置いておく。

  python3 tools/make_store_images.py <撮影した画面のフォルダ>

フォントは Noto（fonts-noto-core / fonts-noto-cjk）、タイ語だけ Loma（fonts-tlwg-loma）。アラビア語は右から左に並べる（Pillow の raqm）。
"""
import json
import re
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs/store/play"
NAVY, NAVY2, GOLD, INK, MUTED = (11, 16, 38), (30, 44, 96), (242, 193, 78), (244, 236, 216), (184, 178, 162)

# Play の言語コード → ゲームの言語
LOCALES = {
    "ja-JP": "ja", "en-US": "en", "es-419": "es", "pt-BR": "pt", "de-DE": "de", "fr-FR": "fr", "it-IT": "it",
    "ko-KR": "ko", "zh-TW": "zh-TW", "id": "id", "ru-RU": "ru", "vi": "vi", "tr-TR": "tr", "th": "th", "ar": "ar",
}
SCENES = ["1-title", "2-trace", "3-reveal", "4-wave", "5-result"]

F = "/usr/share/fonts/truetype/noto/"
CJK = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
# (フォントファイル, ttc の番号)
FONTS = {
    "ja": (CJK, 0), "ko": (CJK, 1), "zh-TW": (CJK, 3),
    # Noto Serif Thai には半角の記号・数字がないので、どちらも入っている Loma を使う
    "th": ("/usr/share/fonts/opentype/tlwg/Loma-Bold.otf", 0), "ar": (F + "NotoNaskhArabic-Bold.ttf", 0),
}
LATIN = (F + "NotoSerif-Bold.ttf", 0)
RTL = {"ar"}

# 1 枚につき 1 文（白い前半 + 金色の後半）。ゲームに実際にある遊び・特徴だけ
CAPTIONS = {
    "ja": [("北斎の名画から", "富士山が消えた！"), ("富士山の輪郭を", "指でなぞろう"), ("答えは星座のように", "浮かび上がる"),
           ("神奈川沖浪裏も", "全46図に挑戦"), ("称号は", "「画狂老人（北斎級）」")],
    "en": [("Mt. Fuji has vanished", "from Hokusai's prints!"), ("Trace Fuji's outline", "with your finger"),
           ("The answer appears", "like a constellation"), ("The Great Wave and more —", "all 46 prints"),
           ("Earn the rank", "\"Old Man Mad About Painting\"")],
    "es": [("El monte Fuji desapareció", "de las estampas de Hokusai"), ("Traza el contorno del Fuji", "con el dedo"),
           ("La respuesta aparece", "como una constelación"), ("La gran ola y mucho más:", "las 46 estampas"),
           ("Consigue el título", "«Viejo loco por la pintura»")],
    "pt": [("O Monte Fuji sumiu", "das gravuras de Hokusai!"), ("Trace o contorno do Fuji", "com o dedo"),
           ("A resposta aparece", "como uma constelação"), ("A Grande Onda e muito mais:", "todas as 46 gravuras"),
           ("Conquiste o título", "“Velho louco por pintura”")],
    "de": [("Der Fuji ist aus", "Hokusais Bildern verschwunden!"), ("Zeichne den Umriss des Fuji", "mit dem Finger nach"),
           ("Die Lösung leuchtet", "wie ein Sternbild auf"), ("Die große Welle und mehr –", "alle 46 Bilder"),
           ("Erspiele den Titel", "„Der alte Mann, verrückt nach Malerei“")],
    "fr": [("Le mont Fuji a disparu", "des estampes d’Hokusai !"), ("Tracez le contour du Fuji", "du bout du doigt"),
           ("La réponse s’illumine", "comme une constellation"), ("La Grande Vague et bien d’autres :", "les 46 estampes"),
           ("Obtenez le titre", "« Vieillard fou de dessin »")],
    "it": [("Il monte Fuji è sparito", "dalle stampe di Hokusai!"), ("Traccia il contorno del Fuji", "con il dito"),
           ("La risposta appare", "come una costellazione"), ("La Grande Onda e molto altro:", "tutte le 46 stampe"),
           ("Conquista il titolo", "«Vecchio pazzo per la pittura»")],
    "ko": [("호쿠사이의 명화에서", "후지산이 사라졌다!"), ("후지산의 윤곽을", "손가락으로 따라 그리자"),
           ("정답은 별자리처럼", "떠오른다"), ("가나가와 해변의 높은 파도 등", "전 46점에 도전"),
           ("칭호는", "「그림에 미친 노인」")],
    "zh-TW": [("北齋名畫中的", "富士山消失了！"), ("用手指描出", "富士山的輪廓"), ("答案像星座一樣", "浮現出來"),
              ("〈神奈川沖浪裏〉等", "全46幅等你挑戰"), ("稱號是", "「畫狂老人（北齋級）」")],
    "id": [("Gunung Fuji menghilang", "dari lukisan Hokusai!"), ("Telusuri garis Fuji", "dengan jarimu"),
           ("Jawabannya muncul", "seperti rasi bintang"), ("Ombak Besar dan lainnya —", "semua 46 lukisan"),
           ("Raih gelar", "“Kakek Gila Melukis”")],
    "ru": [("Гора Фудзи исчезла", "с гравюр Хокусая!"), ("Обведите контур Фудзи", "пальцем"),
           ("Ответ появляется,", "как созвездие"), ("«Большая волна» и другие —", "все 46 гравюр"),
           ("Получите звание", "«Старик, помешанный на живописи»")],
    "vi": [("Núi Phú Sĩ đã biến mất", "khỏi tranh của Hokusai!"), ("Vẽ theo đường viền Phú Sĩ", "bằng ngón tay"),
           ("Đáp án hiện lên", "như một chòm sao"), ("Sóng lừng ngoài khơi Kanagawa", "và cả 46 bức tranh"),
           ("Đạt danh hiệu", "“Lão già mê vẽ”")],
    "tr": [("Fuji Dağı Hokusai’nin", "tablolarından kayboldu!"), ("Fuji’nin ana hattını", "parmağınla çiz"),
           ("Cevap bir takımyıldız", "gibi beliriyor"), ("Büyük Dalga ve fazlası:", "46 tablonun hepsi"),
           ("Unvanı kazan:", "“Resme Tutkun İhtiyar”")],
    "th": [("ภูเขาไฟฟูจิหายไป", "จากภาพของโฮกุไซ!"), ("ลากเส้นตามโครงร่างฟูจิ", "ด้วยนิ้วของคุณ"),
           ("คำตอบจะปรากฏขึ้น", "เหมือนกลุ่มดาว"), ("คลื่นยักษ์นอกฝั่งคานางาวะ", "และครบทั้ง 46 ภาพ"),
           ("รับฉายา", "“ชายชราผู้คลั่งไคล้การวาด”")],
    "ar": [("اختفى جبل فوجي", "من لوحات هوكوساي!"), ("ارسم محيط فوجي", "بإصبعك"),
           ("تظهر الإجابة", "ككوكبة نجوم"), ("«الموجة العظيمة» وغيرها:", "كل اللوحات الـ46"),
           ("احصل على لقب", "«العجوز المولع بالرسم»")],
}


def font(lang, size):
    path, idx = FONTS.get(lang, LATIN)
    return ImageFont.truetype(path, size, index=idx, layout_engine=ImageFont.Layout.RAQM)


def tw(d, text, f, lang):
    return d.textlength(text, font=f, direction="rtl" if lang in RTL else None)


def draw_text(d, xy, text, f, fill, lang):
    d.text(xy, text, font=f, fill=fill, direction="rtl" if lang in RTL else None)


def gradient(w, h, top=NAVY, bottom=NAVY2):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / max(1, h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)))
    return im


def fit(d, parts, lang, size, max_w):
    """文字が収まる大きさまで小さくする"""
    while size > 20:
        f = font(lang, size)
        if sum(tw(d, p, f, lang) for p in parts) <= max_w:
            return f
        size -= 2
    return font(lang, size)


def caption(d, W, y, a, b, lang, size):
    gap = "  " if lang not in ("ja", "zh-TW") else "　"
    f = fit(d, [a + gap, b], lang, size, W - 120)
    wa, wb = tw(d, a + gap, f, lang), tw(d, b, f, lang)
    x = (W - wa - wb) / 2
    if lang in RTL:
        # 右から左: 前半（白）を右に、後半（金）を左に置く
        draw_text(d, (x + wb, y), a + gap, f, INK, lang)
        draw_text(d, (x, y), b, f, GOLD, lang)
    else:
        draw_text(d, (x, y), a + gap, f, INK, lang)
        draw_text(d, (x + wa, y), b, f, GOLD, lang)


def screenshot(lang, idx, raw):
    W, H = 1920, 1080
    im = gradient(W, H)
    d = ImageDraw.Draw(im)
    a, b = CAPTIONS[lang][idx]
    caption(d, W, 34, a, b, lang, 62)
    shot = Image.open(raw).convert("RGB")
    sh = 900
    sw = int(shot.width * sh / shot.height)
    shot = shot.resize((sw, sh), Image.LANCZOS)
    sx, sy = (W - sw) // 2, H - sh - 30
    shadow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shadow).rounded_rectangle([sx, sy + 10, sx + sw, sy + sh + 10], 28, fill=150)
    im.paste((0, 0, 0), (0, 0), shadow.filter(ImageFilter.GaussianBlur(18)))
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, sw - 1, sh - 1], 28, fill=255)
    im.paste(shot, (sx, sy), mask)
    ImageDraw.Draw(im).rounded_rectangle([sx, sy, sx + sw - 1, sy + sh - 1], 28, outline=(90, 100, 140), width=2)
    return im


def outlines():
    src = (ROOT / "js/outlines.js").read_text(encoding="utf-8")
    body = src[src.index("{", src.index("FUJI_OUTLINES")): src.rindex("}") + 1]
    return json.loads(re.sub(r",\s*}", "}", body))


def feature_graphic(lang, title):
    """1024×500。片側に富士山を消した神奈川沖浪裏と星座の輪郭、反対側にその言語のタイトル"""
    W, H = 1024, 500
    im = gradient(W, H)
    rtl = lang in RTL
    aw = int(900 * H / 617)
    nof = Image.open(ROOT / "images/nofuji/kanagawa.jpg").convert("RGB").resize((aw, H), Image.LANCZOS)
    left = 480
    off = aw - left - 40
    crop = nof.crop((off, 0, off + left, H))
    fade = Image.new("L", (left, H), 255)
    fd = ImageDraw.Draw(fade)
    for x in range(left - 160, left):
        fd.line([(x, 0), (x, H)], fill=int(255 * (left - x) / 160))
    art = Image.new("RGB", (W, H))
    art.paste(crop, (0, 0))
    # 星座の輪郭
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    d2 = ImageDraw.Draw(art)
    for line in outlines()["kanagawa"]:
        pts = [(x * aw - off, y * H) for x, y in line]
        gd.line(pts, fill=(160, 210, 255, 255), width=10, joint="curve")
        d2.line(pts, fill=(255, 255, 255), width=3, joint="curve")
        for x, y in pts[::2] + [pts[-1]]:
            d2.polygon([(x, y - 7), (x + 2, y - 2), (x + 7, y), (x + 2, y + 2), (x, y + 7), (x - 2, y + 2), (x - 7, y), (x - 2, y - 2)], fill=(255, 255, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(6))
    art.paste(glow, (0, 0), glow)
    if rtl:
        # 右から左の言語では、絵を右側、文字を左側に置く
        art = art.transpose(Image.FLIP_LEFT_RIGHT)
        fade = fade.transpose(Image.FLIP_LEFT_RIGHT)
        im.paste(art.crop((W - left, 0, W, H)), (W - left, 0), fade)
    else:
        im.paste(art.crop((0, 0, left, H)), (0, 0), fade)
    d = ImageDraw.Draw(im)
    # 文字は中央寄り（端が切れても読めるように）
    cx = 320 if rtl else 704
    maxw = 520
    def center(y, text, size, fill):
        f = fit(d, [text], lang, size, maxw)
        draw_text(d, (cx - tw(d, text, f, lang) / 2, y), text, f, fill, lang)
    center(108, title["artist"], 28, MUTED)
    center(160, title["sub"], 58, GOLD)
    center(258, title["main"], 34, INK)
    return im


def main():
    raw_dir = Path(sys.argv[1])
    titles = json.loads(Path(sys.argv[2]).read_text()) if len(sys.argv) > 2 else None
    for loc, lang in LOCALES.items():
        d = OUT / loc / "screenshots"
        d.mkdir(parents=True, exist_ok=True)
        for old in d.glob("*"):
            old.unlink()
        for i, sc in enumerate(SCENES):
            screenshot(lang, i, raw_dir / f"{lang}-{sc}.png").save(d / f"{sc}.jpg", quality=90)
        if titles:
            feature_graphic(lang, titles[lang]).save(OUT / loc / "feature-graphic.png")
        print("ok", loc)
    Image.open(ROOT / "assets/icon-only.png").convert("RGB").resize((512, 512), Image.LANCZOS).save(OUT / "icon-512.png")


if __name__ == "__main__":
    main()
