#!/usr/bin/env python3
"""Build the aurora-grub GRUB theme (1920x1080) and a preview mockup.

Static design (glass card, shadow, headings, keycap hints) is baked into the
background; GRUB only draws the dynamic parts (menu, icons, countdown).

Needs Pillow, grub2-mkfont (or grub-mkfont), and these fonts in ~/.local/share/fonts:
  Inter 4.0 static TTFs            https://github.com/rsms/inter
  JetBrainsMonoNF/ (Nerd Fonts)    https://github.com/ryanoasis/nerd-fonts
"""
import os, shutil, subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "aurora-grub")
FONTS = os.path.expanduser("~/.local/share/fonts")
W, H = 1920, 1080
CX, CY = W // 2, H // 2
SS = 4  # supersampling for smooth shapes
os.makedirs(os.path.join(OUT, "icons"), exist_ok=True)

ACCENT_A = (138, 118, 255)   # violet
ACCENT_B = (86, 196, 255)    # cyan

# Layout (shared by theme.txt and preview)
CARD_W, CARD_TOP, CARD_BOT = 860, 236, 824
# GRUB draws the selection box's border pieces OUTSIDE the item_height
# content area (gui_list.c draw_menu), so: visible pill = ITEM_H + 2*PAD.
MENU_W, MENU_TOP, MENU_H = 780, 400, 310
PAD = 12                      # corner/border piece size of select_* and item_*
PILL_H, GAP = 56, 6           # visible pill height, gap between pills
ITEM_H = PILL_H - 2 * PAD     # GRUB item_height  (32)
ITEM_SP = GAP + 2 * PAD       # GRUB item_spacing (30)
ICON, ICON_SP = 36, 14
BAR_TOP, LABEL_TOP = 748, 766


def F(file, size):
    return ImageFont.truetype(os.path.join(FONTS, file), size)


def rrect_mask(w, h, r):
    m = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w * SS - 1, h * SS - 1), r * SS, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def hgrad(w, h, c0, c1, a0=255, a1=255):
    g = Image.new("RGBA", (w, h))
    px = g.load()
    for x in range(w):
        t = x / max(1, w - 1)
        col = tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))
        a = int(a0 + (a1 - a0) * t)
        for y in range(h):
            px[x, y] = (*col, a)
    return g


def tracked(draw, xy, text, font, fill, track):
    """Draw letter-spaced text centred on xy."""
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2
    for ch, w in zip(text, widths):
        draw.text((x, xy[1]), ch, font=font, fill=fill, anchor="lm")
        x += w + track


# ---------------- background: ink + aurora + vignette + grain ----------------
bg = Image.new("RGB", (W, H), (7, 8, 12))
aur = Image.new("RGB", (W, H), (0, 0, 0))
a = ImageDraw.Draw(aur)
a.ellipse((-420, 520, 860, 1480), fill=(64, 44, 200))
a.ellipse((380, 760, 1300, 1400), fill=(120, 60, 220))
a.ellipse((1240, -520, 2380, 460), fill=(0, 104, 150))
a.ellipse((1500, 700, 2300, 1300), fill=(30, 40, 120))
aur = aur.filter(ImageFilter.GaussianBlur(240))
bg = ImageChops.add(bg, Image.eval(aur, lambda v: int(v * 0.62)))
# vignette
vig = Image.new("L", (W, H), 0)
ImageDraw.Draw(vig).ellipse((-W * 0.15, -H * 0.25, W * 1.15, H * 1.25), fill=255)
vig = vig.filter(ImageFilter.GaussianBlur(220))
bg = Image.composite(bg, Image.eval(bg, lambda v: int(v * 0.45)), vig)
bg = bg.convert("RGBA")

