"""Generate multi-resolution Windows .ico icon for EduPredict."""
from pathlib import Path
from PIL import Image, ImageDraw

OUT_PATH = Path(__file__).with_name("edupredict.ico")


def create_icon():
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded dark navy background
    draw.rounded_rectangle(
        [(12, 12), (244, 244)],
        radius=48,
        fill=(11, 17, 32, 255),
        outline=(59, 130, 246, 255),
        width=8,
    )

    # Analytics bar pillars (teal + electric blue)
    bars = [
        (56, 148, 86, 200, (20, 184, 166, 255)),
        (102, 114, 132, 200, (59, 130, 246, 255)),
        (148, 82, 178, 200, (96, 165, 250, 255)),
        (194, 58, 208, 200, (34, 197, 94, 255)),
    ]
    for x1, y1, x2, y2, color in bars:
        draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=6, fill=color)

    # Upward trend line
    draw.line(
        [(68, 132), (117, 98), (163, 68), (200, 48)],
        fill=(248, 250, 252, 255),
        width=8,
    )

    img.save(
        OUT_PATH,
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print("Generated icon:", OUT_PATH)


if __name__ == "__main__":
    create_icon()
