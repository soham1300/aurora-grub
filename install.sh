#!/usr/bin/env bash
# Install the aurora-grub GRUB theme. Detects the distro and its GRUB layout.
#   sudo ./install.sh               install
#   sudo ./install.sh --uninstall   remove it and bring back the previous look
#   ./install.sh --check            show what was detected, change nothing
set -euo pipefail

NAME=aurora-grub
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$NAME"
CONF=/etc/default/grub
DROPIN=/etc/default/grub.d/zz-$NAME-theme.cfg
BACKUP=$CONF.bak-before-$NAME

die()  { echo "Error: $*" >&2; exit 1; }
note() { echo "Note: $*"; }

# ---------------- detect distro ----------------
os_field() { # read in a subshell so os-release can't overwrite our variables
    local f
    for f in /etc/os-release /usr/lib/os-release; do
        # shellcheck disable=SC1090
        [[ -r $f ]] && { (set +u; . "$f"; echo "${!1:-}"); return; }
    done
}
ID_="$(os_field ID)"; ID_="${ID_:-unknown}"
LIKE="$(os_field ID_LIKE)"
PRETTY="$(os_field PRETTY_NAME)"

family=unknown
for id in $ID_ $LIKE; do
    case $id in
        fedora|rhel|centos)      family=fedora ;;
        debian|ubuntu)           family=debian ;;
        arch|archlinux|manjaro)  family=arch ;;
        *suse*|sles)             family=suse ;;
        gentoo|void|alpine|mageia|solus|slackware) family=$id ;;
        nixos) die "NixOS manages GRUB itself: set boot.loader.grub.theme = $SRC in configuration.nix." ;;
        *) continue ;;
    esac
    break
done

# ---------------- detect GRUB ----------------
# The command name tells us the layout: grub2-* uses /boot/grub2, grub-* /boot/grub.
# sbin is added because sudo/su on some distros leaves it out of PATH.
PATH="$PATH:/usr/local/sbin:/usr/sbin:/sbin"
if   command -v grub2-mkconfig >/dev/null; then MKCONFIG=grub2-mkconfig GRUB_DIR=/boot/grub2
elif command -v grub-mkconfig  >/dev/null; then MKCONFIG=grub-mkconfig  GRUB_DIR=/boot/grub
else die "no grub-mkconfig found. This system probably boots with something else (e.g. systemd-boot)."
fi
[[ -d $GRUB_DIR ]] || die "$GRUB_DIR does not exist, so GRUB does not look installed."
[[ -f $CONF ]]     || die "$CONF not found."

CFG=$GRUB_DIR/grub.cfg
# RHEL 8 and similar keep the real config on the EFI partition; this link says where.
if [[ -d /sys/firmware/efi && -L /etc/grub2-efi.cfg ]]; then
    CFG="$(readlink -m /etc/grub2-efi.cfg)"
fi
DEST=$GRUB_DIR/themes/$NAME

echo "Distro:  ${PRETTY:-$ID_} (family: $family)"
echo "GRUB:    $MKCONFIG -> $CFG"
echo "Theme:   $DEST"

ACTION=install
case ${1:-} in
    --check) exit 0 ;;
    --uninstall) ACTION=uninstall ;;
    "") ;;
    *) die "unknown option: $1 (use --check or --uninstall)" ;;
esac
[[ $EUID -eq 0 ]] || die "run with sudo"
[[ $ACTION == uninstall || -f $SRC/theme.txt ]] || die "$SRC/theme.txt is missing. Run build.py first."

# ---------------- settings, restored if anything below fails ----------------
SAVED="$(mktemp)"
cp "$CONF" "$SAVED"
SAVED_DROPIN=""
if [[ -e $DROPIN ]]; then SAVED_DROPIN="$(mktemp)"; cp "$DROPIN" "$SAVED_DROPIN"; fi
finish() {
    local rc=$?
    if (( rc )); then
        cat "$SAVED" > "$CONF"
        if [[ -n $SAVED_DROPIN ]]; then cat "$SAVED_DROPIN" > "$DROPIN"; else rm -f "$DROPIN"; fi
        echo "The $ACTION failed. $CONF has been put back as it was." >&2
    fi
    rm -f "$SAVED" ${SAVED_DROPIN:+"$SAVED_DROPIN"}
}
trap finish EXIT