# ---------------- glass card ----------------
cx0, cy0 = CX - CARD_W // 2, CARD_TOP
cw, ch = CARD_W, CARD_BOT - CARD_TOP
R = 28
# shadow
sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
sh.paste((0, 0, 0, 150), (cx0 + 10, cy0 + 34), rrect_mask(cw - 20, ch - 10, R))
sh = sh.filter(ImageFilter.GaussianBlur(46))
bg.alpha_composite(sh)
# frosted fill: heavy blur of what is behind, lifted slightly
m = 120
behind = bg.crop((cx0 - m, cy0 - m, cx0 + cw + m, cy0 + ch + m)).filter(
    ImageFilter.GaussianBlur(48)).crop((m, m, m + cw, m + ch))
behind = Image.blend(behind, Image.new("RGBA", (cw, ch), (255, 255, 255, 255)), 0.045)
tint = Image.new("RGBA", (cw, ch), (18, 20, 30, 255))
behind = Image.blend(behind, tint, 0.35)
mask = rrect_mask(cw, ch, R)
bg.paste(behind, (cx0, cy0), mask)
# border: brighter on top, fading down
bord = Image.new("L", (cw * SS, ch * SS), 0)
ImageDraw.Draw(bord).rounded_rectangle((0, 0, cw * SS - 1, ch * SS - 1), R * SS,
                                       outline=255, width=SS)
bord = bord.resize((cw, ch), Image.LANCZOS)
fade = Image.linear_gradient("L").resize((cw, ch)).point(lambda v: int(60 - v * 0.17))
bord = ImageChops.multiply(bord, fade.point(lambda v: min(255, v * 4)))
bg.paste((255, 255, 255, 255), (cx0, cy0),
         bord.point(lambda v: int(v * 0.28)))

# ---------------- baked type ----------------
d = ImageDraw.Draw(bg)
tracked(d, (CX, 292), "BOOT MENU", F("Inter-SemiBold.ttf", 12), (168, 152, 255), 3.2)
d.text((CX, 338), "Choose your system", font=F("InterDisplay-Light.ttf", 38),
       fill=(242, 243, 248), anchor="mm")

# footer keycaps
groups = [("↑ ↓", "select"), ("Enter", "boot"), ("E", "edit"), ("C", "console")]
kf, lf = F("Inter-Medium.ttf", 12), F("Inter-Regular.ttf", 13)
kh, kpad, gap_in, gap_out = 24, 9, 8, 30
parts = []
for k, lab in groups:
    kw = max(kh, int(d.textlength(k, font=kf)) + 2 * kpad)
    parts.append((k, lab, kw, int(d.textlength(lab, font=lf))))
