#!/bin/bash
# The README's "Lost all keys" steps, as written there, for the lab.
# Usage: lost-keys-steps.sh LUKS_PARTITION   (recovery key on stdin)
set -euxo pipefail
cryptsetup open "$1" pc -
mkdir /tmp/pc
mount /dev/mapper/pc /tmp/pc
bash /tmp/pc/root/ostree/deploy/default/deploy/*/usr/libexec/pcos/pcos-reset-admin
umount /tmp/pc
cryptsetup close pc
