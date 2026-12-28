#!/usr/bin/env bash
# C2513 (docs/OPEN_FINDINGS.md; docs/GOVERNMENT_PROFILE.md 9.7, Table B): the bundled stack's
# calls home were all at their defaults on the NMAS host. This turns off, on that host:
# - Grafana's usage reporting, update and plugin-update checks, feedback links, news feed,
#   gravatar pictures, external snapshots and plugin catalogue: the drop-in
#   deploy/grafana/no-phone-home.conf, installed by name as
#   /etc/systemd/system/grafana-server.service.d/nmas-no-phone-home.conf (Grafana reads each
#   GF_ variable over grafana.ini, which stays as the package wrote it); grafana-server
#   restarted;
# - Loki's usage report (`analytics.reporting_enabled`, on by default in Loki 3): the block
#   appended to /etc/loki/local-config.yaml, written IN PLACE (the container bind-mounts that one
#   file, as c794 says); the loki container restarted;
# - Alloy's usage report: `--disable-reporting` in /etc/default/alloy's CUSTOM_ARGS, which
#   alloy.service passes to `alloy run`; alloy restarted.
#
# Measured 2026-12-28 ~20:3x UTC, read-only: Grafana 13.2.0, every one of those keys commented
# out in grafana.ini and no drop-in folder; Loki 3.3.2 in the container `loki`, its file naming
# no `analytics`, its effective configuration `reporting_enabled: true`; Alloy v1.19.2,
# CUSTOM_ARGS="". NetBox's census is not this host's (C2513 keeps it).
#
# On the NMAS host, as the operator's own user (sudo asked once):
#     bash <checkout>/scripts/host-steps/c2513-phone-homes-off.sh
# About 2 minutes. On a failure after a write it puts every copied file back, removes the
# drop-in and restarts the three. Undo by hand later (the step prints the folder):
#     sudo rm /etc/systemd/system/grafana-server.service.d/nmas-no-phone-home.conf && sudo systemctl daemon-reload && sudo systemctl restart grafana-server
#     sudo cp /var/backups/nmas/c2513-<stamp>/local-config.yaml /etc/loki/local-config.yaml && sudo docker restart loki
#     sudo cp /var/backups/nmas/c2513-<stamp>/alloy /etc/default/alloy && sudo systemctl restart alloy
. "$(dirname "$0")/lib.sh"

HERE=$(cd "$(dirname "$0")/../.." && pwd)
export DROPIN_SRC="$HERE/deploy/grafana/no-phone-home.conf"
export DROPIN_DIR=/etc/systemd/system/grafana-server.service.d
export DROPIN="$DROPIN_DIR/nmas-no-phone-home.conf"
export LOKI_CFG=/etc/loki/local-config.yaml
export ALLOY_ENV=/etc/default/alloy
export L=http://127.0.0.1:3100
export G=http://127.0.0.1:3000
export BACKUP
BACKUP=/var/backups/nmas/c2513-$(date -u +%Y%m%dT%H%M%SZ)
export NEW_LOKI NEW_ALLOY
NEW_LOKI=$(mktemp -d)/local-config.yaml
NEW_ALLOY=$(mktemp -d)/alloy

# ready URL: URL answers within 120 s (c788's bound for Loki; Grafana starts faster).
ready() {
    local i
    for i in $(seq 1 60); do
        curl -sf "$1" >/dev/null && return 0
        sleep 2
    done
    return 1
}
# env_of UNIT NAME: NAME=value as UNIT's main process holds it (names only asked for; no secret
# is among them).
env_of() {
    local pid
    pid=$(systemctl show -p MainPID --value "$1")
    sudo cat "/proc/$pid/environ" | tr '\0' '\n' | grep -E "^$2=" || true
}
# The Loki file with the analytics block appended: a top-level key, nothing else moved.
render_loki() {
    sudo cat "$LOKI_CFG"
    printf 'analytics:\n  reporting_enabled: false\n'
}
render_alloy() {
    sudo sed 's/^CUSTOM_ARGS=""$/CUSTOM_ARGS="--disable-reporting"/' "$ALLOY_ENV"
}
undo() {
    sudo rm -f "$DROPIN" && sudo systemctl daemon-reload && sudo systemctl restart grafana-server
    sudo cp "$BACKUP/local-config.yaml" "$LOKI_CFG" && sudo docker restart loki >/dev/null
    sudo cp "$BACKUP/alloy" "$ALLOY_ENV" && sudo systemctl restart alloy
    ready "$L/ready" && ready "$G/api/health" \
        && echo "  undone: the copied files back, the drop-in removed, the three restarted" \
        || echo "  the undo did NOT finish: $BACKUP holds the copies"
}
export -f ready env_of render_loki render_alloy undo

