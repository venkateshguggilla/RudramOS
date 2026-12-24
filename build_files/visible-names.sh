# shellcheck shell=bash
# Finds and rewords "Bluefin" in the parts of app grid entries people can see. Sourced by
# build.sh and branding.sh; tested by tests/test-visible-names.sh.
# Only names, descriptions and search words count: Icon, Exec, file names and comments may keep
# ids such as io.projectbluefin.chairlift, which nobody sees and the app needs.
VISIBLE_KEYS='^(Name|GenericName|Comment|Keywords)(\[[^]]*\])?[[:space:]]*='

# Print the given .desktop files that show in the app grid and visibly name Bluefin.
# Succeeds if there are any.
entries_naming_bluefin() {
    local f found=1
    for f in "$@"; do
        if grep -q '^NoDisplay=true' "${f}"; then continue; fi
        if grep -qiE "${VISIBLE_KEYS}.*bluefin" "${f}"; then
            echo "${f}"
            found=0
        fi
    done
    return "${found}"
}

# Bluefin → RudramOS in one entry's visible text, in any upper/lower case
reword_entry() {
    sed -i -E "/${VISIBLE_KEYS}/ s/Bluefin/RudramOS/Ig" "$1"
}
