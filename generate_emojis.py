from pathlib import Path
from PIL import Image, ImageDraw

OUT_DIR = Path(__file__).parent / "assets" / "emojis"
SIZE = 512
FINAL_SIZE = 128

WHITE = (255, 255, 255, 255)
GREEN = (0, 206, 201, 255)  # #00CEC9 — бирюзовый, совпадает с полоской embed
TRANSPARENT = (0, 0, 0, 0)


def new_canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (SIZE, SIZE), TRANSPARENT)
    return img, ImageDraw.Draw(img)


def save_icon(img: Image.Image, name: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    resized = img.resize((FINAL_SIZE, FINAL_SIZE), Image.Resampling.LANCZOS)
    resized.save(OUT_DIR / f"{name}.png", format="PNG")


def draw_person(
    draw: ImageDraw.ImageDraw,
    cx: float,
    head_cy: float,
    head_r: float,
    body_top: float,
    body_bottom: float,
    body_half_w: float,
    color: tuple[int, int, int, int],
) -> None:
    draw.ellipse(
        [cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r],
        fill=color,
    )
    draw.rounded_rectangle(
        [cx - body_half_w, body_top, cx + body_half_w, body_bottom],
        radius=body_half_w * 0.72,
        fill=color,
    )


def make_limit() -> None:
    """Два силуэта: сзади зелёный, спереди белый."""
    img, draw = new_canvas()
    # Задний (зелёный) силуэт
    draw_person(draw, cx=312, head_cy=174, head_r=56, body_top=248, body_bottom=392, body_half_w=104, color=GREEN)
    # Прозрачный зазор перед передним силуэтом
    draw_person(draw, cx=208, head_cy=194, head_r=76, body_top=288, body_bottom=434, body_half_w=134, color=TRANSPARENT)
    # Передний (белый) силуэт
    draw_person(draw, cx=208, head_cy=194, head_r=62, body_top=288, body_bottom=420, body_half_w=118, color=WHITE)
    save_icon(img, "limit")


def make_lock() -> None:
    """Закрытый замок: белая дужка, зелёное тело."""
    img, draw = new_canvas()
    # Белая дужка
    draw.arc([156, 74, 356, 290], start=180, end=360, fill=WHITE, width=42)
    draw.rectangle([156, 176, 198, 250], fill=WHITE)
    draw.rectangle([314, 176, 356, 250], fill=WHITE)
    # Зелёное тело замка
    draw.rounded_rectangle([116, 224, 396, 444], radius=52, fill=GREEN)
    # Замочная скважина
    draw.ellipse([236, 300, 276, 340], fill=WHITE)
    draw.rounded_rectangle([244, 322, 268, 376], radius=12, fill=WHITE)
    save_icon(img, "lock")


def make_unlock() -> None:
    """Открытый замок: белая открытая дужка, зелёное тело."""
    img, draw = new_canvas()
    # Открытая дужка сдвинута влево/вверх
    draw.arc([156, 68, 356, 284], start=180, end=342, fill=WHITE, width=42)
    draw.rectangle([156, 170, 198, 250], fill=WHITE)
    # Окончание открытой дужки справа
    draw.ellipse([308, 128, 350, 170], fill=WHITE)
    # Зелёное тело замка
    draw.rounded_rectangle([116, 224, 396, 444], radius=52, fill=GREEN)
    # Замочная скважина
    draw.ellipse([236, 300, 276, 340], fill=WHITE)
    draw.rounded_rectangle([244, 322, 268, 376], radius=12, fill=WHITE)
    save_icon(img, "unlock")


def make_deny() -> None:
    """Белый силуэт + зелёный минус."""
    img, draw = new_canvas()
    draw_person(draw, cx=204, head_cy=176, head_r=68, body_top=270, body_bottom=422, body_half_w=126, color=WHITE)
    # Зелёный минус справа сверху
    draw.rounded_rectangle([322, 184, 444, 224], radius=20, fill=GREEN)
    save_icon(img, "deny")


def make_allow() -> None:
    """Белый силуэт + зелёный плюс."""
    img, draw = new_canvas()
    draw_person(draw, cx=204, head_cy=176, head_r=68, body_top=270, body_bottom=422, body_half_w=126, color=WHITE)
    # Зелёный плюс справа сверху
    draw.rounded_rectangle([322, 184, 444, 224], radius=20, fill=GREEN)
    draw.rounded_rectangle([363, 143, 403, 265], radius=20, fill=GREEN)
    save_icon(img, "allow")


def make_rename() -> None:
    """Белый карандаш с зелёным наконечником и зелёной линией подписи."""
    img, draw = new_canvas()
    # Зелёная линия внизу справа
    draw.rounded_rectangle([206, 392, 428, 424], radius=16, fill=GREEN)
    # Белый корпус карандаша (ровный 45° стержень)
    cx1, cy1 = 376, 136  # центр верхнего конца
    cx2, cy2 = 196, 316  # центр нижнего конца корпуса
    half_w = 42
    d = half_w / (2**0.5)
    body = [
        (cx1 - d, cy1 - d),
        (cx1 + d, cy1 + d),
        (cx2 + d, cy2 + d),
        (cx2 - d, cy2 - d),
    ]
    draw.polygon(body, fill=WHITE)
    draw.ellipse([cx1 - half_w, cy1 - half_w, cx1 + half_w, cy1 + half_w], fill=WHITE)
    # Зелёный наконечник карандаша с небольшим зазором
    gap = 10
    tx1, ty1 = cx2 - gap, cy2 + gap
    tip = [
        (tx1 - d, ty1 - d),
        (tx1 + d, ty1 + d),
        (106, 406),
    ]
    draw.polygon(tip, fill=GREEN)
    save_icon(img, "rename")


def make_transfer() -> None:
    """Передача владельца: белый силуэт в центре и две зелёные круговые стрелки."""
    img, draw = new_canvas()
    # Круговые дуги (зелёные)
    bbox = [84, 84, 428, 428]
    draw.arc(bbox, start=205, end=340, fill=GREEN, width=38)
    draw.arc(bbox, start=25, end=160, fill=GREEN, width=38)
    # Наконечники стрелок (правая верхняя и левая нижняя)
    draw.polygon([(416, 198), (350, 186), (402, 134)], fill=GREEN)
    draw.polygon([(96, 314), (162, 326), (110, 378)], fill=GREEN)
    # Белый силуэт владельца в центре
    draw_person(draw, cx=256, head_cy=212, head_r=44, body_top=268, body_bottom=346, body_half_w=78, color=WHITE)
    save_icon(img, "transfer")


def make_kick() -> None:
    """Выгнать: зелёная дверь и белая стрелка выхода вправо."""
    img, draw = new_canvas()
    # Зелёная дверь/рамка слева
    draw.rounded_rectangle([96, 108, 296, 404], radius=56, fill=GREEN)
    # Прозрачный вырез под стрелку для чёткого контраста
    draw.rounded_rectangle([196, 224, 368, 288], radius=20, fill=TRANSPARENT)
    draw.polygon([(304, 152), (442, 256), (304, 360)], fill=TRANSPARENT)
    # Белая стрелка вправо
    draw.rounded_rectangle([206, 234, 358, 278], radius=18, fill=WHITE)
    draw.polygon([(318, 174), (424, 256), (318, 338)], fill=WHITE)
    save_icon(img, "kick")


def make_mute() -> None:
    """Забрать право говорить (иконка как на скрине): белый микрофон, зелёная подставка."""
    img, draw = new_canvas()
    # Зелёная U-образная дужка и ножка
    draw.arc([148, 166, 364, 354], start=0, end=180, fill=GREEN, width=34)
    draw.rounded_rectangle([148, 228, 182, 272], radius=12, fill=GREEN)
    draw.rounded_rectangle([330, 228, 364, 272], radius=12, fill=GREEN)
    draw.rounded_rectangle([239, 336, 273, 412], radius=12, fill=GREEN)
    draw.rounded_rectangle([182, 396, 330, 428], radius=16, fill=GREEN)
    # Белый капсюль микрофона
    draw.rounded_rectangle([202, 86, 310, 304], radius=54, fill=WHITE)
    save_icon(img, "mute")


def make_unmute() -> None:
    """Вернуть право говорить (иконка как на скрине): микрофон + белая диагональная черта."""
    img, draw = new_canvas()
    # Зелёная подставка
    draw.arc([148, 166, 364, 354], start=0, end=180, fill=GREEN, width=34)
    draw.rounded_rectangle([148, 228, 182, 272], radius=12, fill=GREEN)
    draw.rounded_rectangle([330, 228, 364, 272], radius=12, fill=GREEN)
    draw.rounded_rectangle([239, 336, 273, 412], radius=12, fill=GREEN)
    draw.rounded_rectangle([182, 396, 330, 428], radius=16, fill=GREEN)
    # Белый капсюль микрофона
    draw.rounded_rectangle([202, 86, 310, 304], radius=54, fill=WHITE)
    # Прозрачный зазор под чертой
    draw.line([(114, 398), (398, 114)], fill=TRANSPARENT, width=64)
    # Белая диагональная черта
    draw.line([(122, 390), (390, 122)], fill=WHITE, width=34)
    draw.ellipse([105, 373, 139, 407], fill=WHITE)
    draw.ellipse([373, 105, 407, 139], fill=WHITE)
    save_icon(img, "unmute")


def generate_all() -> None:
    make_limit()
    make_lock()
    make_unlock()
    make_deny()
    make_allow()
    make_rename()
    make_transfer()
    make_kick()
    make_mute()
    make_unmute()


if __name__ == "__main__":
    generate_all()
    print(f"Generated 10 emojis in {OUT_DIR}")
