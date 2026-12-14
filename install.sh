#!/usr/bin/env bash
# Install the aurora-grub GRUB theme. Detects the distro, GRUB layout, screen and Secure Boot.
[ -n "${BASH_VERSION:-}" ] || { echo "Error: this needs bash. Install it, then run: bash install.sh" >&2; exit 1; }
set -euo pipefail

usage() {
    cat <<'U'
Usage: sudo ./install.sh [options]
  --size SIZE    720p, 1080p, 1440p or 2160p (default: picked from your screen)
  --show-menu    always show the boot menu, for 5 seconds if it is set to 0
  --detect-os    look for other systems, such as Windows (needs os-prober)
  --uninstall    remove the theme and undo its settings
  --check        show what was detected, change nothing
U
}

NAME=aurora-grub
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$NAME"
CONF=/etc/default/grub
DROPIN=/etc/default/grub.d/zz-$NAME-theme.cfg
BACKUP=$CONF.bak-before-$NAME
BEGIN="# >>> $NAME >>> (added by its install.sh; use --uninstall to remove)"
END="# <<< $NAME <<<"
OFF="#$NAME-off# "           # marks lines we switched off
SYS=${AURORA_SYS:-/sys}      # the tests point this at a fake screen

die()  { echo "Error: $*" >&2; exit 1; }
note() { echo "Note: $*"; }

ACTION=install SIZE="" SHOW_MENU=0 DETECT_OS=0
while (( $# )); do
    case $1 in
        --check)     ACTION=check ;;
        --uninstall) ACTION=uninstall ;;
        --show-menu) SHOW_MENU=1 ;;
        --detect-os) DETECT_OS=1 ;;
        --size)      SIZE=${2:-none}; shift || true ;;
        --size=*)    SIZE=${1#*=} ;;
        -h|--help)   usage; exit 0 ;;
        *)           usage >&2; die "unknown option: $1" ;;
    esac
    shift || true
done
case $SIZE in ""|720p|1080p|1440p|2160p) ;; *) die "--size must be 720p, 1080p, 1440p or 2160p" ;; esac

# ---------------- detect distro ----------------
os_field() { # read in a subshell so os-release can't overwrite our variables
    local f
    for f in /etc/os-release /usr/lib/os-release; do
        # shellcheck disable=SC1090
        [[ -r $f ]] && { (set +u; . "$f"; echo "${!1:-}"); return; }
    done
}
DISTRO="$(os_field ID)"; DISTRO="${DISTRO:-unknown}"
PRETTY="$(os_field PRETTY_NAME)"
[[ $DISTRO != nixos ]] || die "NixOS manages GRUB itself. Set boot.loader.grub.theme to one of the folders in $SRC."

# ---------------- detect GRUB ----------------
# The command name tells us the layout: grub2-* uses /boot/grub2, grub-* /boot/grub.
# sbin is added because sudo/su on some distros leaves it out of PATH.
PATH="$PATH:/usr/local/sbin:/usr/sbin:/sbin"
if   command -v grub2-mkconfig >/dev/null; then MKCONFIG=grub2-mkconfig EDITENV=grub2-editenv GRUB_DIR=/boot/grub2
elif command -v grub-mkconfig  >/dev/null; then MKCONFIG=grub-mkconfig  EDITENV=grub-editenv  GRUB_DIR=/boot/grub
else die "no grub-mkconfig found. This system probably boots with something else (e.g. systemd-boot)."
fi
[[ -d $GRUB_DIR ]] || die "$GRUB_DIR does not exist, so GRUB does not look installed."
[[ -f $CONF ]]     || die "$CONF not found."

CFG=$GRUB_DIR/grub.cfg
# RHEL 8 and similar keep the real config on the EFI partition; this link says where.
if [[ -d /sys/firmware/efi && -L /etc/grub2-efi.cfg ]]; then
    link="$(readlink -f /etc/grub2-efi.cfg || true)"
    CFG="${link:-$CFG}"
fi
DEST=$GRUB_DIR/themes/$NAME
OLD=$GRUB_DIR/themes/.$NAME.old

