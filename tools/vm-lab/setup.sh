#!/bin/bash
# Installs a RudramOS image (with this checkout's system files on top) onto a disk file, laid out like the installer does it (EFI + /boot +
# btrfs with a "root" subvolume, optionally inside LUKS2), for tools/vm-lab/lab.py. Run as root on
# a throwaway Linux machine (GitHub runner): it formats only the disk file it creates.
# Usage: setup.sh IMAGE WORK_DIR yes|no(encrypt)
set -euo pipefail
IMAGE="$1" WORK="$2" ENCRYPT="$3"
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "${WORK}" "${WORK}/target"
podman pull -q "${IMAGE}"
podman build -q -t localhost/rudramos-lab --build-arg BASE="${IMAGE}" -f "${HERE}/Containerfile" "${HERE}/../.."

DISK="${WORK}/disk.raw"
[[ ! -e "${DISK}" ]] || { echo "${DISK} exists already" >&2; exit 1; }
truncate -s 40G "${DISK}"
sfdisk -q "${DISK}" <<'P'
label: gpt
size=512M, type=uefi
size=1G, type=linux
size=38G, type=linux
size=1M, type=21686148-6449-6E6F-744E-656564454649
P
LOOP=$(losetup -fP --show "${DISK}")
udevadm settle
mkfs.vfat -F32 "${LOOP}p1" >/dev/null
mkfs.ext4 -q "${LOOP}p2"
ROOT="${LOOP}p3"
KARGS=()
if [[ "${ENCRYPT}" == yes ]]; then
    printf %s "$(<"${HERE}/passphrase")" | cryptsetup luksFormat -q --type luks2 "${ROOT}" -
    LUKS=$(blkid -s UUID -o value "${ROOT}")
    printf %s "$(<"${HERE}/passphrase")" | cryptsetup open "${ROOT}" labroot -
    ROOT=/dev/mapper/labroot
    KARGS+=(--karg "rd.luks.uuid=luks-${LUKS}")
fi
mkfs.btrfs -q "${ROOT}"
T="${WORK}/target"
mount "${ROOT}" "${T}"
btrfs -q subvolume create "${T}/root"
umount "${T}"
mount -o subvol=root,compress=zstd:1 "${ROOT}" "${T}"
mkdir "${T}/boot"
mount "${LOOP}p2" "${T}/boot"
mkdir "${T}/boot/efi"
mount "${LOOP}p1" "${T}/boot/efi"
podman run --rm --privileged --pid=host --security-opt label=disable -v /dev:/dev \
    -v /var/lib/containers:/var/lib/containers -v "${T}:/target" localhost/rudramos-lab \
    bootc install to-filesystem --generic-image --skip-fetch-check \
    --root-mount-spec "UUID=$(blkid -s UUID -o value "${ROOT}")" \
    --boot-mount-spec "UUID=$(blkid -s UUID -o value "${LOOP}p2")" \
    --karg rootflags=subvol=root "${KARGS[@]}" /target
grep -h ^options "${T}"/boot/loader/entries/*.conf
umount -R "${T}"
[[ "${ENCRYPT}" == yes ]] && cryptsetup close labroot
losetup -d "${LOOP}"
echo "installed: $(du -h "${DISK}" | cut -f1)"
