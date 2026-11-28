"""Copy AFI's logo and Dalila's mascot from the confidential `Chatbot Dalila/` folder into front/public/afi/ (gitignored).

    python3 -I front/scripts/afi_assets.py "Chatbot Dalila/Dalila use case 1"

The files are AFI's: they stay out of git, like the dump. Without them the front falls back to placeholders.
Needs pdftocairo (poppler) and Pillow.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

src = Path(sys.argv[1])
out = Path(__file__).resolve().parent.parent / "public" / "afi"
out.mkdir(parents=True, exist_ok=True)

with tempfile.TemporaryDirectory() as tmp:
    subprocess.run(["pdftocairo", "-png", "-r", "300", "-singlefile", "-transp", str(src / "LOGO AFI.pdf"), f"{tmp}/logo"], check=True)
    logo = Image.open(f"{tmp}/logo.png").convert("RGBA")
    flat = Image.new("RGB", logo.size, "white")
    flat.paste(logo, mask=logo.getchannel("A"))
    ink = ImageChops.difference(flat, Image.new("RGB", logo.size, "white")).convert("L").point(lambda v: 255 if v > 24 else 0)
    logo = flat.crop(ink.getbbox()).convert("RGBA")  # trim the page's white margins
    logo.thumbnail((600, 600))
    logo.save(out / "logo.png", optimize=True)
    mark = logo.crop((0, 0, int(logo.width * 0.40), logo.height))  # the coloured arcs, left of the lettering, for tight spaces
    mark.thumbnail((128, 128))
    mark.save(out / "logo-mark.png", optimize=True)

m = Image.open(src / "Dalila, mascotte AFI accueillante.png").convert("RGBA")
w, h = m.size
body = m.crop(m.getchannel("A").getbbox())
body.thumbnail((360, 480))
body.save(out / "dalila.png", optimize=True)
side = int(w * 0.36)  # head and shoulders, for the avatar
cx, top = int(w * 0.46), int(h * 0.035)
bust = m.crop((cx - side // 2, top, cx + side // 2, top + side))
bust.thumbnail((192, 192))
bust.save(out / "dalila-avatar.png", optimize=True)
print("written:", ", ".join(p.name for p in sorted(out.iterdir())))
