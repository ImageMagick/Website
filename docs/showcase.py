#!/usr/bin/env python3
"""Build the ImageMagick showcase from image/showcase/rose.jpg.

  python3 showcase.py            run every command, write image/showcase/ and examples/index.html
  python3 showcase.py --page     rewrite examples/index.html only

Needs ImageMagick 7.1.2-40 or later with JPEG and WebP support ("magick", or set
MAGICK=/path/to/magick). Each tile is made by running the exact command that the
page prints. To add a tile, add a line to TILES.
"""
import html, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGES = ROOT / "image/showcase"
PAGE = ROOT / "examples/index.html"
MAGICK = os.environ.get("MAGICK", "magick")

# The pictures the examples start from. The second and third are made from the first.
SOURCES = {
    "noisy.jpg": "magick rose.jpg -seed 5 -attenuate 2 +noise Gaussian noisy.jpg",
    "faded.jpg": "magick rose.jpg +level 25%,65% faded.jpg",
}


def T(name, ops, anchor, src="rose.jpg", cmd=None, note=None):
    s = slug(name)
    return dict(name=name, ops=ops, anchor=anchor, src=src, slug=s, note=note,
                cmd=cmd or f"magick {src} {ops} {s}.png")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


NOISY, FADED = "noisy.jpg", "faded.jpg"
TILES = {
    "Resize and crop": [
        T("Resize", "-resize 60%", "resize"),
        T("Adaptive Resize", "-adaptive-resize 60%", "adaptive-resize"),
        T("Sample", "-sample 60%", "sample"),
        T("Scale", "-scale 5% -scale 2000%", "scale"),
        T("Crop", "-crop 300x300+230+60 +repage", "crop"),
        T("Shave", "-shave 110x60", "shave"),
    ],
    "Rotate and distort": [
        T("Flip", "-flip", "flip"),
        T("Flop", "-flop", "flop"),
        T("Rotate", "-background none -rotate 30", "rotate"),
        T("Shear", "-alpha set -background none -shear 20x10", "shear"),
        T("Roll", "-roll +240+160", "roll"),
        T("Distort", "-virtual-pixel none -distort Arc 60", "distort"),
        T("Swirl", "-swirl 180", "swirl"),
        T("Implode", "-implode 0.5", "implode"),
        T("Explode", "-implode -1", "implode"),
        T("Wave", "-background none -wave 25x240", "wave"),
    ],
    "Color": [
        T("Grayscale", "-grayscale Brightness", "grayscale"),
        T("Monochrome", "-channel R -separate -monochrome", "monochrome"),
        T("Negate", "-negate", "negate"),
        T("Tint", "-fill gold -tint 100", "tint"),
        T("Modulate", "-modulate 100,130,40", "modulate"),
        T("Colorspace", "-colorspace Lab -set colorspace sRGB", "colorspace"),
        T("Color Matrix", '-color-matrix "0 0 1  0 1 0  1 0 0"', "color-matrix"),
        T("Channel", "-channel R -separate", "channel"),
        T("Solarize", "-solarize 30%", "solarize"),
        T("Posterize", "-posterize 3", "posterize"),
        T("Quantize", "+dither -colors 6", "colors"),
        T("Segment", "-segment 1x1", "segment"),
    ],
    "Tone and contrast": [
        T("Auto Level", "-auto-level", "auto-level", FADED),
        T("Normalize", "-normalize", "normalize", FADED),
        T("Level", "-level 25%,50%", "level", FADED),
        T("Linear Stretch", "-linear-stretch 2%x2%", "linear-stretch", FADED),
        T("Contrast Stretch", "-contrast-stretch 2%x4%", "contrast-stretch", FADED),
        T("Contrast", "-brightness-contrast 0x50", "brightness-contrast", FADED),
        T("Sigmoidal Contrast", "-sigmoidal-contrast 12x40%", "sigmoidal-contrast", FADED),
        T("Gamma", "-gamma 2", "gamma"),
        T("Auto Gamma", "-auto-gamma", "auto-gamma"),
        T("Equalize", "-equalize", "equalize"),
        T("Retinex", "-retinex 1x1+240+3", "retinex", note="Needs 7.1.2-40 or later"),
    ],
    "Blur and sharpen": [
        T("Blur", "-blur 0x8", "blur"),
        T("Gaussian Blur", "-gaussian-blur 0x5", "gaussian-blur"),
        T("Adaptive Blur", "-adaptive-blur 0x8", "adaptive-blur"),
        T("Motion Blur", "-motion-blur 0x20+45", "motion-blur"),
        T("Rotational Blur", "-rotational-blur 12", "rotational-blur"),
        T("Sharpen", "-sharpen 0x6", "sharpen"),
        T("Adaptive Sharpen", "-adaptive-sharpen 0x6", "adaptive-sharpen"),
        T("Unsharp Mask", "-unsharp 0x6+3+0", "unsharp"),
        T("Convolve", '-convolve "-1,-1,-1 -1,9,-1 -1,-1,-1"', "convolve"),
    ],
    "Noise": [
        T("Add Noise", "-attenuate 2 +noise Laplacian", "noise"),
        T("Despeckle", "-despeckle -despeckle -despeckle", "despeckle", NOISY),
        T("Median Filter", "-statistic Median 9x9", "statistic", NOISY),
        T("Mode", "-statistic Mode 9x9", "statistic"),
        T("Reduce Noise", "-statistic Nonpeak 9x9", "statistic", NOISY),
        T("Wavelet Denoise", "-wavelet-denoise 25%", "wavelet-denoise", NOISY),
        T("Kuwahara", "-kuwahara 5", "kuwahara", NOISY),
    ],
    "Artistic effects": [
        T("Charcoal", "-charcoal 2", "charcoal"),
        T("Sketch", "-colorspace Gray -sketch 0x20+120", "sketch"),
        T("Oil Paint", "-paint 9", "paint"),
        T("Emboss", "-emboss 0x2", "emboss"),
        T("Shade", "-channel R -separate -shade 120x30", "shade"),
        T("Spread", "-spread 12", "spread"),
        T("Vignette", "-background white -vignette 0x40", "vignette"),
        T("Polaroid", "-caption Magick -gravity center -background none -polaroid -5", "polaroid"),
        T("Fx", '-fx "u*(1+sin(i/12))"', "fx"),
        T("Encipher", "-encipher key.txt", "encipher",
          cmd="echo Magick > key.txt && magick rose.jpg -encipher key.txt encipher.png"),
    ],
    "Edges, thresholds and shape": [
        T("Detect Edges", "-edge 2", "edge"),
        T("Auto Threshold", "-channel R -separate -auto-threshold Otsu", "auto-threshold"),
        T("Adaptive Threshold", "-channel R -separate -lat 25x25+3%", "lat"),
        T("Morphology", "-morphology Dilate Diamond:6", "morphology"),
    ],
    "Borders, text and overlays": [
        T("Border", "-bordercolor gold -border 24", "border"),
        T("Frame", "-mattecolor gray -frame 40x40+10+10", "frame"),
        T("Raise", "-raise 30", "raise"),
        T("Annotate", "-gravity southwest -fill white -pointsize 90 -annotate +20+10 Magick", "annotate"),
        T("Draw", '-fill none -stroke gold -strokewidth 6 -draw "circle 380,270 380,70"', "draw"),
        T("Composite", "wizard: -geometry x220+20+20 -composite", "composite"),
    ],
    "Images from scratch": [
        T("Gradient", "gradient:dodgerblue-gold", "size",
          cmd="magick -size 720x480 gradient:dodgerblue-gold gradient.png"),
        T("Plasma", "plasma:fractal", "seed",
          cmd="magick -size 720x480 -seed 7 plasma:fractal plasma.png"),
    ],
}
ALL = [t for ts in TILES.values() for t in ts]
esc = html.escape