# ---------------- detect Secure Boot and screen ----------------
SECURE=0
sbvar=$SYS/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c
if [[ -r $sbvar && $(od -An -tu1 -j4 -N1 "$sbvar" | tr -d ' ') == 1 ]]; then SECURE=1; fi

active() { # last uncommented value of a setting in file $2, without quotes
    sed -nE "s/^[[:space:]]*(export[[:space:]]+)?$1=//p" "$2" | tail -n1 | tr -d "\"'"
}
ours() { sed -n "/^# >>> $NAME >>>/,/^# <<< $NAME <<</p" "$CONF"; }
is_v1() { [[ -z $(ours) ]] && grep -q "^GRUB_THEME=.*/themes/$NAME/" "$CONF"; }

# The first mode listed for a screen is its native one. With several screens the
# firmware chooses which to use, so plan for the smallest.
W=0 H=0
for s in "$SYS"/class/drm/*/status; do
    [[ -r $s && $(<"$s") == connected ]] || continue
    mode=""; read -r mode < "${s%status}modes" || true
    [[ $mode =~ ^([0-9]+)x([0-9]+) ]] || continue
    w=${BASH_REMATCH[1]} h=${BASH_REMATCH[2]}
    if (( W == 0 || w * h < W * H )); then W=$w H=$h; fi
done
SCREEN="${W}x$H"
if (( W == 0 )); then W=1920 H=1080 SCREEN="not detected, assuming 1920x1080"; fi

GFXMODE="${W}x$H,auto" KEEP_MODE=0
# A resolution you chose yourself wins over detection.
chosen=""
if [[ -n $(ours) ]]; then
    chosen="$(sed -n "s/^${OFF}GRUB_GFXMODE=//p" "$CONF" | tail -n1 | tr -d "\"'")"
elif ! is_v1; then
    chosen="$(active GRUB_GFXMODE "$CONF")"
fi
if [[ $DISTRO == mageia && $chosen == 1024x768x32 ]]; then chosen=""; fi   # its default, not a choice
if [[ $chosen =~ ^([0-9]+)x([0-9]+) ]]; then
    W=${BASH_REMATCH[1]} H=${BASH_REMATCH[2]} GFXMODE=$chosen KEEP_MODE=1
    SCREEN="$SCREEN (using your GRUB_GFXMODE, ${W}x$H)"
fi

if [[ -z $SIZE ]]; then
    if   (( H >= 2000 && W >= 1900 )); then SIZE=2160p
    elif (( H >= 1300 && W >= 1300 )); then SIZE=1440p
    elif (( H >= 850  && W >= 1000 )); then SIZE=1080p
    else SIZE=720p
    fi
    # Secure Boot leaves GRUB one small font, so keep big screens at a lower
    # resolution, where that font is readable.
    if (( SECURE )) && [[ $SIZE == 1440p || $SIZE == 2160p ]]; then
        SIZE=1080p
        if (( ! KEEP_MODE && W * 10 < H * 19 )); then
            if (( W * 10 < H * 17 )); then GFXMODE=1920x1200,1920x1080,auto
            else GFXMODE=1920x1080,auto; fi
        fi
    fi
fi

echo "Distro:       ${PRETTY:-$DISTRO}"
echo "GRUB:         $MKCONFIG -> $CFG"
echo "Screen:       $SCREEN"
echo "Secure Boot:  $( (( SECURE )) && echo on || echo "off or not available")"
echo "Theme:        $SIZE -> $DEST"
if [[ $ACTION == check ]]; then exit 0; fi

# ---------------- checks before changing anything ----------------
[[ $EUID -eq 0 ]] || die "run with sudo"
for d in "$GRUB_DIR" /etc/default; do
    t="$(mktemp "$d/.$NAME.XXXXXX" 2>/dev/null)" || die "$d is read-only. On openSUSE MicroOS and similar, run this inside 'transactional-update shell'."
    rm -f "${t:?}"
done
if [[ $ACTION == install ]]; then
    [[ -f $SRC/$SIZE/theme.txt ]] || die "$SRC/$SIZE is missing. Run build.py first."
    need=$(( $(du -sk "$SRC/$SIZE" | cut -f1) + 2048 ))
    free=$(df -Pk "$GRUB_DIR" | tail -n1 | tr -s ' ' | cut -d' ' -f4)
    (( free > need )) || die "not enough free space in $GRUB_DIR (needs about $(( need / 1024 + 1 )) MB)."
fi

# ---------------- put everything back if a step fails ----------------
SAVED="$(mktemp)" SAVED_DROPIN=""
cp "$CONF" "$SAVED"
if [[ -e $DROPIN ]]; then SAVED_DROPIN="$(mktemp)"; cp "$DROPIN" "$SAVED_DROPIN"; fi
COPYING=0
finish() {
    local rc=$?
    if (( rc )); then
        cat "$SAVED" > "$CONF"
        if [[ -n $SAVED_DROPIN ]]; then cat "$SAVED_DROPIN" > "$DROPIN"; else rm -f "${DROPIN:?}"; fi
        if (( COPYING )); then
            rm -rf "${DEST:?}"
            if [[ -d $OLD ]]; then mv "$OLD" "$DEST"; fi
        fi
        echo "The $ACTION failed. $CONF and the theme folder are back as they were." >&2
    fi
    rm -f "${SAVED:?}"
    if [[ -n $SAVED_DROPIN ]]; then rm -f "${SAVED_DROPIN:?}"; fi
}
trap finish EXIT

end_line() { [[ -z $(tail -c1 "$CONF") ]] || echo >> "$CONF"; }  # file may lack a final newline

undo_settings() {
    if is_v1; then
        # Version 1 had no marked block: bring its settings back from the backup.
        sed -i "\\|^GRUB_THEME=.*/themes/$NAME/|d" "$CONF"
        if [[ -f $BACKUP ]]; then
            sed -i '/^GRUB_TERMINAL_OUTPUT="gfxterm"$/d; /^GRUB_GFXMODE=1920x1080,auto$/d' "$CONF"
            end_line
            local key line
            for key in GRUB_THEME GRUB_TERMINAL GRUB_TERMINAL_OUTPUT GRUB_GFXMODE; do
                if grep -q "^$key=" "$CONF"; then continue; fi
                line="$(grep "^$key=" "$BACKUP" | tail -n1 || true)"
                [[ -n $line ]] || continue
                sed -i "/^#$key=/d" "$CONF"
                echo "$line" >> "$CONF"
            done
        fi
    else
        sed -i "/^# >>> $NAME >>>/,/^# <<< $NAME <<</d; s/^$OFF//" "$CONF"
    fi
    rm -f "${DROPIN:?}"
}

