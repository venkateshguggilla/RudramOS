#!/bin/bash
# Tests for system_files/usr/libexec/pcos/pcos-reset-admin (all security keys lost, run from an
# installer USB). Run: bash tests/test-reset-admin.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOL="${ROOT}/system_files/usr/libexec/pcos/pcos-reset-admin"
work=$(mktemp -d)
trap 'rm -rf "${work}"' EXIT
failures=0
assert() {
    local desc="$1"
    shift
    if "$@" >/dev/null 2>&1; then echo "ok   ${desc}"; else echo "FAIL ${desc}"; failures=$((failures + 1)); fi
}

D="${work}/root/ostree/deploy/default/deploy"
for v in aaa.0 bbb.0; do
    mkdir -p "${D}/${v}/usr/libexec/pcos" "${D}/${v}/usr/share/pcos/pam" "${D}/${v}/etc/pam.d" "${D}/${v}/etc/pcos"
    cp "${TOOL}" "${D}/${v}/usr/libexec/pcos/"
    cp "${ROOT}"/system_files/usr/share/pcos/pam/* "${D}/${v}/usr/share/pcos/pam/"
    cp "${D}/${v}/usr/share/pcos/pam/pcos-admin.strong" "${D}/${v}/etc/pam.d/pcos-admin"
    echo strong >"${D}/${v}/etc/pcos/admin-mode"
done
touch "${D}/aaa.0.origin"

# As typed at the installer's prompt: the * may match several installed versions
out=$(bash "${D}"/*/usr/libexec/pcos/pcos-reset-admin)
assert "succeeds and says so" grep -q "Standard mode" <<<"${out}"
for v in aaa.0 bbb.0; do
    assert "${v}: password only" cmp "${D}/${v}/etc/pam.d/pcos-admin" "${ROOT}/system_files/usr/share/pcos/pam/pcos-admin.standard"
    assert "${v}: Control Center shows Standard" grep -qx standard "${D}/${v}/etc/pcos/admin-mode"
done
assert "refuses to run on the PC itself" bash -c "! bash '${TOOL}'"

echo
if (( failures > 0 )); then echo "${failures} test(s) failed"; exit 1; fi
echo "all tests passed"