def run(cmd, tmp, out):
    r = subprocess.run(re.sub(r"\bmagick (?=\w+\.jpg|-size)", lambda _: f'"{MAGICK}" ', cmd),
                       shell=True, cwd=tmp, capture_output=True, text=True)
    if r.returncode or r.stderr or not (Path(tmp) / out).exists():
        sys.exit(f"Failed: {cmd}\n{r.stderr}")


def build_images():
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copy(IMAGES / "rose.jpg", tmp)
        for name, cmd in SOURCES.items():
            run(cmd, tmp, name)
            shutil.copy(Path(tmp) / name, IMAGES)
        for t in ALL:
            out = f"{t['slug']}.png"
            run(t["cmd"], tmp, out)
            # Show at 2/3 size so that size changes stay visible; shrink only what doesn't fit.
            subprocess.run([MAGICK, out, "-resize", "66.667%", "-resize", "480x320>",
                            "-background", "none", "-gravity", "center", "-extent", "480x320",
                            "-strip", "-quality", "82", IMAGES / f"{t['slug']}.webp"], check=True, cwd=tmp)


def tile(t):
    # Keep option names such as -auto-level from breaking at their hyphens.
    code = " ".join(f"<span>{esc(w)}</span>" if re.match(r"[-+][a-z]", w) else esc(w) for w in t["ops"].split())
    extra = ""
    if t["src"] != "rose.jpg":
        extra += f'\n            <span class="sc-note">Starts from {t["src"]}</span>'
    if t["note"]:
        extra += f'\n            <span class="sc-note">{esc(t["note"])}</span>'
    return f"""      <div class="col sc-item" id="{t['slug']}">
        <figure class="card im-card h-100 mb-0 overflow-hidden">
          <img class="sc-img" src="/image/showcase/{t['slug']}.webp" alt="{esc(t['name'])} example" width="480" height="320" loading="lazy">
          <figcaption class="p-3 d-flex flex-column flex-grow-1">
            <a class="fw-semibold text-decoration-none" href="/command-line-options/#{t['anchor']}">{esc(t['name'])}</a>{extra}
            <code class="sc-code">{code}</code>
            <button type="button" class="btn btn-sm btn-outline-secondary mt-auto sc-copy" data-cmd="{esc(t['cmd'])}" aria-label="Copy the {esc(t['name'])} command">Copy command</button>
          </figcaption>
        </figure>
      </div>
"""


def build_page():
    nav = "\n".join(f'    <a class="btn btn-sm btn-outline-secondary rounded-pill" href="#s-{slug(c)}">{esc(c)}</a>' for c in TILES)
    body = "\n".join(
        f"""  <section class="sc-section" aria-labelledby="s-{slug(c)}">
    <h2 class="h4" id="s-{slug(c)}">{esc(c)}</h2>
    <div class="row row-cols-2 row-cols-md-3 g-3">
{''.join(map(tile, ts))}    </div>
  </section>
""" for c, ts in TILES.items())
    page = (ROOT / "template.html").read_text()
    for k, v in {"@COUNT@": str(len(ALL)), "@NOISY@": esc(SOURCES["noisy.jpg"]),
                 "@FADED@": esc(SOURCES["faded.jpg"]), "@NAV@": nav, "@SECTIONS@": body}.items():
        page = page.replace(k, v)
    PAGE.parent.mkdir(exist_ok=True)
    PAGE.write_text(page)
    print(len(ALL), "tiles")


if "--page" not in sys.argv:
    build_images()
build_page()