if [[ $ACTION == uninstall ]]; then
    # Undo only the lines we changed, so later edits to the file are kept.
    sed -i "\\|^GRUB_THEME=.*/themes/$NAME/|d" "$CONF"
    if [[ -f $BACKUP ]]; then
        sed -i '/^GRUB_TERMINAL_OUTPUT="gfxterm"$/d; /^GRUB_GFXMODE=1920x1080,auto$/d' "$CONF"
        [[ -z $(tail -c1 "$CONF") ]] || echo >> "$CONF"
        for key in GRUB_THEME GRUB_TERMINAL GRUB_TERMINAL_OUTPUT GRUB_GFXMODE; do
            grep -q "^$key=" "$CONF" && continue
            line="$(grep "^$key=" "$BACKUP" | tail -n1 || true)"
            [[ -n $line ]] || continue
            if [[ $key == GRUB_THEME ]]; then   # skip an old theme that is gone
                old="${line#*=}"; old="${old//[\"\']/}"
                [[ -f $old ]] || continue
            fi
            sed -i "/^#$key=/d" "$CONF"
            echo "$line" >> "$CONF"
        done
    fi
    rm -f "$DROPIN"
    "$MKCONFIG" -o "$CFG"
    ! grep -q "themes/$NAME/theme.txt" "$CFG" || die "$CFG still uses the theme."
    rm -rf "$DEST"
    rm -f "$BACKUP"
    echo "Done. $NAME has been removed."
    exit 0
fi

[[ -e $BACKUP ]] || cp -p "$CONF" "$BACKUP"

rm -rf "$DEST"
install -d "$DEST"
cp -r "$SRC"/. "$DEST"/
# Some distros label their own entries just "kernel"; give those the right logo.
[[ -f $SRC/icons/$ID_.png ]] && cp "$SRC/icons/$ID_.png" "$DEST/icons/kernel.png"

settings() {
    echo 'GRUB_TERMINAL_OUTPUT="gfxterm"'
    echo "GRUB_THEME=\"$DEST/theme.txt\""
}
sed -i '/^GRUB_THEME=/d; /^#\?GRUB_TERMINAL_OUTPUT=/d' "$CONF"
# GRUB_TERMINAL overrides GRUB_TERMINAL_OUTPUT, and text mode can't show a theme.
if grep -q '^GRUB_TERMINAL=' "$CONF" && ! grep -q '^GRUB_TERMINAL=.*gfxterm' "$CONF"; then
    sed -i 's/^GRUB_TERMINAL=/#&/' "$CONF"
    note "turned off GRUB_TERMINAL in $CONF (text mode can't show themes)."
fi
[[ -z $(tail -c1 "$CONF") ]] || echo >> "$CONF"   # file may lack a final newline
settings >> "$CONF"
# The artwork is drawn for 1920x1080; leave any resolution already chosen alone.
grep -q '^GRUB_GFXMODE=' "$CONF" || echo 'GRUB_GFXMODE=1920x1080,auto' >> "$CONF"

# Debian-style grub.d files load after $CONF, so a theme set there (Kali, Mint) wins.
if grep -qsE '^[[:space:]]*(export )?GRUB_(THEME|TERMINAL|TERMINAL_OUTPUT)=' /etc/default/grub.d/*.cfg; then
    { echo "# Added by the $NAME GRUB theme installer"; echo "unset GRUB_TERMINAL"; settings; } > "$DROPIN"
    note "another file in /etc/default/grub.d sets a theme, so ours is also set in $DROPIN."
fi

# ---------------- regenerate and verify ----------------
"$MKCONFIG" -o "$CFG"
grep -q "themes/$NAME/theme.txt" "$CFG" || die "$CFG was generated but does not use the theme."

if grep -qsE '^GRUB_TIMEOUT_STYLE="?(hidden|countdown)|^GRUB_TIMEOUT="?0"?$' "$CONF"; then
    note "this system hides the boot menu. To see it, set GRUB_TIMEOUT_STYLE=menu and GRUB_TIMEOUT=5 in $CONF, then run this again (or hold Shift / press Esc at boot)."
elif command -v grub2-editenv >/dev/null && grub2-editenv - list 2>/dev/null | grep -q '^menu_auto_hide=[12]'; then
    note "this system may hide the boot menu. To always show it: sudo grub2-editenv - unset menu_auto_hide"
fi
echo "Done. Original settings: $BACKUP"
