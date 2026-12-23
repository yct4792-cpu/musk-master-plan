import sys
from PIL import Image, ImageDraw, ImageFont
out = sys.argv[1]
for s in (180, 192, 512):
    im = Image.new("RGB", (s, s), "#14101f"); d = ImageDraw.Draw(im)
    for i in range(s):
        t = i / s
        c = tuple(int(a + (b - a) * t) for a, b in zip((91, 42, 134), (13, 11, 22)))
        d.line([(0, i), (s, i)], fill=c)
    # five status dots in an arc
    cols = ["#0aa826", "#2580e0", "#e09a00", "#e5484d", "#8e939c"]
    r = s * 0.055
    for k, col in enumerate(cols):
        x = s * (0.2 + 0.15 * k); y = s * 0.74
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    try: f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(s * .42))
    except Exception: f = ImageFont.load_default()
    t = "M"; w = d.textlength(t, font=f); d.text(((s - w) / 2, s * .14), t, font=f, fill="white")
    im.save(f"{out}/icon-{s}.png")
