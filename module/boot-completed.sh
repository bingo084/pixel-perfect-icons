#!/system/bin/sh
# Restore the reviewed numeric mappings after PackageManager prepares its idmaps.
# Icon-cache clearing still happens only after installation/update.
MODDIR=${0%/*}
[ ! -f "$MODDIR/disable" ] && [ ! -f "$MODDIR/remove" ] || exit 0
mapping_ready=true
if [ -s "$MODDIR/numeric-targets.tsv" ] && ! sh "$MODDIR/numeric.sh" apply; then
    mapping_ready=false
fi
if [ -f "$MODDIR/.refresh-pending" ]; then
    exec sh "$MODDIR/refresh.sh" auto "$mapping_ready"
fi
[ "$mapping_ready" = true ]
