#!/system/bin/sh
# Read-only verification of the overlays and the resources actually selected.
exec 2>&1
MODDIR=${0%/*}
FORMAT=${1:-text}
case "$FORMAT" in text|--tsv) ;; *) echo 'Usage: check.sh [--tsv]'; exit 1 ;; esac
report() { [ "$FORMAT" = --tsv ] || printf '%s\n' "$*"; }
TAB=$(printf '\t')
check_targets() {
    part=$1 workers=$2
    index=0
    failed=0
    while IFS="$TAB" read -r package expected overlay; do
        [ -n "$package" ] || continue
        slot=$((index % workers))
        index=$((index + 1))
        [ "$slot" -eq "$part" ] || continue
        package_failed=0
        unknown=false
        issue=-
        if ! state=$(cmd overlay dump --user 0 "$overlay" 2>&1); then
            unknown=true
        fi
        if [ "$unknown" = false ] && printf '%s\n' "$state" | grep -Eq 'mState.*: STATE_ENABLED(_IMMUTABLE)?$'; then
            report "OK $package"
            if [ -s "$MODDIR/numeric-targets.tsv" ] && awk -F '\t' -v pkg="$package" '$1 == pkg {found=1} END {exit !found}' "$MODDIR/numeric-targets.tsv"; then
                if value=$(sh "$MODDIR/numeric.sh" check "$package" 2>&1); then
                    :
                else
                    code=$?
                    report "NOT SELECTED $package: $value"
                    failed=$((failed + 1))
                    package_failed=$((package_failed + 1))
                    issue=resource-not-selected
                    if [ "$code" -eq 2 ]; then unknown=true; issue=check-unavailable; fi
                fi
            else
                mapped=false
                while IFS="$TAB" read -r map_overlay resource; do
                    [ "$map_overlay" = "$overlay" ] || continue
                    printf '%s\n' "$state" | grep -Fq "($resource ->" || continue
                    mapped=true
                    if ! value=$(cmd overlay lookup --user 0 "$package" "$package:$resource" 2>&1); then
                        report "LOOKUP FAILED $package $resource: $value"
                        failed=$((failed + 1))
                        package_failed=$((package_failed + 1))
                        unknown=true
                    elif ! printf '%s\n' "$value" | grep -Fq 'clean_icon.xml'; then
                        report "NOT SELECTED $package $resource: $value"
                        failed=$((failed + 1))
                        package_failed=$((package_failed + 1))
                        [ "$issue" != - ] || issue=resource-not-selected
                    fi
                done < "$MODDIR/maps.tsv"
                if [ "$mapped" = false ]; then
                    report "MISSING MAP $package"
                    failed=$((failed + 1))
                    package_failed=$((package_failed + 1))
                    issue=mapping-missing
                fi
            fi
        else
            report "NOT ACTIVE $package
$state"
            failed=$((failed + 1))
            package_failed=$((package_failed + 1))
            issue=overlay-not-active
            if printf '%s\n' "$state" | grep -Fq 'STATE_NO_IDMAP'; then
                issue=mapping-missing
            elif printf '%s\n' "$state" | grep -Fq 'STATE_DISABLED'; then
                issue=disabled
            fi
        fi
        if [ "$FORMAT" = --tsv ]; then
            status=active
            [ "$package_failed" -eq 0 ] || status=inactive
            if [ "$unknown" = true ]; then
                status=unknown
                issue=check-unavailable
            fi
            printf '%s\t%s\t%s\n' "$package" "$status" "$issue"
        fi
    done < "$MODDIR/targets.tsv"
    [ "$FORMAT" = --tsv ] || printf '\nFailed overlay/resource checks: %s\n' "$failed"
    [ "$failed" -eq 0 ]
}

check_status_parallel() (
    scratch=$(mktemp -d "${TMPDIR:-/data/local/tmp}/pixel-icons-status.XXXXXX" 2>/dev/null) || {
        check_targets 0 1
        return
    }
    trap 'rm -f "$scratch"/[0-3]; rmdir "$scratch"' 0
    trap 'exit 1' HUP INT TERM
    pids=
    for shard in 0 1 2 3; do
        check_targets "$shard" 4 > "$scratch/$shard" &
        pids="$pids $!"
    done
    status=0
    for pid in $pids; do
        wait "$pid" || status=1
    done
    # Keep the same package order and output format as the sequential check.
    awk -F '\t' 'FNR == NR {order[++n] = $1; next}
        {line[$1] = $0}
        END {for (i = 1; i <= n; i++) if (order[i] in line) print line[order[i]]}' \
        "$MODDIR/targets.tsv" "$scratch"/[0-3] || status=1
    return "$status"
)

if [ "$FORMAT" = --tsv ]; then
    check_status_parallel
else
    check_targets 0 1
fi
