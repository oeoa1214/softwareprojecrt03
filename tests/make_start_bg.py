import os
from PIL import Image

W, H = 960, 650
inner, outer = (0xF6, 0x74, 0x53), (0xFE, 0x9A, 0x3F)   # 가운데 -> 가장자리
cx, cy = W / 2, H / 2
far = (cx ** 2 + cy ** 2) ** 0.5                          # 가운데에서 모서리까지 거리
img = Image.new("RGB", (W, H))
for y in range(H):
    for x in range(W):
        t = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / far  # 0(가운데) ~ 1(모서리)
        img.putpixel((x, y), tuple(round(a + (b - a) * t) for a, b in zip(inner, outer)))
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "page_tinker", "images", "start_bg.png")
img.save(out)
print("저장:", os.path.normpath(out))