if [[ $ACTION == uninstall ]]; then
    hide="$(ours | sed -n 's/^# menu_auto_hide was //p')"
    undo_settings
    "$MKCONFIG" -o "$CFG"
    if grep -q "themes/$NAME/theme.txt" "$CFG"; then die "$CFG still uses the theme."; fi
    if [[ -n $hide ]]; then "$EDITENV" - set "menu_auto_hide=$hide"; fi
    rm -rf "${DEST:?}"
    rm -f "${BACKUP:?}"
    echo "Done. $NAME has been removed."
    exit 0
fi

# ---------------- install ----------------
[[ -e $BACKUP ]] || cp -p "$CONF" "$BACKUP"

# Running again without the options keeps what you chose before.
before="$(ours)"
if [[ $before == *"GRUB_TIMEOUT_STYLE="* ]]; then SHOW_MENU=1; fi
if [[ $before == *"GRUB_DISABLE_OS_PROBER="* ]]; then DETECT_OS=1; fi
hide="$(sed -n 's/^# menu_auto_hide was //p' <<< "$before")"
undo_settings

rm -rf "${OLD:?}"
if [[ -d $DEST ]]; then mv "$DEST" "$OLD"; fi
COPYING=1
install -d "$DEST"
cp -R "$SRC/$SIZE"/. "$DEST"/
# Some distros label their own entries just "kernel"; give those the right logo.
if [[ -f $DEST/icons/$DISTRO.png ]]; then cp "$DEST/icons/$DISTRO.png" "$DEST/icons/kernel.png"; fi

