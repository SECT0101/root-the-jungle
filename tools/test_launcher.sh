#!/bin/bash
# Runs payload.sh on a Linux PC with stand-ins for the Pager's commands and for Python.
# Run: bash tools/test_launcher.sh       (everything happens in a throwaway folder)

SRC="$(cd "$(dirname "$0")/../library/user/games/RootTheJungle" && pwd)" || exit 1
T=$(mktemp -d "$HOME/jng.XXXXXX") || exit 1
trap 'rm -rf "$T"' EXIT
mkdir -p "$T"/{bin,py,var,etc,stage,pager/payloads/user/games,pager/loot}
GAME="$T/pager/payloads/user/games/RootTheJungle"
cp -r "$SRC" "$GAME"

cat > "$T/stand-in" <<S
#!/bin/bash
echo "\$(basename "\$0") \$*" >> $T/calls
[ "\$(basename "\$0")" = CONFIRMATION_DIALOG ] && echo 1
exit 0
S
chmod +x "$T/stand-in"
for c in LED LOG ERROR_DIALOG UI_TAKEOVER UI_RELEASE CONFIRMATION_DIALOG START_SPINNER STOP_SPINNER opkg; do cp "$T/stand-in" "$T/bin/$c"; done
cat > "$T/py/python3" <<S
#!/bin/bash
[ "\$1" = -c ] && { echo 3.11; exit 0; }
case "\$(cat $T/mode)" in
  ok) echo "loaded in 1.0 s, \$(basename "\$JNG_SAVE")" > "\$JNG_REPORT"; echo "30.0 pictures/s" >&2; sleep 1; exit 0;;
  title) echo "loaded in 0.3 s" >&2; sleep 1; exit 0;;
  crash) echo "ValueError: boom" >&2; exit 1;;
  long) trap 'echo "game stopped" >> $T/calls; exit 0' TERM; while :; do sleep 0.2; done;;
esac
S
chmod +x "$T/py/python3"
sed -e "s#/mmc/usr/bin/python3#$T/none#g; s#/usr/bin/python3#$T/py/python3#g; s#/mmc/root/#$T/none/#g; s#/root/#$T/pager/#g" \
    -e "s#/tmp/#$T/var/#g; s#/etc/pineapplepager#$T/etc#g; s#/sys/class/gpio/vibrator/value#$T/motor#" "$SRC/payload.sh" > "$T/stage/payload.sh"
echo 0 > "$T/motor"
export PATH="$T/bin:$PATH" DUCKYSCRIPT_USER_CONFIRMED=1

bad=0
check() {  # check NAME WANTED_EXIT TEXT...: every TEXT must be in the calls, or must not when it starts with !
    local name=$1 want=$2 t ok=1; shift 2
    [ "$rc" = "$want" ] || ok=0
    for t in "$@"; do
        if [ "${t#!}" != "$t" ]; then grep -qF "${t#!}" "$T/calls" && ok=0; else grep -qF "$t" "$T/calls" || ok=0; fi
    done
    if [ $ok = 1 ]; then echo "ok    $name"; else bad=1; echo "WRONG $name (exit $rc)"; cat "$T/calls"; fi
}
run() { : > "$T/calls"; echo "$1" > "$T/mode"; (cd "$T/stage" && bash payload.sh); rc=$?; }

echo 2.1.0 > "$T/etc/version"
run ok;    check "normal run" 0 "UI_TAKEOVER" "UI_RELEASE" "LOG white loaded in 1.0 s, progress.txt" "LED OFF" "!ERROR_DIALOG"
run title; check "nothing played, so no old speed report" 0 "UI_RELEASE" "!LOG white loaded in 1.0 s" "!Speed report" "!ERROR_DIALOG"
run crash; check "game error is shown" 1 "UI_RELEASE" "ERROR_DIALOG Game error (1): ValueError: boom" "LED FAIL"
echo 1.0.4 > "$T/etc/version"
run ok;    check "old firmware" 1 "ERROR_DIALOG Root the Jungle needs Pager firmware" "!UI_TAKEOVER"
printf 1.0.4 > "$T/etc/version"
run ok;    check "old firmware, version file without a line break" 1 "ERROR_DIALOG Root the Jungle needs Pager firmware" "!UI_TAKEOVER"
echo 2.1.0 > "$T/etc/version"
exec 9>>"$T/var/pagerscribe-display.lock"; flock -n 9
run ok 9>&-; check "screen in use" 1 "ERROR_DIALOG Another app has the screen" "!UI_TAKEOVER"
exec 9>&-
mv "$T/py/python3" "$T/py/away"
run ok;    check "Python missing, install fails" 1 "CONFIRMATION_DIALOG" "opkg -d mmc install python3-light" "ERROR_DIALOG Python install failed"
mv "$T/py/away" "$T/py/python3"
mv "$GAME" "$T/away"
run ok;    check "game files missing" 1 "ERROR_DIALOG Game files not found"
mv "$T/away" "$GAME"
for sig in TERM KILL; do
    : > "$T/calls"; echo long > "$T/mode"; echo 1 > "$T/motor"
    (cd "$T/stage" && exec bash payload.sh) & p=$!
    sleep 1.5; kill -$sig $p; wait $p 2>/dev/null; sleep 5
    rc="$(cat "$T/motor") $(grep -c UI_RELEASE "$T/calls") $(pgrep -fc "$T/py/python3")"
    check "stopped with $sig: motor off, screen given back once, nothing left running" "0 1 0" "game stopped" "LED OFF"
done
cat > "$T/bin/UI_TAKEOVER" <<S
#!/bin/bash
sleep 2; echo "UI_TAKEOVER" >> $T/calls
S
: > "$T/calls"; echo long > "$T/mode"
(cd "$T/stage" && exec bash payload.sh) & p=$!
sleep 1; kill -TERM $p; wait $p 2>/dev/null; sleep 1
rc="$(grep -c UI_RELEASE "$T/calls") $(pgrep -fc "$T/py/python3")"
check "stopped while it takes over the screen: screen given back once" "1 0" "UI_TAKEOVER" "LED OFF"
[ $bad = 0 ] && echo "all launcher checks passed"
exit $bad
