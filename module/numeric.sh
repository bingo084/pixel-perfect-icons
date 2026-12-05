#!/system/bin/sh
# Maintain only this module's reviewed idmaps. Never changes application APKs.
exec 2>&1
MODDIR=${0%/*}
MODE=${1:-check}
REQUESTED=${2:-}
STATEDIR=/data/adb/pixel-perfect-icons
case "$MODE" in apply|check) ;; *) exit 2 ;; esac
[ -s "$MODDIR/numeric-targets.tsv" ] || exit 0
[ "$(id -u)" = 0 ] || exit 2
[ -f "$MODDIR/numeric-icons.jar" ] || exit 2
TAB=$(printf '\t')

helper() {
    CLASSPATH="$MODDIR/numeric-icons.jar" timeout 20s app_process -Xmx64m /system/bin NumericIcons "$@"
}

launcher_icon_ids() {
    cmd package resolve-activity --user 0 -a android.intent.action.MAIN -c android.intent.category.LAUNCHER "$1" |
        sed -n 's/.* icon=\(0x[0-9a-fA-F]*\) .*/\1/p' | tr '[:upper:]' '[:lower:]' | awk '!/^0x0+$/ && !seen[$0]++'
}

named_launcher_is_covered() (
    package=$1 current=$2 aliases=$3.launcher_aliases
    [ -n "$current" ] && [ -s "$MODDIR/maps.tsv" ] || exit 1
    state=
    while IFS="$TAB" read -r map_overlay resource; do
        [ "$map_overlay" = "$aliases" ] || continue
        if [ -z "$state" ]; then
            state=$(cmd overlay dump --user 0 "$aliases") || exit 1
        fi
        printf '%s\n' "$state" | awk -v id="$current" -v resource="$resource" '
            $1 == id && index($0, "(" resource " -> drawable/clean_icon)") { mapped = 1 }
            END { exit !mapped }
        ' || continue
        value=$(cmd overlay lookup --user 0 --verbose "$package" "$package:$resource") || continue
        if printf '%s\n' "$value" | awk -v overlay="$aliases" '
            /^Best matching is from / { owner = $NF }
            { selected = $0 }
            END { exit !(owner == overlay && selected ~ /\/clean_icon\.xml$/) }
        '; then
            echo "Selected adaptive icon for named launcher entry: $package ($current)"
            exit 0
        fi
    done < "$MODDIR/maps.tsv"
    exit 1
)

