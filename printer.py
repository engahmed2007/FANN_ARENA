# -*- coding: utf-8 -*-
"""
طباعة الفاتورة مباشرة على الطابعة - من غير ما يظهر أي مربع حوار
بنعمل الفاتورة كصورة، وبعدين نبعتها للطابعة الحرارية مباشرة بأوامر ESC/POS
(مجرّب مع طابعة Xprinter XP-80T - USB - 80mm)، وفي حالة الفشل بنرجع لطريقة
طباعة عادية على أي طابعة مثبتة على Windows.

ملحوظة: الطباعة الصامتة دي بتشتغل على Windows بس (محتاجة مكتبة pywin32
ومكتبة python-escpos)، لأنها بتستخدم واجهة الطباعة بتاعة الويندوز نفسها.
لو شغّلت التطبيق على نظام تاني، هيتم تجاهل الطباعة الصامتة من غير ما
يوقف باقي التطبيق.
"""
import os

from PIL import Image, ImageDraw, ImageFont

RECEIPT_WIDTH = 576  # ~80مم على دقة 203dpi (مقاس الطابعات الحرارية الشائع، زي XP-80T)
MARGIN = 20

# اسم الطابعة بالظبط زي ما هو مكتوب في ويندوز (Settings > Printers & scanners)
# غالبًا هيكون اسمها حاجة زي "XP-80T" أو "POS-80" حسب اسم الدرايفر اللي اتثبت.
# سيبها None عشان تستخدم الطابعة الافتراضية على الجهاز (لو الطابعة دي هي
# الافتراضية أصلاً، مش لازم تغيّر حاجة هنا).
PRINTER_NAME = "XP-80C"

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\tahoma.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",  # للتجربة على لينكس فقط
]


def _load_font(size, bold=False):
    candidates = FONT_CANDIDATES.copy()
    if bold:
        candidates.insert(0, r"C:\Windows\Fonts\tahomabd.ttf")
    for path in candidates:
        if os.path.exists(path):
            # RAQM هو محرك التنسيق اللي بيوصل الحروف العربية صح تلقائيًا
            # لو مش متاح على الجهاز، نرجع لمحرك التنسيق العادي (الحروف مش هتتوصل لبعض بس الطباعة مش هتقف)
            try:
                return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)
            except Exception:
                return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_rtl_text(draw, xy, text, font, fill, anchor=None):
    """يرسم نص عربي متصل وبالاتجاه الصحيح (يمين لشمال) باستخدام محرك RAQM المدمج في PIL"""
    try:
        draw.text(xy, str(text), font=font, fill=fill, anchor=anchor, direction="rtl")
    except Exception:
        # مكتبة libraqm مش متاحة (الحروف مش هتتوصل ببعض بس الطباعة هتكمل)
        # الخط ده مش شغال بمحرك RAQM (الحروف مش هتتوصل بعض بس على الأقل الطباعة هتكمل)
        draw.text(xy, str(text), font=font, fill=fill, anchor=anchor)


