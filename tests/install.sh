#!/usr/bin/env bash
# Test install.sh against each distro's own GRUB package, in throwaway containers.
#   tests/install.sh [NAME...]     default: every distro listed below
# Needs podman or docker. Containers have no disk or screen, so those answers are faked.
# shellcheck disable=SC2016,SC2034   # ok() evaluates its quoted tests later
set -uo pipefail

declare -A IMAGES=(
    [ubuntu]=docker.io/library/ubuntu:24.04
    [debian]=docker.io/library/debian:stable
    [mint]=docker.io/linuxmintd/mint22-amd64
    [kali]=docker.io/kalilinux/kali-rolling
    [arch]=docker.io/library/archlinux:latest
    [manjaro]=docker.io/manjarolinux/base:latest
    [opensuse]=registry.opensuse.org/opensuse/tumbleweed:latest
    [fedora]=registry.fedoraproject.org/fedora:latest
    [rocky]=docker.io/rockylinux/rockylinux:9
    [alma8]=docker.io/library/almalinux:8
    [mageia]=docker.io/library/mageia:9
    [void]=ghcr.io/void-linux/void-glibc-full:latest
    [alpine]=docker.io/library/alpine:latest
    [gentoo]=docker.io/gentoo/stage3:latest
)

if [[ ${1:-} != --inside ]]; then
    repo="$(cd "$(dirname "$0")/.." && pwd)"
    run="$(command -v podman || command -v docker)" || { echo "needs podman or docker"; exit 1; }
    (( $# )) || mapfile -t names < <(printf '%s\n' "${!IMAGES[@]}" | sort)
    (( $# )) && names=("$@")
    logs="$(mktemp -d)"; bad=0
    for n in "${names[@]}"; do
        [[ -n ${IMAGES[$n]:-} ]] || { echo "unknown distro: $n"; exit 1; }
        # sh first: Alpine and Void have no bash until we install it
        "$run" run --rm --security-opt label=disable -v "$repo:/repo:ro" "${IMAGES[$n]}" sh -c \
            'command -v bash >/dev/null || apk add -q bash || { xbps-install -Syu xbps; xbps-install -y bash; }; exec bash /repo/tests/install.sh --inside' \
            > "$logs/$n" 2>&1 &
    done
    wait
    for n in "${names[@]}"; do
        if grep -q '^ALL PASSED' "$logs/$n"; then echo "PASS  $n"
        else bad=1; echo "FAIL  $n"; { grep '^not ok' "$logs/$n" || tail -n 12 "$logs/$n"; } | sed 's/^/      /'; fi
    done
    echo "logs: $logs"
    exit $bad
fi

# ---------------- inside the container ----------------
{
    if   command -v apt-get; then export DEBIAN_FRONTEND=noninteractive; apt-get update; apt-get install -y grub-common grub2-common
    elif command -v pacman;  then pacman -Sy --noconfirm grub
    elif command -v zypper;  then zypper -n in grub2 gawk
    elif command -v dnf;     then dnf -y install grub2-tools || dnf -y install grub2
    elif command -v urpmi;   then for _ in 1 2 3; do urpmi.update -a; urpmi --auto grub2 && break; done
    elif command -v xbps-install; then xbps-install -Syu xbps; xbps-install -Sy grub
    elif command -v apk;     then apk add grub
    elif command -v emerge;  then getuto; emerge-webrsync; emerge --getbinpkg --usepkg sys-boot/grub
    fi
} > /tmp/packages.log 2>&1
PATH="$PATH:/usr/sbin:/sbin"
if command -v grub2-mkconfig >/dev/null; then P=grub2 G=/boot/grub2; else P=grub G=/boot/grub; fi
command -v $P-mkconfig >/dev/null || { echo "no GRUB package"; tail -n 5 /tmp/packages.log; exit 1; }
mkdir -p $G /etc/default /lib/modules/6.1.0-test
C=/etc/default/grub
[[ -f $C ]] || { [[ -f /usr/share/grub/default/grub ]] && cp /usr/share/grub/default/grub $C; }
[[ -f $C ]] || printf 'GRUB_TIMEOUT=5\nGRUB_DISTRIBUTOR="Test"\nGRUB_TERMINAL_OUTPUT="console"\n' > $C
echo "GRUB_FONT=$G/fonts/unicode.pf2" >> $C        # as some guides, and other themes, set it
touch /boot/vmlinuz-6.1.0-test /boot/initrd.img-6.1.0-test $G/fonts 2>/dev/null
probe="$(command -v $P-probe)"
cat > "$probe" <<'X'
#!/bin/sh
for a in "$@"; do case $a in --target=*) t=${a#*=} ;; esac; done
while [ $# -gt 0 ]; do [ "$1" = -t ] && t=$2; shift; done
case $t in device) echo /dev/sda1 ;; fs) echo ext2 ;; fs_uuid) echo 1234-abcd ;; partmap) echo gpt ;; abstraction) ;; *) echo hd0 ;; esac
X
chmod +x "$probe"

