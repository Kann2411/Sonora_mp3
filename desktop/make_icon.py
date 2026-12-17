"""Genera desktop/sonora.ico (cuadro naranja redondeado con una nota musical)."""
from pathlib import Path

from PIL import Image, ImageDraw

S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((0, 0, S - 1, S - 1), radius=60, fill=(255, 107, 61, 255))

white = (255, 255, 255, 255)
# dos notas unidas (corchea doble)
d.ellipse((52, 160, 112, 208), fill=white)      # cabeza izquierda
d.ellipse((142, 140, 202, 188), fill=white)     # cabeza derecha
d.rectangle((98, 70, 112, 186), fill=white)     # plica izquierda
d.rectangle((188, 50, 202, 166), fill=white)    # plica derecha
d.polygon([(98, 70), (202, 46), (202, 76), (98, 100)], fill=white)  # barra

out = Path(__file__).with_name("sonora.ico")
img.save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print(f"Icono creado: {out}")
