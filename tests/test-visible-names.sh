#!/bin/bash
# Tests for build_files/visible-names.sh: only text people see may not say Bluefin.
# Run: bash tests/test-visible-names.sh

set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
source "${ROOT}/build_files/visible-names.sh"
work=$(mktemp -d)
trap 'rm -rf "${work}"' EXIT
failures=0

assert() {
    local desc="$1"
    shift
    if "$@" >/dev/null 2>&1; then echo "ok   ${desc}"; else echo "FAIL ${desc}"; failures=$((failures + 1)); fi
}
refute() {
    local desc="$1"
    shift
    if "$@" >/dev/null 2>&1; then echo "FAIL ${desc}"; failures=$((failures + 1)); else echo "ok   ${desc}"; fi
}

# A ChairLift-like entry (its icon and command are named after Bluefin), plus the given lines
entry="${work}/io.projectbluefin.chairlift.desktop"
sample() {
    cat >"${entry}" <<'DESKTOP'
# Vendored from https://github.com/projectbluefin/chairlift for Bluefin
[Desktop Entry]
Type=Application
Name=ChairLift
Comment=Manage your system
Exec=/usr/bin/chairlift --id io.projectbluefin.chairlift
Icon=io.projectbluefin.chairlift
DESKTOP
    if (( $# )); then printf '%s\n' "$@" >>"${entry}"; fi
}

sample
refute "Bluefin in Icon, Exec, comments and the file name is fine" entries_naming_bluefin "${entry}"

for line in 'Name=Bluefin Tools' 'GenericName=Bluefin Settings' 'Comment=Manage Bluefin' \
    'Keywords=system;bluefin;' 'Name[fr]=Outils Bluefin' 'Comment[pt_BR]=Gerencie o Bluefin'; do
    sample "${line}"
    assert "found: ${line}" entries_naming_bluefin "${entry}"
    reword_entry "${entry}"
    refute "reworded: ${line}" entries_naming_bluefin "${entry}"
    assert "  now says RudramOS" grep -qxF "$(sed 's/bluefin/RudramOS/I' <<<"${line}")" "${entry}"
    assert "  icon id kept" grep -qx 'Icon=io.projectbluefin.chairlift' "${entry}"
    assert "  command kept" grep -qx 'Exec=/usr/bin/chairlift --id io.projectbluefin.chairlift' "${entry}"
done

sample 'Comment=Manage Bluefin' 'NoDisplay=true'
refute "hidden entries are skipped" entries_naming_bluefin "${entry}"

sample 'Comment=Manage Bluefin'
printf '[Desktop Entry]\nName=Clean\n' >"${work}/clean.desktop"
assert "only the offending file is listed" \
    test "$(entries_naming_bluefin "${entry}" "${work}/clean.desktop")" = "${entry}"

echo
if (( failures > 0 )); then echo "${failures} test(s) failed"; exit 1; fi
echo "all tests passed"