fails=0
ok() { if eval "$2"; then echo "ok      $1"; else echo "not ok  $1"; fails=$((fails + 1)); fi; }
fake() { # SCREEN SECUREBOOT
    rm -rf /tmp/sys; mkdir -p /tmp/sys/class/drm/card0-X /tmp/sys/firmware/efi/efivars
    echo connected > /tmp/sys/class/drm/card0-X/status; echo "$1" > /tmp/sys/class/drm/card0-X/modes
    # shellcheck disable=SC2059
    printf "\\6\\0\\0\\0\\$2" > /tmp/sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c
}
inst() { AURORA_SYS=/tmp/sys bash /repo/install.sh "$@" > /tmp/out 2>&1; local r=$?; (( r )) && sed 's/^/        /' /tmp/out; return $r; }
T=$G/themes/aurora-grub
CFG="$(sed -n 's/^GRUB:.*-> //p' <(AURORA_SYS=/tmp/none bash /repo/install.sh --check))"
mkdir -p "$(dirname "$CFG")"
same() { [[ "$(<"$1")" == "$(<"$2")" ]]; }
sum() { (cat $C; cd $T 2>/dev/null && find . -type f | sort | xargs cat) | cksum; }
cp $C /tmp/orig
echo "default: $(grep -E '^GRUB_(GFXMODE|TERMINAL|THEME|TIMEOUT)' $C | tr '\n' ' ')"

fake 2560x1440 0
ok "--check changes nothing"      'inst --check && [[ "$(cksum < $C)" == "$(cksum < /tmp/orig)" && ! -e $T ]]'
ok "install"                      'inst'
ok "theme is in grub.cfg"         'grep -q "^set theme=.*themes/aurora-grub/theme.txt" $CFG'
ok "picks 1440p"                  'grep -q "aurora-grub 1440p" $T/theme.txt && grep -q "gfxmode=2560x1440,auto" $CFG'
ok "loads theme fonts"            'grep -q "loadfont.*/inter-" $CFG'
ok "grub.cfg is valid"            '$P-script-check $CFG'
a="$(sum)"
ok "reinstall gives same result"  'inst && [[ "$(sum)" == "$a" ]]'

fake 3840x2160 1
ok "install with Secure Boot"     'inst'
ok "no font files used"           '! ls $T/*.pf2 2>/dev/null && ! grep -qE "loadfont .*(aurora|/fonts/unicode.pf2)" $CFG'
ok "readable resolution"          'grep -q "gfxmode=1920x1080,auto" $CFG && grep -q "aurora-grub 1080p" $T/theme.txt'

ok "--show-menu and --detect-os"  'inst --show-menu --detect-os && grep -q "^GRUB_TIMEOUT_STYLE=menu" $C && grep -q "^GRUB_DISABLE_OS_PROBER=false" $C'
ok "options kept on reinstall"    'inst && grep -q "^GRUB_TIMEOUT_STYLE=menu" $C && grep -q "^GRUB_DISABLE_OS_PROBER=false" $C'
ok "--size"                       'inst --size 720p && grep -q "aurora-grub 720p" $T/theme.txt'

a="$(sum)"; M="$(command -v $P-mkconfig)"; mv "$M" "$M.x"; printf '#!/bin/sh\nexit 1\n' > "$M"; chmod +x "$M"
ok "failure restores everything"  '! inst >/dev/null && [[ "$(sum)" == "$a" ]]'
mv "$M.x" "$M"

echo 'MY_EDIT=1' >> $C; { cat /tmp/orig; echo 'MY_EDIT=1'; } > /tmp/want
ok "uninstall"                    'inst --uninstall && [[ ! -e $T ]] && ! grep -q aurora-grub $CFG'
ok "settings exactly as before"   'same /tmp/want $C'
ok "nothing left behind"          '! ls -A $G/themes /etc/default /etc/default/grub.d 2>/dev/null | grep aurora'

# Version 1: unmarked settings and a backup
cp /tmp/orig $C; cp $C $C.bak-before-aurora-grub; mkdir -p $T; echo old > $T/background.jpg
sed -i '/^GRUB_THEME=/d; /^#\?GRUB_TERMINAL_OUTPUT=/d' $C
printf 'GRUB_TERMINAL_OUTPUT="gfxterm"\nGRUB_THEME="%s/theme.txt"\n' $T >> $C
grep -q '^GRUB_GFXMODE=' $C || echo 'GRUB_GFXMODE=1920x1080,auto' >> $C
fake 1366x768 0
ok "upgrade from version 1"       'inst && [[ ! -e $T/background.jpg ]] && grep -q "aurora-grub 720p" $T/theme.txt && grep -q "gfxmode=1366x768,auto" $CFG'
norm() { grep -vE '^#|^$' "$1" | sort; }
ok "uninstall after upgrade"      'inst --uninstall && [[ "$(norm /tmp/orig)" == "$(norm $C)" ]]'

# A resolution the user chose
cp /tmp/orig $C; sed -i '/^GRUB_GFXMODE=/d' $C; echo 'GRUB_GFXMODE=1280x800' >> $C
ok "keeps your GRUB_GFXMODE"      'fake 3840x2160 0; inst && inst && grep -q "gfxmode=1280x800$" $CFG && grep -q "aurora-grub 720p" $T/theme.txt && inst --uninstall'

# Another theme set in grub.d, which loads later (Kali, Mint)
if grep -q 'default/grub.d' "$(command -v $P-mkconfig)"; then
    mkdir -p /etc/default/grub.d; echo 'GRUB_THEME=/boot/other/theme.txt' > /etc/default/grub.d/other.cfg
    ok "wins over grub.d theme"   'inst && grep -q "^set theme=.*aurora-grub" $CFG && inst --uninstall'
fi
(( fails )) && { echo "$fails FAILED"; exit 1; }
echo "ALL PASSED"
