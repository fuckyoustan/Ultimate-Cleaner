#!/system/bin/sh

ui_print "======================================"
ui_print "           MODULE INFORMATION         "
ui_print "======================================"
ui_print " Name       : $(grep_prop name "$MODPATH/module.prop")"
ui_print " Version    : $(grep_prop version "$MODPATH/module.prop")"
ui_print " Author     : $(grep_prop author "$MODPATH/module.prop")"
ui_print ""

ui_print "======================================"
ui_print "           DEVICE INFORMATION         "
ui_print "======================================"
ui_print " Model      : $(getprop ro.product.model)"
ui_print " Brand      : $(getprop ro.product.manufacturer)"
ui_print " Android    : $(getprop ro.build.version.release)"
ui_print " Kernel     : $(uname -r)"
ui_print ""

ui_print "======================================"
ui_print "            ROOT ENVIRONMENT          "
ui_print "======================================"
if [ -n "$APATCH" ]; then
    ROOT_METHOD="APatch"
    ROOT_VERSION="$APATCH_VER ($APATCH_VER_CODE)"
elif [ -n "$KSU" ]; then
    if [ -n "$KSU_NEXT" ]; then
        ROOT_METHOD="KernelSU Next"
    else
        ROOT_METHOD="KernelSU"
    fi
    ROOT_VERSION="$KSU_KERNEL_VER_CODE ($KSU_VER_CODE)"
elif [ -n "$MAGISK_VER_CODE" ]; then
    ROOT_METHOD="Magisk"
    ROOT_VERSION="$MAGISK_VER ($MAGISK_VER_CODE)"
else
    ROOT_METHOD="Unknown"
    ROOT_VERSION="N/A"
fi
ui_print " Method     : $ROOT_METHOD"
ui_print " Version    : $ROOT_VERSION"
ui_print ""

ui_print "======================================"
ui_print "         CLEANER INSTALLATION         "
ui_print "======================================"

DEVICE_ABI=$(getprop ro.product.cpu.abi 2>/dev/null)
[ -n "$DEVICE_ABI" ] || DEVICE_ABI="$ARCH"
case "$DEVICE_ABI" in
    arm64-v8a|arm64) ABI="arm64-v8a"; BINARY_SUFFIX="arm64" ;;
    armeabi-v7a|arm) ABI="armeabi-v7a"; BINARY_SUFFIX="arm" ;;
    x86) ABI="x86"; BINARY_SUFFIX="x86" ;;
    x86_64|x64) ABI="x86_64"; BINARY_SUFFIX="x86_64" ;;
    *) ui_print " Unsupported Android ABI: $DEVICE_ABI"; abort "No compatible cleaner binary" ;;
esac
BINARY_SOURCE="$MODPATH/system/bin/ultimate-cleaner-$BINARY_SUFFIX"
[ -f "$BINARY_SOURCE" ] || abort "Cleaner binary missing for $ABI"
ui_print " ABI        : $ABI"

[ -z "$NVBASE" ] && NVBASE="/data/adb"
[ -z "$MODID" ] && MODID=$(grep_prop id "$MODPATH/module.prop")
LIVE_DIR="$NVBASE/modules/$MODID"
OLD_DIR="/data/adb/modules/InazumaRamCleaner"
PREVIOUS_DIR="/data/adb/modules/Inazuma-RamCleaner"

EXC=""; INC=""; RAM_LEVEL=""; FILE_LEVEL=""; HAS_EXC=0; HAS_INC=0
for d in "$OLD_DIR" "$PREVIOUS_DIR" "$LIVE_DIR"; do
    if [ -f "$d/exclude_list.txt" ]; then
        EXC=$(cat "$d/exclude_list.txt")
        HAS_EXC=1
    fi
    if [ -f "$d/include_list.txt" ]; then
        INC=$(cat "$d/include_list.txt")
        HAS_INC=1
    fi
    if [ -f "$d/ram_level.conf" ]; then
        RAM_LEVEL=$(cat "$d/ram_level.conf")
    elif [ -f "$d/clear.sh" ]; then
        RAM_LEVEL=$(sed -n 's/^LVL=\([0-3]\)$/\1/p' "$d/clear.sh" | head -n 1)
    fi
    if [ -f "$d/file_cleaner.conf" ]; then
        FILE_LEVEL=$(cat "$d/file_cleaner.conf")
    fi
done

[ -d "$OLD_DIR" ] && rm -rf "$OLD_DIR"
[ -d "$PREVIOUS_DIR" ] && rm -rf "$PREVIOUS_DIR"

ui_print "- Preserving existing configuration files..."
[ "$HAS_EXC" = 1 ] && printf '%s\n' "$EXC" > "$MODPATH/exclude_list.txt"
[ "$HAS_INC" = 1 ] && printf '%s\n' "$INC" > "$MODPATH/include_list.txt"
case "$RAM_LEVEL" in 0|1|2|3) printf '%s\n' "$RAM_LEVEL" > "$MODPATH/ram_level.conf" ;; esac
case "$FILE_LEVEL" in 0|1|2|3) printf '%s\n' "$FILE_LEVEL" > "$MODPATH/file_cleaner.conf" ;; esac
unset EXC INC RAM_LEVEL FILE_LEVEL HAS_EXC HAS_INC

cp -f "$BINARY_SOURCE" "$MODPATH/ultimate-cleaner" || abort "Failed to install cleaner binary"
chmod 0755 "$MODPATH/ultimate-cleaner" || abort "Failed to set cleaner permissions"
rm -rf "$MODPATH/system"
ui_print " Binary     : installed"

set_perm_recursive "$MODPATH" 0 0 0755 0755

if [ "$KSU_HAS_HOT_INSTALL" = "true" ]; then
    ui_print "- Hot installing $MODID to $LIVE_DIR..."
    export MODULE_HOT_INSTALL_REQUEST=true

elif [ "$BOOTMODE" = "true" ]; then
    ui_print "- Direct installing $MODID to $LIVE_DIR (no reboot)..."
    mkdir -p "$LIVE_DIR"
    cp -af "$MODPATH/." "$LIVE_DIR/"
    rm -f "$LIVE_DIR/customize.sh"

    (
        sleep 1
        rm -f "$LIVE_DIR/update" "$LIVE_DIR/remove" "$LIVE_DIR/disable"
        rm -rf "$NVBASE/modules_update/$MODID"
    ) >/dev/null 2>&1 </dev/null &
fi

ui_print ""
ui_print "======================================"
ui_print "             FINALIZATION             "
ui_print "======================================"
ui_print " Installation completed successfully"
ui_print "======================================"
