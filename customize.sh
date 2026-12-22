#!/system/bin/sh

ui_print "·················@@..@@@@@@@@"
ui_print "·············@@@@..@@@@@@@@@@@@@@"
ui_print "··········@@@@@..@@@@@@@@@@@@@@@@@@@"
ui_print "········@@@@@..@@@@@@@@@@@@@@@@@@@@@@@"
ui_print "······@@@@@@..@@@@@@@@@@@@@@@@@@@@@@@@@@"
ui_print "·····@@@@@@..@@@@@@@@@@@@@@@@@@@@@@@@@@@@"
ui_print "····@@@@@@@..@@@@@@@@@@@@@.........@@@@@@@"
ui_print "····@@@@@@@..@@@@@@@@@@@..@@@@@@@@@...@@@@"
ui_print "···@@@@@@@@@..@@@@@@@@@.@@@@@@@@@@@@@@..@@@"
ui_print "···@@@@@@@@@@..@@@@@@@@@@@@@@@@@@@@@@@@@..@"
ui_print "···@@@@@@@@@@@@......@@@@..@@@@@@@@@@@@@..@"
ui_print "···@@@@@@@@@@@@@@@@@@@@@@@..@@@@@@@@@@@@@@@"
ui_print "····@@@@@@@@@@@@@@@@@@@@@@@..@@@@@@@@@@@@@"
ui_print "····@@@@@@@@@@@@@@@@@@@@@@@..@@@@@@@@@@@@@"
ui_print "·····@..@@@@@@@@@@@@@@@@@@..@@@@@@@@@@@@@"
ui_print "······@@..@@@@@@@@@@@@@@@..@@@@@@@@@@@@@"
ui_print "········@@...@@@@@@@@....@@@@@@@@@@@@@"
ui_print "··········@@@@.......@@@@@@@@@@@@@@@"
ui_print "·············@@@@@@@@@@@@@@@@@@@@"
ui_print "·················@@@@@@@@@@@@"
ui_print "·············Ultimate Cleaner"
ui_print "···············dev : @fuckyoustan"

# ENVIRONMENT VARIABLES
[ -z "$NVBASE" ] && NVBASE="/data/adb"
[ -z "$MODID" ] && MODID=$(grep_prop id "$MODPATH/module.prop")
LIVE_DIR="$NVBASE/modules/$MODID"
OLD_DIR="/data/adb/modules/InazumaRamCleaner"
PREVIOUS_DIR="/data/adb/modules/Inazuma-RamCleaner"

EXC=""; INC=""; HAS_EXC=0; HAS_INC=0
for d in "$OLD_DIR" "$PREVIOUS_DIR" "$LIVE_DIR"; do
    if [ -f "$d/exclude_list.txt" ]; then
        EXC=$(cat "$d/exclude_list.txt")
        HAS_EXC=1
    fi
    if [ -f "$d/include_list.txt" ]; then
        INC=$(cat "$d/include_list.txt")
        HAS_INC=1
    fi
done

[ -d "$OLD_DIR" ] && rm -rf "$OLD_DIR"
[ -d "$PREVIOUS_DIR" ] && rm -rf "$PREVIOUS_DIR"

if [ "$HAS_EXC" = 1 ] || [ "$HAS_INC" = 1 ]; then
    ui_print "- Preserving existing configuration files..."
    [ "$HAS_EXC" = 1 ] && printf '%s\n' "$EXC" > "$MODPATH/exclude_list.txt"
    [ "$HAS_INC" = 1 ] && printf '%s\n' "$INC" > "$MODPATH/include_list.txt"
fi
unset EXC INC HAS_EXC HAS_INC

ui_print "- Setting permissions..."
set_perm_recursive "$MODPATH" 0 0 0755 0755
chmod 0755 "$MODPATH"/*.sh 2>/dev/null

# KERNELSU / APATCH / MAGISK HOT INSTALL (NO REBOOT)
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
