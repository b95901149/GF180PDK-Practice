"""Privacy clean-up of raw screenshots: img/raw/*.png -> img/*.png.

* Explorer: blur the navigation pane (personal folders, network drives).
* Notepad: drop the tab strip (other open files) and the empty right side.
"""
from pathlib import Path

from PIL import Image, ImageFilter

IMG = Path(__file__).resolve().parents[1] / "img"
RAW = IMG / "raw"


def blur(im, box, r=12):
    region = im.crop(box).filter(ImageFilter.GaussianBlur(r))
    im.paste(region, box)
    return im


def main():
    RAW.mkdir(exist_ok=True)
    for p in sorted(IMG.glob("s*.png")):
        raw = RAW / p.name
        if not raw.exists():
            p.replace(raw)
    for raw in sorted(RAW.glob("s*.png")):
        im = Image.open(raw).convert("RGB")
        w, h = im.size
        name = raw.name
        if name.startswith("s02"):            # Explorer
            im = blur(im, (0, 145, 278, h - 30))
        elif name.startswith(("s03", "s04", "s05", "s13")):  # Notepad: no tab strip, only the lines discussed
            rows = {"s03": (40, 620), "s04": (100, 700), "s05": (600, 990), "s13": (40, 500)}[name[:3]]
            im = im.crop((0, rows[0], min(w, 1000), min(h, rows[1])))
        im.save(IMG / name)
        print(name, im.size)


if __name__ == "__main__":
    main()