plan "run as the operator's own user, not root" \
     "Grafana, Loki and Alloy are up before" \
     "no drop-in of this name yet" \
     "Loki's file names no analytics yet" \
     "Alloy's CUSTOM_ARGS is empty" \
     "the copies are the files, byte for byte" \
     "the new Loki file differs by the analytics block alone" \
     "the new Alloy file differs by CUSTOM_ARGS alone" \
     "the installed drop-in is the repository's, byte for byte" \
     "Grafana is up after its restart" \
     "Grafana's process holds GF_ANALYTICS_REPORTING_ENABLED=false" \
     "Grafana's process holds all eight settings" \
     "Loki is ready after its restart" \
     "Loki's effective configuration says reporting_enabled: false" \
     "Alloy is active after its restart" \
     "Alloy runs with --disable-reporting"

not_root
check "Grafana, Loki and Alloy are up before" eq "ok" \
    'curl -sf "$G/api/health" >/dev/null && curl -sf "$L/ready" >/dev/null && systemctl is-active --quiet alloy && echo ok'
check "no drop-in of this name yet" eq "absent" '[ -e "$DROPIN" ] && echo present || echo absent'
check "Loki's file names no analytics yet" eq "0" 'sudo grep -c "^analytics:" "$LOKI_CFG" || true'
check "Alloy's CUSTOM_ARGS is empty" eq 'CUSTOM_ARGS=""' 'grep "^CUSTOM_ARGS=" "$ALLOY_ENV"'

step "copy Loki's file and Alloy's to $BACKUP" \
    'sudo mkdir -p "$BACKUP" && sudo cp -p "$LOKI_CFG" "$BACKUP/local-config.yaml" && sudo cp -p "$ALLOY_ENV" "$BACKUP/alloy"'
check "the copies are the files, byte for byte" rc0 "" \
    'sudo cmp "$LOKI_CFG" "$BACKUP/local-config.yaml" && sudo cmp "$ALLOY_ENV" "$BACKUP/alloy"'
step "render the new files" 'render_loki > "$NEW_LOKI" && render_alloy > "$NEW_ALLOY"'
check "the new Loki file differs by the analytics block alone" eq \
    "> analytics: | >   reporting_enabled: false" \
    'sudo diff "$LOKI_CFG" "$NEW_LOKI" | grep "^[<>]" | paste -sd"|" | sed "s/|/ | /g"'
check "the new Alloy file differs by CUSTOM_ARGS alone" eq \
    '< CUSTOM_ARGS="" | > CUSTOM_ARGS="--disable-reporting"' \
    'sudo diff "$ALLOY_ENV" "$NEW_ALLOY" | grep "^[<>]" | paste -sd"|" | sed "s/|/ | /g"'

ON_FAIL='undo'
ON_FAIL_WHAT="the copied files back, the drop-in removed, and the three restarted"
step "install Grafana's drop-in by name" \
    'sudo install -d -o root -g root -m 0755 "$DROPIN_DIR" && sudo install -o root -g root -m 0644 "$DROPIN_SRC" "$DROPIN"'
check "the installed drop-in is the repository's, byte for byte" rc0 "" 'cmp "$DROPIN_SRC" "$DROPIN"'
step "restart Grafana" 'sudo systemctl daemon-reload && sudo systemctl restart grafana-server'
check "Grafana is up after its restart" rc0 "" 'ready "$G/api/health"'
check "Grafana's process holds GF_ANALYTICS_REPORTING_ENABLED=false" eq \
    "GF_ANALYTICS_REPORTING_ENABLED=false" 'env_of grafana-server GF_ANALYTICS_REPORTING_ENABLED'
check "Grafana's process holds all eight settings" eq "8" \
    'n=0; for v in $(grep -o "GF_[A-Z_]*=[a-z]*" "$DROPIN_SRC"); do [ "$(env_of grafana-server "${v%%=*}")" = "$v" ] && n=$((n+1)); done; echo $n'

step "write Loki's file in place (same file, owner and mode)" 'sudo tee "$LOKI_CFG" < "$NEW_LOKI" >/dev/null'
step "restart Loki" 'sudo docker restart loki >/dev/null'
check "Loki is ready after its restart" rc0 "" 'ready "$L/ready"'
check "Loki's effective configuration says reporting_enabled: false" has \
    "reporting_enabled: false" 'curl -s "$L/config" | grep -A1 "^analytics:"'

step "write Alloy's file in place" 'sudo tee "$ALLOY_ENV" < "$NEW_ALLOY" >/dev/null'
step "restart Alloy" 'sudo systemctl restart alloy'
check "Alloy is active after its restart" rc0 "" 'sleep 3 && systemctl is-active --quiet alloy'
check "Alloy runs with --disable-reporting" has "--disable-reporting" \
    'ps -o args= -p "$(systemctl show -p MainPID --value alloy)"'
echo "   the copies: $BACKUP"
summary
