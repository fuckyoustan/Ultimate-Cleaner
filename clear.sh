#!/system/bin/sh
MODPATH=/data/adb/modules/UltimateCleaner
ZRAM=$(cat /sys/block/zram0/disksize)
SWAPPINESS=$(cat /proc/sys/vm/swappiness)
LVL=3
echo "=================================="
echo "your zram is $ZRAM"
echo "your swappiness is $SWAPPINESS"
echo "=================================="
echo 1 > /proc/sys/vm/swappiness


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
# 2. READ CONFIG & FETCH PROCESSES (With timeout to prevent freeze)
EXCLUDE_PACKAGE=$(tr '\r\n' '  ' < "$MODPATH/exclude_list.txt" 2>/dev/null)
INCLUDE_PACKAGE=$(tr '\r\n' '  ' < "$MODPATH/include_list.txt" 2>/dev/null)
# Timeout 3s for pm to prevent freeze if PackageManager is busy
USER_APPS=$(timeout 3 pm list packages -e -3 2>/dev/null | sed 's/package://g')
# Timeout 2s for Top App detection (Anti-deadlock dumpsys)
TOP_APP=$(timeout 2 dumpsys activity activities 2>/dev/null | awk '/topResumedActivity/ && !d { for(i=1;i<=NF;i++) if ($i ~ /\//) { split($i,a,"/"); print a[1]; d=1; break } }')
[ -z "$TOP_APP" ] && TOP_APP=$(timeout 1 dumpsys window 2>/dev/null | grep mCurrentFocus | tail -n 1 | grep -oE '[a-zA-Z0-9._]+/[a-zA-Z0-9._]+' | cut -d/ -f1)
EXCLUDE_PACKAGE="$EXCLUDE_PACKAGE $TOP_APP android com.android.systemui com.android.phone"
echo "Top App Protected: ${TOP_APP:-None}"
echo "Scanning running processes in RAM..."
# Snapshot running processes once for maximum speed
ALL_PROCESSES=$(ps -A)
SKIPPED=""
# BLOCK 1: USER APPS (am force-stop + SIGKILL 9)
echo "----------------------------------"
echo "Stopping & killing active apps..."
for PACKAGE in $USER_APPS; do
    # Validate package name (must contain a dot)
    case "$PACKAGE" in *.*) ;; *) continue ;; esac
    # Check if excluded or Top App
    case " $EXCLUDE_PACKAGE " in
        *" $PACKAGE "*)
            SKIPPED="$SKIPPED $PACKAGE"
            continue
            ;;
    esac
    # Skip immediately if NOT running in RAM
    if ! echo "$ALL_PROCESSES" | grep -q "$PACKAGE"; then
        continue
    fi
    echo "Stop & SIGKILL user app: $PACKAGE"
    # Step 1: Detach from ActivityManager cleanly
    am force-stop "$PACKAGE" >/dev/null 2>&1
    # Step 2: Kill remaining background / native workers with Signal 9
    killall -9 "$PACKAGE" 2>/dev/null
    pkill -9 -f "$PACKAGE" 2>/dev/null
done
if [ -n "$INCLUDE_PACKAGE" ]; then
    echo "----------------------------------"
    echo "Force killing included list (SIGKILL 9)..."
    for PACKAGE in $INCLUDE_PACKAGE; do
        # Validate package name
        case "$PACKAGE" in *.*) ;; *) continue ;; esac
        # Absolute protection: Exclude & Top App MUST NEVER be killed
        case " $EXCLUDE_PACKAGE " in
            *" $PACKAGE "*)
                echo "Protected (Skipping): $PACKAGE"
                continue
                ;;
        esac
        # Skip immediately if NOT running in RAM
        if ! echo "$ALL_PROCESSES" | grep -q "$PACKAGE"; then
            continue
        fi
        echo "SIGKILL 9: $PACKAGE"
        killall -9 "$PACKAGE" 2>/dev/null
        pkill -9 -f "$PACKAGE" 2>/dev/null
    done
fi
echo "=================================="
echo "Done: Running apps processed. Skipped:${SKIPPED:- (none)}"
sleep 1


echo "=================================="
echo "Reset zram usage"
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
