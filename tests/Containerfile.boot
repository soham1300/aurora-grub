FROM registry.fedoraproject.org/fedora:latest
RUN dnf -qy install --setopt=install_weak_deps=False qemu-system-x86-core qemu-device-display-virtio-vga \
    edk2-ovmf shim-x64 grub2-efi-x64 grub2-tools grub2-tools-extra grub2-tools-minimal grub2-pc-modules \
    mtools dosfstools xorriso socat netpbm-progs && dnf clean all