one() (
    package=$1 overlay=$2 seed_name=$3 seed_overlay=$4 target_overlay=$5 preserve_color=$6
    printf '%s\n' "$package" | grep -Eq '^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$' || exit 2
    [ "$overlay" = "local.pixelperfecticons.$(printf '%s' "$package" | tr '[:upper:].' '[:lower:]_')" ] || exit 2
    printf '%s\n' "$seed_name" | grep -Eq '^(drawable|mipmap)/[A-Za-z0-9_.$]+$' || exit 2
    case "$preserve_color" in true|false) ;; *) exit 2 ;; esac
    for resource in "$seed_overlay" "$target_overlay"; do
        printf '%s\n' "$resource" | grep -Eq '^0x7f[0-9a-f]{6}$' || exit 2
    done
    icons=$(launcher_icon_ids "$package")
    target=$(printf '%s\n' "$icons" | head -n 1)
    [ -n "$target" ] || { echo "No launcher entry for $package"; exit 1; }
    if named_launcher_is_covered "$package" "$target" "$overlay"; then
        [ "$MODE" = apply ] || exit 0
        # Keep the application's default icon ready for switching back from the named entry.
        target=$(printf '%s\n' "$icons" | sed -n '2p')
        [ -n "$target" ] || exit 0
    fi
    printf '%s\n' "$target" | grep -Eq '^0x7f[0-9a-f]{6}$' ||
        { echo "Launcher entry is not covered: $package ($target)"; exit 1; }
    idmap="/data/resource-cache/system_ext@overlay@$overlay.apk@idmap"
    overlay_apk="/system_ext/overlay/$overlay.apk"
    [ -f "$idmap" ] && [ ! -L "$idmap" ] && [ -f "$overlay_apk" ] || exit 2
    seed_drawable=clean_icon
    [ "$seed_overlay" = "$target_overlay" ] || seed_drawable=clean_seed
    state=$(idmap2 dump --idmap-path "$idmap") || exit 2
    seed=$(printf '%s\n' "$state" | awk -v name="$seed_name" -v drawable="$seed_drawable" \
        -v id="$target" -v seed="$seed_overlay" -v icon="$target_overlay" '
        $2 == "->" && (($3 == seed && index($0, "(" name " -> drawable/" drawable ")")) ||
                        ($1 == id && $3 == icon)) { found=$1; matches++ }
        END { if (matches != 1) exit 1; print found }') ||
        { echo "Launcher mapping is not recognized: $package"; exit 1; }
    printf '%s\n' "$seed" | grep -Eq '^0x7f[0-9a-f]{6}$' || exit 2
    paths=$(pm path "$package") || exit 2
    base=
    for line in $paths; do
        path=${line#package:}
        case "$path" in /data/app/*/base.apk) base=$path ;; esac
    done
    [ -n "$base" ] && [ -f "$base" ] || exit 2
    set -- "$idmap" "$seed" "$target" "$base" "$overlay_apk" "$seed_overlay" "$target_overlay" "$preserve_color"
    for line in $paths; do
        path=${line#package:}
        case "$path" in /data/app/*/split_*.apk) set -- "$@" "$path" ;; esac
    done
    if [ "$MODE" = check ]; then
        helper check "$@"
        exit $?
    fi
    # The ordinary boot case is a no-op if the verified mapping is already correct.
    if helper check "$@" >/dev/null 2>&1; then
        echo "Mapping already correct: $package"
        exit 0
    fi
    # Remove only abandoned temporaries in this module's reserved per-overlay prefix.
    for stale in "/data/resource-cache/.pixel-perfect-icons-map-$overlay."*; do
        [ -f "$stale" ] && [ ! -L "$stale" ] || continue
        rm -f "$stale" || exit 1
    done
    temporary=$(mktemp "/data/resource-cache/.pixel-perfect-icons-map-$overlay.XXXXXX") || exit 1
    trap 'rm -f "$temporary"' 0
    cp -p "$idmap" "$temporary" || exit 1
    helper patch "$idmap" "$temporary" "$seed" "$target" "$base" "$overlay_apk" "$seed_overlay" "$target_overlay" || exit 1
    context=$(ls -Zd "$idmap") || exit 1
    context=${context%% *}
    case "$context" in u:object_r:*:s0) ;; *) echo 'Unexpected idmap context'; exit 1 ;; esac
    chcon "$context" "$temporary" || exit 1
    # Check the complete new mapping before atomically replacing the owned cache file.
    shift
    helper check "$temporary" "$@" || exit 1
    [ "$(pm path "$package")" = "$paths" ] && [ "$(launcher_icon_ids "$package")" = "$icons" ] ||
        { echo "Launcher entry changed during mapping: $package"; exit 1; }
    if [ ! -f "$MODDIR/.refresh-pending" ]; then
        printf 'numeric-mapping-update\n' > "$MODDIR/.refresh-pending" || exit 1
    fi
    mv -f "$temporary" "$idmap" || exit 1
    echo "Mapped ordinary launcher icon: $package"
)

process() {
    failed=0 found=false
    while IFS="$TAB" read -r package overlay seed seed_overlay target_overlay preserve_color; do
        [ -n "$package" ] || continue
        [ -z "$REQUESTED" ] || [ "$package" = "$REQUESTED" ] || continue
        found=true
        one "$package" "$overlay" "$seed" "$seed_overlay" "$target_overlay" "$preserve_color"
        code=$?
        if [ "$code" -eq 2 ]; then failed=2
        elif [ "$code" -ne 0 ] && [ "$failed" -eq 0 ]; then failed=1
        fi
    done < "$MODDIR/numeric-targets.tsv"
    [ "$found" = true ] || return 2
    return "$failed"
}

if [ "$MODE" = check ]; then
    process
    exit $?
fi
[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
umask 077
[ ! -L "$STATEDIR" ] || exit 1
mkdir -p "$STATEDIR" || exit 1
for name in mapping.lock last-mapping.log; do
    [ ! -L "$STATEDIR/$name" ] || exit 1
done
exec 8>"$STATEDIR/mapping.lock"
flock -n 0 <&8 || { echo 'Numeric mapping update is already running.'; exit 1; }
output=$(process)
status=$?
printf '%s\n' "$output" | tail -c 16384 > "$STATEDIR/last-mapping.log"
printf '%s\n' "$output"
exit "$status"
