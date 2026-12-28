#!/usr/bin/env python3
"""Paint clean cartoon ground and cloth textures for the Naadam maps."""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "textures")
os.makedirs(OUT, exist_ok=True)


def grass():
    rng = random.Random(4)
    img = Image.new("RGB", (512, 512), (90, 153, 75))
    draw = ImageDraw.Draw(img)
    for _ in range(70):
        x = rng.randint(-20, 512)
        y = rng.randint(-20, 512)
        w = rng.randint(36, 96)
        h = rng.randint(24, 70)
        color = rng.choice([(107, 168, 88), (90, 153, 75), (98, 160, 80), (82, 142, 68), (112, 172, 92)])
        draw.ellipse((x, y, x + w, y + h), fill=color)
    for _ in range(14):
        x = rng.randint(0, 500)
        y = rng.randint(0, 500)
        draw.ellipse((x, y, x + 12, y + 8), fill=(176, 150, 104))
    img = img.filter(ImageFilter.SMOOTH)
    img.save(os.path.join(OUT, "steppe.png"))


def dirt():
    rng = random.Random(9)
    img = Image.new("RGB", (512, 512), (217, 193, 147))
    draw = ImageDraw.Draw(img)
    for _ in range(70):
        x = rng.randint(-10, 512)
        y = rng.randint(-10, 512)
        w = rng.randint(30, 100)
        h = rng.randint(18, 70)
        color = rng.choice([(226, 204, 160), (204, 178, 132), (232, 210, 168), (196, 168, 122)])
        draw.ellipse((x, y, x + w, y + h), fill=color)
    img = img.filter(ImageFilter.SMOOTH)
    img.save(os.path.join(OUT, "dirt.png"))


def ger_band():
    img = Image.new("RGB", (512, 128), (248, 246, 238))
    draw = ImageDraw.Draw(img)
    colors = [(214, 48, 52), (36, 92, 186), (236, 176, 42), (32, 140, 92)]
    for i, x in enumerate(range(0, 512, 32)):
        draw.rectangle((x, 16, x + 28, 112), fill=colors[i % len(colors)])
        draw.polygon([(x + 14, 28), (x + 24, 64), (x + 14, 100), (x + 4, 64)], fill=(248, 246, 238))
    img.save(os.path.join(OUT, "ger_pattern.png"))


def seats():
    img = Image.new("RGB", (256, 256), (245, 245, 242))
    draw = ImageDraw.Draw(img)
    palette = [(226, 58, 62), (42, 108, 206), (242, 188, 48), (46, 164, 104)]
    for y in range(0, 256, 32):
        for x in range(0, 256, 32):
            draw.rounded_rectangle((x + 3, y + 3, x + 29, y + 29), radius=6, fill=palette[((x + y) // 32) % 4])
    img.save(os.path.join(OUT, "seats.png"))


if __name__ == "__main__":
    grass()
    dirt()
    ger_band()
    seats()
    print("textures written")
