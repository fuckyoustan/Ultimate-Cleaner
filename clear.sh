#!/system/bin/sh
MODPATH=/data/adb/modules/UltimateCleaner
ZRAM=$(cat /sys/block/zram0/disksize)
SWAPPINESS=$(cat /proc/sys/vm/swappiness)
LVL=3
echo "=================================="
echo "your zram is $ZRAM"
echo "your swappiness is $SWAPPINESS"
echo "=================================="


# 1. LOCK MECHANISM (Anti-hang on overlapping executions)
LOCKFILE="/data/local/tmp/inazuma_cleaner.lock"
if [ -f "$LOCKFILE" ]; then
    PID=$(cat "$LOCKFILE" 2>/dev/null)
    if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
        echo "Script is already running in background (PID: $PID). Please wait."
        exit 75
    fi
fi
echo $$ > "$LOCKFILE"
trap 'rm -f "$LOCKFILE"' EXIT INT TERM
# 2. READ CONFIG
EXCLUDE_PACKAGE=""
if [ -e "$MODPATH/exclude_list.txt" ]; then
    EXCLUDE_PACKAGE=$(tr '\r\n\t' '   ' < "$MODPATH/exclude_list.txt" 2>/dev/null) || exit 1
fi
USER_APPS=$(timeout 3 pm list packages -e -3 2>/dev/null) || exit 1
USER_APPS=$(printf '%s\n' "$USER_APPS" | sed 's/^package://')
valid_package() {
    printf '%s\n' "$1" | grep -Eq '^[a-zA-Z0-9_]+(\.[a-zA-Z0-9_]+)+$'
}
TOP_APP=$(timeout 2 dumpsys activity activities 2>/dev/null | awk '/topResumedActivity/ && !d { for(i=1;i<=NF;i++) if ($i ~ /\//) { split($i,a,"/"); print a[1]; d=1; break } }')
if ! valid_package "$TOP_APP"; then
    TOP_APP=$(timeout 1 dumpsys window 2>/dev/null | grep mCurrentFocus | tail -n 1 | grep -oE '[a-zA-Z0-9._]+/[a-zA-Z0-9._]+' | cut -d/ -f1)
fi
if ! valid_package "$TOP_APP"; then
    echo "Cannot detect the foreground app; stopping aborted."
    exit 1
fi
EXCLUDE_PACKAGE="$EXCLUDE_PACKAGE $TOP_APP android com.android.systemui com.android.phone"
echo "Top App Protected: $TOP_APP"
ALL_PROCESSES=$(ps -A) || exit 1
SKIPPED=""
echo "Stopping third-party apps except Protected..."
for PACKAGE in $USER_APPS; do
    valid_package "$PACKAGE" || continue
    case " $EXCLUDE_PACKAGE " in
        *" $PACKAGE "*)
            SKIPPED="$SKIPPED $PACKAGE"
            continue
            ;;
    esac
    echo "Force-stop: $PACKAGE"
    am force-stop "$PACKAGE" >/dev/null 2>&1
    if printf '%s\n' "$ALL_PROCESSES" | awk -v pkg="$PACKAGE" '{ for (i=1; i<=NF; i++) if ($i == pkg || index($i, pkg ":") == 1) found=1 } END { exit !found }'; then
        killall -9 "$PACKAGE" 2>/dev/null
        pkill -9 -x "$PACKAGE" 2>/dev/null
    fi
done
echo "=================================="
echo "Done: Third-party apps processed. Skipped:${SKIPPED:- (none)}"
sleep 1


echo "=================================="
echo "Reset zram usage"
echo 1 > /proc/sys/vm/swappiness
echo 1 > /proc/sys/vm/compact_memory
echo 3 > /proc/sys/vm/drop_caches
sleep 5
swapoff /dev/block/zram0 & sleep 0.5; pkill -15 swapoff
echo "=================================="
echo "$SWAPPINESS" > /proc/sys/vm/swappiness
sleep 5
echo "Reclaim zram usage"
$MODPATH/force_compact.sh "$LVL"
echo "=================================="
