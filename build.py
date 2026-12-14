#!/usr/bin/env python3
"""Build the aurora-grub GRUB theme: one complete folder per screen size.

Everything is placed relative to the centre of the screen, so a size also works on
other screen shapes. GRUB can't scale text, which is why there are several sizes.

Needs Pillow, grub2-mkfont (or grub-mkfont), and these fonts in ~/.local/share/fonts:
  Inter 4.0 static TTFs            https://github.com/rsms/inter
  JetBrainsMonoNF/ (Nerd Fonts)    https://github.com/ryanoasis/nerd-fonts
"""
import os, shutil, subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "aurora-grub")
FONTS = os.path.expanduser("~/.local/share/fonts")
MKFONT = shutil.which("grub2-mkfont") or shutil.which("grub-mkfont")
SS = 4  # supersampling for smooth shapes

ACCENT_A = (138, 118, 255)   # violet
ACCENT_B = (86, 196, 255)    # cyan

# name: (scale, background size). Lengths below are for 1080p and get scaled.
SIZES = {
    "720p": (0.75, (1280, 720)),
    "1080p": (1, (1920, 1080)),
    "1440p": (4 / 3, (2560, 1440)),
    "2160p": (2, (2560, 1440)),   # GRUB enlarges it; a soft glow doesn't need 4K
}


def F(file, size):
    return ImageFont.truetype(os.path.join(FONTS, file), size)


def rrect_mask(w, h, r):
    m = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r * SS, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def rrect_line(w, h, r):
    m = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r * SS,
                                        outline=255, width=SS)
    return m.resize((w, h), Image.LANCZOS)


def hgrad(w, h, c0, c1, a0=255, a1=255):
    row = Image.new("RGBA", (w, 1))
    for x in range(w):
        t = x / max(1, w - 1)
        row.putpixel((x, 0), (*(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3)),
                              int(a0 + (a1 - a0) * t)))
    return row.resize((w, h), Image.NEAREST)


def put(im, xy, text, font, fill, anchor="mm"):
    """Draw text as its own layer, so edges stay clean on transparent images."""
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).text(xy, text, font=font, fill=255, anchor=anchor)
    layer = Image.new("RGBA", im.size, (*fill, 0))
    layer.putalpha(m)
    im.alpha_composite(layer)


