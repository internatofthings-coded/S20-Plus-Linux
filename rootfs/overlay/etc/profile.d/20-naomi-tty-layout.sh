# Apply Naomi Linux tty1 OSK-safe terminal dimensions on local framebuffer console only.
# Never overrides PTY geometry on SSH or USB serial sessions.
if [ -t 0 ] && [ -z "${SSH_CONNECTION:-}" ]; then
    _naomi_tty="$(tty 2>/dev/null || true)"
    if [ "$_naomi_tty" = "/dev/tty1" ] && [ -r /run/naomi/tty1-geometry ]; then
        # shellcheck disable=SC1091
        . /run/naomi/tty1-geometry
        if [ -n "${NAOMI_TTY_ROWS:-}" ] && [ -n "${NAOMI_TTY_COLS:-}" ]; then
            stty rows "$NAOMI_TTY_ROWS" cols "$NAOMI_TTY_COLS" 2>/dev/null || true
        fi
    fi
    unset _naomi_tty
fi
