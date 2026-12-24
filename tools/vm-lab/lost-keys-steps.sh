#!/bin/bash
# The README's "Lost all keys" steps, exactly as written there, for the lab.
# Usage: lost-keys-steps.sh LUKS_PARTITION MOUNT_POINT   (recovery key on stdin)
set -euo pipefail
cryptsetup open "$1" sysroot -
mount /dev/mapper/sysroot "$2"
cd "$2"
ls
ls -d ostree/deploy/default/deploy/*/ || ls -d root/ostree/deploy/default/deploy/*/
D=$(ls -d ostree/deploy/default/deploy/*/ | head -n1)
cp "${D}usr/share/pcos/pam/pcos-admin.standard" "${D}etc/pam.d/pcos-admin"