settings=("GRUB_THEME=\"$DEST/theme.txt\"" 'GRUB_TERMINAL_OUTPUT="gfxterm"' "GRUB_GFXMODE=\"$GFXMODE\"")
off=(GRUB_THEME GRUB_TERMINAL_OUTPUT GRUB_GFXMODE)
# GRUB_TERMINAL overrides GRUB_TERMINAL_OUTPUT, and text mode can't show a theme.
term="$(active GRUB_TERMINAL "$CONF")"
if [[ -n $term && $term != *gfxterm* ]]; then
    off+=(GRUB_TERMINAL)
    note "turned off GRUB_TERMINAL=$term, because text mode can't show themes."
fi
if (( SECURE )); then
    # GRUB refuses every font file on disk and then skips setting the resolution too.
    # With no font named, it uses the one built into its signed image.
    rm -f "${DEST:?}"/*.pf2
    off+=(GRUB_FONT)
    note "Secure Boot only allows GRUB's built-in font, so menu text will look plainer. If you turn Secure Boot on or off later, run this again."
fi
if (( SHOW_MENU )); then
    settings+=('GRUB_TIMEOUT_STYLE=menu'); off+=(GRUB_TIMEOUT_STYLE)
    if [[ $(active GRUB_TIMEOUT "$CONF") =~ ^0?(\.0)?$ ]]; then settings+=('GRUB_TIMEOUT=5'); off+=(GRUB_TIMEOUT); fi
    if [[ -z $hide ]]; then hide="$("$EDITENV" - list 2>/dev/null | sed -n 's/^menu_auto_hide=//p' || true)"; fi
    if [[ -n $hide ]]; then settings+=("# menu_auto_hide was $hide"); fi
fi
if (( DETECT_OS )); then
    settings+=('GRUB_DISABLE_OS_PROBER=false'); off+=(GRUB_DISABLE_OS_PROBER)
    command -v os-prober >/dev/null || note "os-prober is not installed, so other systems can't be found. Install it and run this again."
fi

for key in "${off[@]}"; do
    sed -i -E "s/^[[:space:]]*(export[[:space:]]+)?$key=/$OFF&/" "$CONF"
done
end_line
printf '%s\n' "$BEGIN" "${settings[@]}" "$END" >> "$CONF"

# Debian-style grub.d files load after $CONF, so anything set there (Kali, Mint) wins.
pattern="$(IFS='|'; echo "${off[*]}")"
if grep -qsE "^[[:space:]]*(export[[:space:]]+)?($pattern|GRUB_TERMINAL)=" /etc/default/grub.d/*.cfg; then
    {
        echo "# Added by the $NAME theme installer"
        echo "unset GRUB_TERMINAL"
        if (( SECURE )); then echo "unset GRUB_FONT"; fi
        printf '%s\n' "${settings[@]}"
    } > "$DROPIN"
    note "other files in /etc/default/grub.d change the same settings, so ours are also in $DROPIN."
fi

"$MKCONFIG" -o "$CFG"
grep -q "themes/$NAME/theme.txt" "$CFG" || die "$CFG was generated but does not use the theme."
if (( SHOW_MENU )) && [[ -n $hide ]]; then "$EDITENV" - unset menu_auto_hide; fi
rm -rf "${OLD:?}"
COPYING=0

if (( ! SHOW_MENU )); then
    if grep -qsE '^GRUB_TIMEOUT_STYLE="?(hidden|countdown)|^GRUB_TIMEOUT="?0"?$' "$CONF" ||
       grep -q '^menu_auto_hide=[12]' <("$EDITENV" - list 2>/dev/null); then
        note "this system may hide the boot menu. To always show it, run this again with --show-menu."
    fi
fi
echo "Done. Original settings: $BACKUP"