total = sum(kw + gap_in + lw for _, _, kw, lw in parts) + gap_out * (len(parts) - 1)
x, fy = CX - total // 2, H - 72
for k, lab, kw, lw in parts:
    cap = Image.new("RGBA", (kw * SS, kh * SS), (0, 0, 0, 0))
    ImageDraw.Draw(cap).rounded_rectangle((0, 0, kw * SS - 1, kh * SS - 1), 7 * SS,
                                          fill=(255, 255, 255, 14),
                                          outline=(255, 255, 255, 40), width=SS)
    bg.alpha_composite(cap.resize((kw, kh), Image.LANCZOS), (x, fy - kh // 2))
    d.text((x + kw / 2, fy), k, font=kf, fill=(206, 210, 222), anchor="mm")
    d.text((x + kw + gap_in, fy), lab, font=lf, fill=(112, 118, 136), anchor="lm")
    x += kw + gap_in + lw + gap_out

# grain (kills banding in the gradients)
noise = Image.effect_noise((W, H), 10).convert("RGB")
grain = Image.eval(noise, lambda v: max(0, v - 128) // 9)
bg = ImageChops.add(bg.convert("RGB"), grain)
bg.save(os.path.join(OUT, "background.png"), optimize=True)
old = os.path.join(OUT, "background.jpg")
if os.path.exists(old):
    os.remove(old)

# ---------------- selection highlight (9-slice, horizontal gradient) ----------------
PW, PH, PR = 160, PILL_H, PAD
fill = hgrad(PW * SS, PH * SS, ACCENT_A, ACCENT_B, 70, 14)
line = hgrad(PW * SS, PH * SS, (190, 178, 255), (150, 220, 255), 150, 30)
fm = Image.new("L", (PW * SS, PH * SS), 0)
ImageDraw.Draw(fm).rounded_rectangle((0, 0, PW * SS - 1, PH * SS - 1), PR * SS, fill=255)
lm = Image.new("L", (PW * SS, PH * SS), 0)
ImageDraw.Draw(lm).rounded_rectangle((0, 0, PW * SS - 1, PH * SS - 1), PR * SS,
                                     outline=255, width=SS)
pill = Image.new("RGBA", (PW * SS, PH * SS), (0, 0, 0, 0))
fill.putalpha(ImageChops.multiply(fill.getchannel("A"), fm))
line.putalpha(ImageChops.multiply(line.getchannel("A"), lm))
pill.alpha_composite(fill)
pill.alpha_composite(line)
pill = pill.resize((PW, PH), Image.LANCZOS)
c = PR
boxes = {
    "nw": (0, 0, c, c), "n": (c, 0, PW - c, c), "ne": (PW - c, 0, PW, c),
    "w": (0, c, c, PH - c), "c": (c, c, PW - c, PH - c), "e": (PW - c, c, PW, PH - c),
    "sw": (0, PH - c, c, PH), "s": (c, PH - c, PW - c, PH), "se": (PW - c, PH - c, PW, PH),
}
for k, b in boxes.items():
    pill.crop(b).save(os.path.join(OUT, f"select_{k}.png"))
    # invisible box for unselected items with identical padding, so selected and
    # unselected rows put their icon/text at the same offsets
    Image.new("RGBA", (b[2] - b[0], b[3] - b[1]), (0, 0, 0, 0)).save(
        os.path.join(OUT, f"item_{k}.png"))

# ---------------- countdown bar pixmaps (w/c/e only) ----------------
BH = 4
def bar_pieces(prefix, left, right, alpha_l, alpha_r):
    full = hgrad(64 * SS, BH * SS, left, right, alpha_l, alpha_r)
    mk = Image.new("L", full.size, 0)
    ImageDraw.Draw(mk).rounded_rectangle((0, 0, full.width - 1, full.height - 1),
                                         BH * SS // 2, fill=255)
    full.putalpha(ImageChops.multiply(full.getchannel("A"), mk))
    full = full.resize((64, BH), Image.LANCZOS)
    full.crop((0, 0, 2, BH)).save(os.path.join(OUT, f"{prefix}_w.png"))
    full.crop((2, 0, 62, BH)).save(os.path.join(OUT, f"{prefix}_c.png"))
    full.crop((62, 0, 64, BH)).save(os.path.join(OUT, f"{prefix}_e.png"))
    return full
bar_track = bar_pieces("progress_bar", (255, 255, 255), (255, 255, 255), 22, 22)
bar_hi = bar_pieces("progress_highlight", ACCENT_A, ACCENT_B, 255, 255)

# ---------------- icons: line glyphs inside a soft glass badge ----------------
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

def badge(glyph, tint):
    b = Image.new("RGBA", (ICON * SS, ICON * SS), (0, 0, 0, 0))
    bd = ImageDraw.Draw(b)
    bd.ellipse((0, 0, ICON * SS - 1, ICON * SS - 1), fill=(*tint, 34),
               outline=(255, 255, 255, 46), width=SS)
    b = b.resize((ICON, ICON), Image.LANCZOS)
    gs = 18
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

icon_imgs = {}
for cls, (fn, tint) in ICONS.items():
    im = badge(fn(), tint)
    im.save(os.path.join(OUT, "icons", f"{cls}.png"))
    icon_imgs[cls] = im

# ---------------- GRUB fonts ----------------
MKFONT = shutil.which("grub2-mkfont") or shutil.which("grub-mkfont")
RANGES = "0x20-0x7E,0xA0-0x17F,0x2013-0x2026,0x2190-0x21FF"
for f, name, size in [("Inter-Regular.ttf", "Inter Regular", 19),
                      ("Inter-SemiBold.ttf", "Inter SemiBold", 19),
                      ("Inter-Medium.ttf", "Inter Medium", 13)]:
    subprocess.run([MKFONT, "-s", str(size), "-n", f"{name} {size}", "-r", RANGES,
                    "-o", os.path.join(OUT, f"{name.replace(' ', '-').lower()}-{size}.pf2"),
                    os.path.join(FONTS, f)], check=True, stderr=subprocess.DEVNULL)
# Console font: plain text, box drawing and blocks only (no Nerd Font icons).
subprocess.run([MKFONT, "-s", "16", "-n", "JetBrains Mono 16", "-r", RANGES + ",0x2500-0x25FF",
                "-o", os.path.join(OUT, "jetbrains-mono-16.pf2"),
                os.path.join(FONTS, "JetBrainsMonoNF/JetBrainsMonoNerdFontMono-Regular.ttf")],
               check=True, stderr=subprocess.DEVNULL)

# ---------------- preview mockup ----------------
pv = Image.open(os.path.join(OUT, "background.png")).convert("RGBA")
dr = ImageDraw.Draw(pv)
entries = [("Fedora Linux", "fedora"), ("Ubuntu", "ubuntu"), ("Arch Linux", "arch"),
           ("Windows Boot Manager", "windows"), ("UEFI Firmware Settings", "efi")]
mx = CX - MENU_W // 2
fsel, fnorm = F("Inter-SemiBold.ttf", 19), F("Inter-Regular.ttf", 19)
# mirrors grub-core/gfxmenu/gui_list.c draw_menu (item_padding = 0)
for i, (e, cls) in enumerate(entries):
    item_top = MENU_TOP + i * (ITEM_H + ITEM_SP)
    if i == 0:
        sel = Image.new("RGBA", (MENU_W, PILL_H))
        for k, b in boxes.items():
            p = Image.open(os.path.join(OUT, f"select_{k}.png"))
            x0 = 0 if k in ("nw", "w", "sw") else (MENU_W - c if k in ("ne", "e", "se") else c)
            y0 = 0 if k in ("nw", "n", "ne") else (PILL_H - c if k in ("sw", "s", "se") else c)
            tw = c if k in ("nw", "w", "sw", "ne", "e", "se") else MENU_W - 2 * c
            th = c if k in ("nw", "n", "ne", "sw", "s", "se") else PILL_H - 2 * c
            sel.alpha_composite(p.resize((tw, th)), (x0, y0))
        pv.alpha_composite(sel, (mx, item_top))
    icon_off = int((ITEM_H - ICON) / 2)          # C integer division truncates
    pv.alpha_composite(icon_imgs[cls], (mx + PAD, item_top + PAD + icon_off))
    font = fsel if i == 0 else fnorm
    asc, desc = font.getmetrics()
    tx = mx + PAD + ICON + ICON_SP
    base = item_top + PAD + (ITEM_H - (asc + desc)) // 2 + asc
    dr.text((tx, base), e, font=font,
            fill=(255, 255, 255) if i == 0 else (150, 156, 176), anchor="ls")
    if tx + dr.textlength(e, font=fsel) > mx + MENU_W - PAD:
        print("WARNING: entry may be clipped:", e)
track = Image.new("RGBA", (MENU_W, BH))
track.alpha_composite(bar_track.resize((MENU_W, BH)))
pv.alpha_composite(track, (mx, BAR_TOP))
pv.alpha_composite(bar_hi.resize((int(MENU_W * 0.6), BH), Image.LANCZOS), (mx, BAR_TOP))
dr.text((CX, LABEL_TOP + 10), "Starting automatically in 3 s",
        font=F("Inter-Medium.ttf", 13), fill=(122, 128, 148), anchor="mm")
pv.convert("RGB").save(os.path.join(HERE, "preview.png"))
print("built ->", OUT)
