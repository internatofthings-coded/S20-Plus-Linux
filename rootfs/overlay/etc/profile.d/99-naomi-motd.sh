# Display Naomi Linux adaptive MOTD on interactive login shells (local or SSH)
if [ -t 1 ] && [ -x /usr/local/bin/naomi-motd ] && [ -z "${NAOMI_MOTD_SHOWN:-}" ]; then
    export NAOMI_MOTD_SHOWN=1
    /usr/local/bin/naomi-motd 2>/dev/null || true
fi