def build_receipt_image(sale, items, shop, qr_image):
    """
    sale: dict فيه invoice_number, created_at, subtotal, discount, total
    items: list of dicts فيها product_name, quantity, line_total
    shop: dict فيه name, phone
    qr_image: كائن PIL.Image لصورة الـ QR
    """
    font_logo = _load_font(26, bold=True)
    font_meta = _load_font(16)
    font_body = _load_font(17)
    font_bold = _load_font(19, bold=True)
    font_total = _load_font(24, bold=True)

    # بنحسب الطول المتوقع الأول عشان نعمل صورة بالحجم المناسب
    line_height = 30
    header_height = 260
    items_height = len(items) * line_height + 40
    footer_height = 320
    total_height = header_height + items_height + footer_height

    img = Image.new("RGB", (RECEIPT_WIDTH, total_height), "white")
    draw = ImageDraw.Draw(img)
    cx = RECEIPT_WIDTH // 2

    y = MARGIN
    # الشعار: دايرة فيها اسم المحل
    circle_r = 70
    draw.ellipse((cx - circle_r, y, cx + circle_r, y + circle_r * 2), outline="black", width=3)
    logo_lines = ["فن", "أرينا"]
    ly = y + circle_r - 30
    for line in logo_lines:
        draw_rtl_text(draw, (cx, ly), line, font_logo, "black", anchor="ma")
        ly += 34
    y += circle_r * 2 + 16

    # بيانات الفاتورة
    meta_lines = [
        f"فاتورة رقم {sale['invoice_number']}",
        str(sale["created_at"]),
    ]
    for line in meta_lines:
        draw_rtl_text(draw, (cx, y), line, font_meta, "#333333", anchor="ma")
        y += 22
    y += 14

    # خط فاصل
    draw.line((MARGIN, y, RECEIPT_WIDTH - MARGIN, y), fill="black", width=2)
    y += 12

    # جدول الأصناف: الصنف / الكمية / الإجمالي
    for item in items:
        draw_rtl_text(draw, (RECEIPT_WIDTH - MARGIN, y), item["product_name"], font_body, "black", anchor="ra")
        draw_rtl_text(draw, (cx, y), str(item["quantity"]), font_body, "black", anchor="ma")
        draw_rtl_text(draw, (MARGIN, y), f"{item['line_total']:g} ج.م", font_body, "black", anchor="la")
        y += line_height

    y += 6
    draw.line((MARGIN, y, RECEIPT_WIDTH - MARGIN, y), fill="black", width=1)
    y += 14

    # الإجمالي الفرعي والخصم
    draw_rtl_text(draw, (RECEIPT_WIDTH - MARGIN, y), "الإجمالي الفرعي", font_body, "black", anchor="ra")
    draw_rtl_text(draw, (MARGIN, y), f"{sale['subtotal']:g} ج.م", font_body, "black", anchor="la")
    y += 26

    if sale.get("discount", 0) > 0:
        draw_rtl_text(draw, (RECEIPT_WIDTH - MARGIN, y), "الخصم", font_body, "black", anchor="ra")
        draw_rtl_text(draw, (MARGIN, y), f"-{sale['discount']:g} ج.م", font_body, "black", anchor="la")
        y += 26

    draw.line((MARGIN, y, RECEIPT_WIDTH - MARGIN, y), fill="black", width=2)
    y += 14

    # الإجمالي الكلي
    draw_rtl_text(draw, (RECEIPT_WIDTH - MARGIN, y), "الإجمالي", font_total, "black", anchor="ra")
    draw_rtl_text(draw, (MARGIN, y), f"{sale['total']:g} ج.م", font_total, "black", anchor="la")
    y += 50

    # رقم التواصل
    draw_rtl_text(draw, (cx, y), f"للتواصل: {shop['phone']}", font_bold, "black", anchor="ma")
    y += 34

    # صورة الـ QR
    qr_size = 160
    qr_resized = qr_image.resize((qr_size, qr_size))
    img.paste(qr_resized, (cx - qr_size // 2, y))
    y += qr_size + 20

    # نقص الصورة لحجمها الحقيقي (كنا رصدنا مساحة زيادة كاحتياط)
    final_height = min(y, img.height)
    img = img.crop((0, 0, RECEIPT_WIDTH, final_height))
    return img


def print_via_escpos(image, printer_name=None):
    """
    يبعت الصورة مباشرة لطابعة فواتير حرارية (زي Xprinter XP-80T) بأوامر ESC/POS
    عن طريق مكتبة python-escpos، وبيقص الورق تلقائيًا بعد الطباعة.
    دي أفضل طريقة لو الطابعة بتاعتك طابعة إيصالات حرارية (thermal receipt printer).
    بيرجع (True, None) لو نجح، أو (False, "سبب الخطأ") لو فشل.
    """
    try:
        from escpos.printer import Win32Raw
    except ImportError:
        return False, "مكتبة python-escpos غير مثبتة"

    printer = None
    try:
        printer = Win32Raw(printer_name=printer_name or "")
        printer.open()
        printer.image(image)
        printer.cut()
        return True, None
    except Exception as e:
        return False, str(e)
    finally:
        if printer is not None:
            try:
                printer.close()
            except Exception:
                pass


def print_image_windows(image, printer_name=None):
    """
    طريقة بديلة (احتياطية): تبعت الصورة لأي طابعة مثبتة على Windows عن طريق
    واجهة الطباعة العادية (GDI)، من غير أي مربع حوار. بتستخدم لو الطابعة
    مش طابعة إيصالات حرارية بتدعم ESC/POS، أو لو مكتبة python-escpos فشلت.
    بيرجع (True, None) لو نجح، أو (False, "سبب الخطأ") لو فشل.
    """
    try:
        import win32print
        import win32ui
        from PIL import ImageWin
    except ImportError:
        return False, "الطباعة الصامتة متاحة على Windows بس (مكتبة pywin32 غير مثبتة)"

    try:
        name = printer_name or win32print.GetDefaultPrinter()

        hDC = win32ui.CreateDC()
        hDC.CreatePrinterDC(name)

        hDC.StartDoc("فاتورة فن أرينا")
        hDC.StartPage()

        # نحسب مقاس الصورة على الطابعة عشان نحافظ على النسبة الأصلية
        printable_width = hDC.GetDeviceCaps(110)  # HORZRES
        scale = printable_width / image.width
        target_w = int(image.width * scale)
        target_h = int(image.height * scale)

        dib = ImageWin.Dib(image)
        dib.draw(hDC.GetHandleOutput(), (0, 0, target_w, target_h))

        hDC.EndPage()
        hDC.EndDoc()
        hDC.DeleteDC()
        return True, None
    except Exception as e:
        return False, str(e)


def print_receipt_silently(sale, items, shop, qr_image, printer_name=None):
    """
    الدالة الرئيسية اللي بتتنادى من app.py بعد إتمام البيع.
    بتجرب الطباعة عن طريق ESC/POS الأول (الأنسب لطابعات الإيصالات الحرارية)،
    ولو فشلت (المكتبة مش متاحة أو حصل خطأ)، بترجع لطريقة GDI العادية كبديل.
    """
    image = build_receipt_image(sale, items, shop, qr_image)
    name = printer_name or PRINTER_NAME

    ok, error = print_via_escpos(image, name)
    if ok:
        return True, None

    ok2, error2 = print_image_windows(image, name)
    if ok2:
        return True, None

    return False, f"فشلت الطباعة بالطريقتين — ESC/POS: {error} | GDI: {error2}"
