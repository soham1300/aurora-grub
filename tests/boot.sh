#!/usr/bin/env bash
# Boot the theme in a virtual machine and save a screenshot of the real GRUB menu.
#   tests/boot.sh THEME_DIR WIDTHxHEIGHT OUT.png [uefi|secure|bios] [ENTRIES] [WAIT]
# Needs podman. Uses Fedora's signed shim and GRUB, so "secure" is a true Secure Boot test.
# shellcheck disable=SC2016,SC2054   # $prefix is for GRUB; commas belong to QEMU options
set -euo pipefail
IMAGE=localhost/aurora-grub-boot

if [[ ${1:-} != --inside ]]; then
    [[ $# -ge 3 ]] || { sed -n '2,4p' "$0"; exit 1; }
    here="$(cd "$(dirname "$0")" && pwd)"
    theme="$(cd "$1" && pwd)"; out="$(realpath "$3")"
    podman image exists "$IMAGE" || podman build -q -t "$IMAGE" -f "$here/Containerfile.boot" "$here" >/dev/null
    kvm=(); [[ -w /dev/kvm ]] && kvm=(--device /dev/kvm)
    podman run --rm --security-opt label=disable "${kvm[@]}" -v "$here/boot.sh:/boot.sh:ro" \
        -v "$theme:/theme:ro" -v "$(dirname "$out"):/out" "$IMAGE" \
        bash /boot.sh --inside "$2" "/out/$(basename "$out")" "${4:-uefi}" "${5:-5}" "${6:-}"
    exit
fi

size=$2 out=$3 mode=$4 entries=$5 wait=${6:-}
w=${size%x*} h=${size#*x}
mkdir /tmp/t; cp -R /theme /tmp/t/theme; THEME=/tmp/t/theme
[[ $mode != secure ]] || rm -f $THEME/*.pf2     # what install.sh does under Secure Boot
work=$(mktemp -d); cd "$work"
accel=(-accel tcg); [[ -w /dev/kvm ]] && accel=(-accel kvm -cpu host)

# Same commands, in the same order, as a grub-mkconfig generated grub.cfg.
{
    echo 'set timeout=20'
    echo "if loadfont unicode; then set gfxmode=$size,auto; insmod all_video; insmod gfxterm; fi"
    echo 'terminal_output gfxterm'
    echo 'insmod gfxmenu'
    for f in "$THEME"/*.pf2; do [[ -e $f ]] && echo "loadfont \$prefix/theme/${f##*/}"; done
    echo 'insmod png'
    echo 'set theme=$prefix/theme/theme.txt'
    echo 'export theme'
    i=0
    while read -r cls title; do
        (( i++ < entries )) || break
        echo "menuentry '$title' --class $cls --class gnu-linux --class os { true; }"
    done <<'L'
fedora Fedora Linux (7.0.0-100.fc45.x86_64) 45 (Workstation Edition)
ubuntu Ubuntu
arch Arch Linux
windows Windows Boot Manager (on /dev/nvme0n1p1)
efi UEFI Firmware Settings
debian Debian GNU/Linux
opensuse openSUSE Tumbleweed
linuxmint Linux Mint
macosx macOS
other Some other system
L
} > grub.cfg

if [[ $mode == bios ]]; then
    mkdir -p iso/boot/grub2/fonts
    cp grub.cfg iso/boot/grub2/; cp -R $THEME iso/boot/grub2/theme
    cp /boot/grub2/fonts/unicode.pf2 iso/boot/grub2/fonts/
    sed -i 's#\$prefix/#/boot/grub2/#g' iso/boot/grub2/grub.cfg
    mkdir -p iso/boot/grub; echo 'configfile /boot/grub2/grub.cfg' > iso/boot/grub/grub.cfg
    grub2-mkrescue -d /usr/lib/grub/i386-pc -o disk.iso iso >/dev/null 2>mk.log || { cat mk.log; exit 1; }
    boot=(-cdrom disk.iso)
else
    truncate -s 128M disk.img; mkfs.vfat -F 32 disk.img >/dev/null
    export MTOOLS_SKIP_CHECK=1
    mmd -i disk.img ::/EFI ::/EFI/BOOT ::/EFI/fedora ::/EFI/fedora/fonts
    mcopy -i disk.img /boot/efi/EFI/fedora/shimx64.efi ::/EFI/BOOT/BOOTX64.EFI
    mcopy -i disk.img /boot/efi/EFI/fedora/grubx64.efi ::/EFI/BOOT/grubx64.efi
    mcopy -i disk.img grub.cfg ::/EFI/fedora/grub.cfg
    mcopy -i disk.img /boot/grub2/fonts/unicode.pf2 ::/EFI/fedora/fonts/
    mcopy -s -i disk.img $THEME ::/EFI/fedora/theme
    d=/usr/share/edk2/ovmf
    if [[ $mode == secure ]]; then
        cp $d/OVMF_VARS.secboot.fd vars.fd; code=$d/OVMF_CODE.secboot.fd
        boot=(-global driver=cfi.pflash01,property=secure,value=on)
    else
        cp $d/OVMF_VARS.fd vars.fd; code=$d/OVMF_CODE.fd; boot=()
    fi
    boot+=(-drive "if=pflash,format=raw,unit=0,file=$code,readonly=on"
           -drive if=pflash,format=raw,unit=1,file=vars.fd -drive format=raw,file=disk.img)
fi

qemu-system-x86_64 -machine q35,smm=on "${accel[@]}" -m 1024 -display none -net none -vga none \
    -device "VGA,vgamem_mb=64,edid=on,xres=$w,yres=$h" -monitor unix:mon,server,nowait "${boot[@]}" 2>qemu.log &
pid=$!
sleep "${wait:-12}"
echo "screendump $work/s.ppm" | socat - unix-connect:mon >/dev/null || { cat qemu.log; exit 1; }
sleep 1; kill $pid 2>/dev/null || true
head -c 20 s.ppm | sed -n 2p
pnmtopng s.ppm > "$out" 2>/dev/null
