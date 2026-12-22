#!/system/bin/sh
MODPATH=/data/adb/modules/UltimateCleaner
LEVEL=${1:-$(cat "$MODPATH/file_cleaner.conf" 2>/dev/null)}
LEVEL=${LEVEL:-0}

case "$LEVEL" in
    0|1|2) ;;
    *) echo "Invalid file-cleaning level: $LEVEL" >&2; exit 2 ;;
esac

# These are app-owned cache directories. Other app data is intentionally out of scope.
set -- /data/user/0/*/cache /data/user_de/0/*/cache /data/data/*/cache
if [ "$LEVEL" -ge 1 ]; then
    set -- "$@" /data/user/0/*/code_cache /data/user_de/0/*/code_cache /data/data/*/code_cache
fi
if [ "$LEVEL" -ge 2 ]; then
    set -- "$@" /data/user/*/*/cache /data/user_de/*/*/cache
fi

removed=0
for cache_dir do
    [ -d "$cache_dir" ] || continue
    case "$cache_dir" in
        /data/user/0/*/cache|/data/user_de/0/*/cache|/data/data/*/cache|\
        /data/user/0/*/code_cache|/data/user_de/0/*/code_cache|/data/data/*/code_cache|\
        /data/user/*/*/cache|/data/user_de/*/*/cache) ;;
        *) echo "Refusing unrecognized path: $cache_dir" >&2; exit 3 ;;
    esac
    find "$cache_dir" -mindepth 1 -maxdepth 1 -exec rm -rf {} + || exit 1
    removed=$((removed + 1))
done

echo "Temporary file cleanup level $LEVEL finished. Cache directories processed: $removed"