def background(w, h):
    k = h / 1080
    bg = Image.new("RGB", (w, h), (7, 8, 12))
    aur = Image.new("RGB", (w, h))
    a = ImageDraw.Draw(aur)
    for box, col in [((-420, 520, 860, 1480), (64, 44, 200)),
                     ((380, 760, 1300, 1400), (120, 60, 220)),
                     ((1240, -520, 2380, 460), (0, 104, 150)),
                     ((1500, 700, 2300, 1300), (30, 40, 120))]:
        a.ellipse([v * k for v in box], fill=col)
    aur = aur.filter(ImageFilter.GaussianBlur(240 * k))
    bg = ImageChops.add(bg, Image.eval(aur, lambda v: int(v * 0.62)))
    vig = Image.new("L", (w, h), 0)
    ImageDraw.Draw(vig).ellipse((-w * 0.15, -h * 0.25, w * 1.15, h * 1.25), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(220 * k))
    bg = Image.composite(bg, Image.eval(bg, lambda v: int(v * 0.45)), vig)
    # grain hides banding in the gradients
    grain = Image.eval(Image.effect_noise((w, h), 10), lambda v: max(0, v - 128) // 9)
    return ImageChops.add(bg, Image.merge("RGB", (grain,) * 3))


# ---------------- icons: glyphs inside a soft glass badge ----------------
G, S = 28, 8
INK = (226, 229, 240, 255)

def canvas():
    im = Image.new("RGBA", (G * S, G * S), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)

def g_chip():
    im, d_ = canvas(); n = G * S; lw = int(2 * S); m = int(6.5 * S)
    d_.rounded_rectangle((m, m, n - m, n - m), radius=int(2.5 * S), outline=INK, width=lw)
    i = int(11 * S); d_.rounded_rectangle((i, i, n - i, n - i), radius=S, fill=INK)
    for k in range(3):
        p = m + int((3.5 + k * 4.5) * S)
        d_.line(((p, 2 * S), (p, m)), fill=INK, width=lw)
        d_.line(((p, n - m), (p, n - 2 * S)), fill=INK, width=lw)
        d_.line(((2 * S, p), (m, p)), fill=INK, width=lw)
        d_.line(((n - m, p), (n - 2 * S, p)), fill=INK, width=lw)
    return im

def g_terminal():
    im, d_ = canvas(); n = G * S; lw = int(2 * S); m = int(3 * S)
    d_.rounded_rectangle((m, m + 2 * S, n - m, n - m - 2 * S), radius=int(3 * S),
                         outline=INK, width=lw)
    d_.line(((9 * S, 11 * S), (13 * S, 14 * S), (9 * S, 17 * S)), fill=INK, width=lw,
            joint="curve")
    d_.line(((15 * S, 17 * S), (19 * S, 17 * S)), fill=INK, width=lw)
    return im

def g_recovery():
    im, d_ = canvas(); n = G * S; lw = int(2.2 * S); m = int(4 * S)
    d_.arc((m, m, n - m, n - m), start=-60, end=250, fill=INK, width=lw)
    tx, ty = int(n * 0.70), int(m * 1.15)
    d_.polygon([(tx - 4 * S, ty - 3 * S), (tx + 3 * S, ty + S), (tx - 3 * S, ty + 5 * S)],
               fill=INK)
    return im

LOGO_FONT = "JetBrainsMonoNF/JetBrainsMonoNerdFont-Regular.ttf"

def g_logo(code, size=1.0):
    """OS logo from the Nerd Font (Font Logos, Devicon), scaled to the glyph box."""
    im, _ = canvas(); n = G * S
    big = Image.new("L", (n * 4, n * 4), 0)
    ImageDraw.Draw(big).text((n * 2, n * 2), chr(code), font=F(LOGO_FONT, n * 2),
                             fill=255, anchor="mm")
    big = big.crop(big.getbbox())
    k = n * size / max(big.size)
    big = big.resize((max(1, round(big.width * k)), max(1, round(big.height * k))),
                     Image.LANCZOS)
    im.paste(INK[:3] + (255,), ((n - big.width) // 2, (n - big.height) // 2), big)
    return im

def badge(glyph, tint, ICON, gs):
    b = Image.new("RGBA", (ICON * SS, ICON * SS), (0, 0, 0, 0))
    bd = ImageDraw.Draw(b)
    bd.ellipse((0, 0, ICON * SS - 1, ICON * SS - 1), fill=(*tint, 34),
               outline=(255, 255, 255, 46), width=SS)
    b = b.resize((ICON, ICON), Image.LANCZOS)
    b.alpha_composite(glyph.resize((gs, gs), Image.LANCZOS), ((ICON - gs) // 2,) * 2)
    return b

ICONS = {
    "efi": (g_chip, (150, 120, 255)), "uefi": (g_chip, (150, 120, 255)),
    "memtest": (g_chip, (150, 120, 255)),
    "linux": (g_terminal, (120, 130, 160)), "gnu-linux": (g_terminal, (120, 130, 160)),
    "os": (g_terminal, (120, 130, 160)), "unknown": (g_terminal, (120, 130, 160)),
    "recovery": (g_recovery, (255, 150, 90)),
}
# GRUB looks icons up by menu-entry class. A distro's own entries use the first
# word of GRUB_DISTRIBUTOR (or the os-release ID); entries found by os-prober use
# its label, so some systems need more than one name.
LOGOS = [  # (code point, tint, class names)
    (0xF30A, (80, 120, 255), ["fedora", "kernel"]),
    (0xF31B, (233, 84, 32), ["ubuntu"]),
    (0xF333, (0, 121, 193), ["kubuntu"]),
    (0xF306, (215, 10, 83), ["debian"]),
    (0xF30E, (135, 207, 62), ["linuxmint", "mint"]),
    (0xF32A, (72, 185, 199), ["pop"]),
    (0xF309, (100, 160, 230), ["elementary"]),
    (0xF32F, (21, 166, 240), ["zorin"]),
    (0xF331, (30, 180, 150), ["neon"]),
    (0xF327, (54, 123, 240), ["kali"]),
    (0xF329, (5, 238, 255), ["parrot"]),
    (0xF33F, (150, 160, 180), ["mx"]),
    (0xF307, (120, 110, 170), ["devuan"]),
    (0xF321, (0, 130, 250), ["deepin"]),
    (0xF303, (23, 147, 209), ["arch", "archlinux"]),
    (0xF312, (53, 191, 92), ["manjaro", "manjarolinux"]),
    (0xF322, (127, 63, 191), ["endeavouros"]),
    (0xF337, (190, 90, 200), ["garuda"]),
    (0xF31F, (16, 160, 204), ["artix"]),
    (0xF314, (115, 186, 37), ["opensuse", "suse", "sles"]),
    (0xF316, (238, 0, 0), ["rhel", "redhat", "red"]),
    (0xF304, (160, 80, 160), ["centos"]),
    (0xF32B, (16, 185, 129), ["rocky"]),
    (0xF31D, (240, 170, 60), ["almalinux"]),
    (0xF380, (200, 60, 60), ["nobara"]),
    (0xF310, (35, 151, 212), ["mageia"]),
    (0xF30D, (150, 140, 210), ["gentoo"]),
    (0xF313, (82, 119, 195), ["nixos"]),
    (0xF32E, (71, 128, 97), ["void"]),
    (0xF32D, (82, 148, 226), ["solus"]),
    (0xF318, (110, 130, 220), ["slackware"]),
    (0xF300, (13, 89, 127), ["alpine"]),
    (0xF30C, (200, 40, 40), ["freebsd"]),
    (0xF302, (170, 175, 190), ["macosx", "macos", "darwin"]),
]
for code, tint, names in LOGOS:
    for name in names:
        ICONS[name] = (lambda code=code: g_logo(code), tint)

# Windows logos are solid squares, so they are drawn a little smaller to balance.
# GRUB calls most Windows entries just "windows", whatever the version.
for code, names in [(0xE8E5, ["windows", "windows11"]), (0xE70F, ["windows10"])]:
    for name in names:
        ICONS[name] = (lambda code=code: g_logo(code, 0.85), (60, 170, 255))


GLYPHS = {name: (draw(), tint) for name, (draw, tint) in ICONS.items()}
RANGES = "0x20-0x7E,0xA0-0x17F,0x2013-0x2026,0x2190-0x21FF"


def grub_font(out, file, name, size, ranges=RANGES):
    """Convert a font and return the name GRUB knows it by (mkfont adds to ours)."""
    path = os.path.join(out, f"{name.replace(' ', '-').lower()}-{size}.pf2")
    subprocess.run([MKFONT, "-s", str(size), "-n", name, "-r", ranges, "-o", path,
                    os.path.join(FONTS, file)], check=True, stderr=subprocess.DEVNULL)
    with open(path, "rb") as f:
        head = f.read(256)
    i = head.index(b"NAME") + 4
    n = int.from_bytes(head[i:i + 4], "big")
    return head[i + 4:i + 4 + n].rstrip(b"\0").decode()


def build(size, k, bg_size):
    out = os.path.join(OUT, size)
    os.makedirs(os.path.join(out, "icons"))
    px = lambda v: round(v * k)
    save = lambda im, name: im.save(os.path.join(out, name), optimize=True)

    save(background(*bg_size), "background.png")

    # ---- card, with its shadow and headings ----
    cw, ch, r, pad = px(860), px(588), px(28), px(110)
    card = Image.new("RGBA", (cw + 2 * pad, ch + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("L", card.size, 0)
    sh.paste(150, (pad + px(10), pad + px(34)), rrect_mask(cw - px(20), ch - px(10), r))
    card.putalpha(sh.filter(ImageFilter.GaussianBlur(38 * k)))
    # fade the shadow out before the image ends, so it leaves no visible edge
    fade = Image.new("L", card.size, 0)
    e = pad // 4
    fade.paste(255, (e, e, card.width - e, card.height - e))
    card.putalpha(ImageChops.multiply(card.getchannel("A"),
                                      fade.filter(ImageFilter.GaussianBlur(e / 2.5))))
    glass = Image.new("RGBA", (cw, ch), (19, 20, 28, 255))
    glass.putalpha(rrect_mask(cw, ch, r).point(lambda v: int(v * 0.86)))
    card.alpha_composite(glass, (pad, pad))
    line = Image.new("RGBA", (cw, ch), (255, 255, 255, 255))
    fall = Image.linear_gradient("L").resize((cw, ch)).point(lambda v: int(67 - v * 0.19))
    line.putalpha(ImageChops.multiply(rrect_line(cw, ch, r), fall))
    card.alpha_composite(line, (pad, pad))
    mid = card.width / 2
    f, track = F("Inter-SemiBold.ttf", px(12)), 3.2 * k
    x = mid - (sum(f.getlength(c) for c in "BOOT MENU") + track * 8) / 2
    for c in "BOOT MENU":
        put(card, (x, pad + px(56)), c, f, (168, 152, 255), "lm")
        x += f.getlength(c) + track
    put(card, (mid, pad + px(102)), "Choose your system",
        F("InterDisplay-Light.ttf", px(38)), (242, 243, 248))
    save(card, "card.png")

    # ---- key hints ----
    kf, lf = F("Inter-Medium.ttf", px(12)), F("Inter-Regular.ttf", px(13))
    kh = px(24)
    parts = []
    for key, lab in [("↑ ↓", "select"), ("Enter", "boot"), ("E", "edit"), ("C", "console")]:
        parts.append((key, lab, max(kh, int(kf.getlength(key)) + 2 * px(9)),
                      int(lf.getlength(lab)) + 1))
    hw = sum(a + px(8) + b for _, _, a, b in parts) + px(30) * 3
    hints = Image.new("RGBA", (hw, kh), (0, 0, 0, 0))
    x = 0
    for key, lab, a, b in parts:
        for mask, alpha in ((rrect_mask(a, kh, px(7)), 14), (rrect_line(a, kh, px(7)), 40)):
            cap = Image.new("RGBA", (a, kh), (255, 255, 255, 255))
            cap.putalpha(mask.point(lambda v, alpha=alpha: v * alpha // 255))
            hints.alpha_composite(cap, (x, 0))
        put(hints, (x + a / 2, kh / 2), key, kf, (206, 210, 222))
        put(hints, (x + a + px(8), kh / 2), lab, lf, (128, 134, 152), "lm")
        x += a + px(8) + b + px(30)
    save(hints, "hints.png")

    # ---- selection highlight (9 slices) ----
    # GRUB draws the border slices outside item_height, so a row is item_h + 2 * c.
    # Other rows get an invisible box of the same size, which keeps them aligned.
    c, row = px(12), px(56)
    pw = px(160)
    pill = hgrad(pw, row, ACCENT_A, ACCENT_B, 70, 14)
    pill.putalpha(ImageChops.multiply(pill.getchannel("A"), rrect_mask(pw, row, c)))
    edge = hgrad(pw, row, (190, 178, 255), (150, 220, 255), 150, 30)
    edge.putalpha(ImageChops.multiply(edge.getchannel("A"), rrect_line(pw, row, c)))
    pill.alpha_composite(edge)
    xs, ys = (0, c, pw - c, pw), (0, c, row - c, row)
    for j, v in enumerate(("n", "", "s")):
        for i, u in enumerate(("w", "", "e")):
            piece = pill.crop((xs[i], ys[j], xs[i + 1], ys[j + 1]))
            save(piece, f"select_{v + u or 'c'}.png")
            save(Image.new("RGBA", piece.size, (0, 0, 0, 0)), f"item_{v + u or 'c'}.png")

    # ---- countdown bar ----
    # GRUB never draws a bar shorter than a line of text, so the thin stripe sits
    # in the middle of a taller transparent image.
    bar_h, stripe = max(32, px(32)), max(3, px(4))
    for name, left, right, alpha in (("progress_bar", (255,) * 3, (255,) * 3, 22),
                                     ("progress_highlight", ACCENT_A, ACCENT_B, 255)):
        s = hgrad(64, stripe, left, right, alpha, alpha)
        s.putalpha(ImageChops.multiply(s.getchannel("A"), rrect_mask(64, stripe, stripe / 2)))
        full = Image.new("RGBA", (64, bar_h), (0, 0, 0, 0))
        full.paste(s, (0, (bar_h - stripe) // 2))
        for part, a, b in (("w", 0, 2), ("c", 2, 62), ("e", 62, 64)):
            save(full.crop((a, 0, b, bar_h)), f"{name}_{part}.png")

    # ---- scrollbar, shown only when the menu is longer than five entries ----
    sw = max(4, px(4))
    for name, col in (("scroll_frame", (255, 255, 255, 16)), ("scroll_thumb", (150, 140, 255, 200))):
        save(Image.new("RGBA", (sw, 8), col), f"{name}_c.png")

    icon = px(36)
    for name, (glyph, tint) in GLYPHS.items():
        save(badge(glyph, tint, icon, px(18)), f"icons/{name}.png")

    regular = grub_font(out, "Inter-Regular.ttf", "Inter", px(19))
    bold = grub_font(out, "Inter-SemiBold.ttf", "Inter SemiBold", px(19))
    small = grub_font(out, "Inter-Medium.ttf", "Inter Medium", px(13))
    mono = grub_font(out, "JetBrainsMonoNF/JetBrainsMonoNerdFontMono-Regular.ttf",
                     "JetBrains Mono", max(14, px(16)), RANGES + ",0x2500-0x25FF")

    def at(v):
        """Position measured from the centre of the screen."""
        return f"50%{v:+d}"

    menu_w = px(780)
    with open(os.path.join(out, "theme.txt"), "w") as f:
        f.write(f"""\
# aurora-grub {size}. Generated by build.py; edit that instead.

title-text: ""
desktop-image: "background.png"
desktop-image-scale-method: "crop"
desktop-color: "#07080c"
terminal-font: "{mono}"
terminal-left: "0"
terminal-top: "0"
terminal-width: "100%"
terminal-height: "100%"
terminal-border: "0"

+ boot_menu {{
  left = {at(-(menu_w // 2))}
  top = {at(-px(140))}
  width = {menu_w}
  height = {5 * row + 5 * px(6)}
  item_font = "{regular}"
  selected_item_font = "{bold}"
  item_color = "#969cb0"
  selected_item_color = "#ffffff"
  icon_width = {icon}
  icon_height = {icon}
  item_icon_space = {px(14)}
  item_height = {row - 2 * c}
  item_padding = 0
  item_spacing = {px(6) + 2 * c}
  item_pixmap_style = "item_*.png"
  selected_item_pixmap_style = "select_*.png"
  scrollbar = true
  scrollbar_width = {sw}
  scrollbar_slice = "center"
  scrollbar_left_pad = {px(10)}
  scrollbar_frame = "scroll_frame_*.png"
  scrollbar_thumb = "scroll_thumb_*.png"
}}

+ progress_bar {{
  id = "__timeout__"
  left = {at(-(menu_w // 2))}
  top = {at(px(210) - bar_h // 2)}
  width = {menu_w}
  height = {bar_h}
  show_text = false
  font = "{small}"
  bar_style = "progress_bar_*.png"
  highlight_style = "progress_highlight_*.png"
}}

+ label {{
  id = "__timeout__"
  left = {at(-(menu_w // 2))}
  top = {at(px(226))}
  width = {menu_w}
  align = "center"
  text = "Starting automatically in %d s"
  font = "{small}"
  color = "#8a90a4"
}}

# GRUB draws later items underneath earlier ones, so the card goes last.
+ image {{
  left = {at(-(card.width // 2))}
  top = {at(-px(304) - pad)}
  width = {card.width}
  height = {card.height}
  file = "card.png"
}}

+ image {{
  left = {at(-(hw // 2))}
  top = 100%-{px(72) + kh // 2}
  width = {hw}
  height = {kh}
  file = "hints.png"
}}
""")
    print(f"built {size}")


shutil.rmtree(OUT, ignore_errors=True)
for size, (k, bg_size) in SIZES.items():
    build(size, k, bg_size)
