#!/usr/bin/env bash
# C2513's last part (docs/OPEN_FINDINGS.md; docs/GOVERNMENT_PROFILE.md 9.7, Table B): the host's
# NetBox (netbox-docker) still called home at its defaults: NetBox Labs' census, and the plugin
# catalogue. This sets, in netbox-docker's env/netbox.env (read by its netbox and netbox-worker
# services), CENSUS_REPORTING_ENABLED=false and ISOLATED_DEPLOYMENT=true (NetBox's switch for
# an installation with no Internet, which also stops the plugin catalogue's fetch), then
# recreates those two containers so they read it. The laptop kit's compose already sets both
# (lab/sdn-laptop/compose.yml).
#
# Measured 2026-12-30 ~17:1x UTC, read-only: netbox-docker 5.0.2 (NetBox v4.6), its compose
# folder named by the running containers' own label; its configuration.py reads both keys from
# the environment; neither is in env/netbox.env nor in either container's environment.
#
# The compose folder is found from the running netbox container's label
# (com.docker.compose.project.working_dir), never written here. env/netbox.env holds NetBox's
# secrets: the step appends two lines and never prints the file; its diff check prints only the
# lines it added.
#
# On the NMAS host, as the operator's own user (sudo asked for the copy):
#     bash <checkout>/scripts/host-steps/c2513-netbox-phone-homes-off.sh
# NetBox is away while its two containers are recreated (about a minute; bounded at 360 s,
# netbox-docker's own healthcheck start period of 300 s with room). On a failure after the write
# it puts the file back from the copy and recreates the two again. Undo by hand later (the step
# prints the copy's folder):
#     cat /var/backups/nmas/c2513-netbox-<stamp>/netbox.env > <compose folder>/env/netbox.env && (cd <compose folder> && docker compose up -d netbox netbox-worker)
. "$(dirname "$0")/lib.sh"

export NB NB_DIR ENVF BACKUP
NB=$(docker ps --filter label=com.docker.compose.service=netbox --format '{{.Names}}' | head -1)
NB_DIR=$(docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' \
    "$NB" 2>/dev/null)
ENVF="$NB_DIR/env/netbox.env"
BACKUP=/var/backups/nmas/c2513-netbox-$(date -u +%Y%m%dT%H%M%SZ)

# container SERVICE: the running container of compose service SERVICE in NetBox's project.
container() {
    docker ps --filter "label=com.docker.compose.project.working_dir=$NB_DIR" \
        --filter "label=com.docker.compose.service=$1" --format '{{.Names}}' | head -1
}
# healthy SERVICE: its container reports healthy within 360 s.
healthy() {
    local i c
    for i in $(seq 1 72); do
        c=$(container "$1")
        [ -n "$c" ] && [ "$(docker inspect -f '{{.State.Health.Status}}' "$c")" = healthy ] \
            && return 0
        sleep 5
    done
    return 1
}
# env_count SERVICE NAME=VALUE: how many times its container's environment holds exactly that
# (a count, never a value).
env_count() {
    docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$(container "$1")" \
        | grep -cxF "$2" || true
}
# The two lines the step appends.
added() {
    printf 'CENSUS_REPORTING_ENABLED=false\nISOLATED_DEPLOYMENT=true\n'
}
recreate() {
    (cd "$NB_DIR" && docker compose up -d netbox netbox-worker >/dev/null 2>&1)
}
undo() {
    sudo cat "$BACKUP/netbox.env" > "$ENVF" && recreate && healthy netbox \
        && echo "  undone: env/netbox.env back from the copy, netbox and netbox-worker recreated" \
        || echo "  the undo did NOT finish: $BACKUP holds the copy"
}
export -f container healthy env_count added recreate undo

plan "run as the operator's own user, not root" \
     "$NO_CHANGE_CHECK" \
     "NetBox's compose folder is found from its running container" \
     "docker compose answers" \
     "NetBox is healthy before" \
     "env/netbox.env names neither key yet" \
     "env/netbox.env is this user's to write" \
     "the copy is the file, byte for byte" \
     "env/netbox.env differs from the copy by the two lines alone" \
     "NetBox is healthy after its recreate" \
     "netbox's environment holds both" \
     "netbox-worker's environment holds both" \
     "NetBox's own settings read census off and isolated on" \
     "NetBox answers its login page"

not_root
outside_no_change_windows
check "NetBox's compose folder is found from its running container" rc0 "" \
    '[ -n "$NB" ] && [ -f "$ENVF" ]'
check "docker compose answers" rc0 "" 'docker compose version >/dev/null'
check "NetBox is healthy before" rc0 "" 'healthy netbox'
check "env/netbox.env names neither key yet" eq "0" \
    'grep -cE "^(CENSUS_REPORTING_ENABLED|ISOLATED_DEPLOYMENT)=" "$ENVF" || true'
check "env/netbox.env is this user's to write" rc0 "" '[ -w "$ENVF" ]'

step "copy env/netbox.env to $BACKUP" \
    'sudo mkdir -p "$BACKUP" && sudo cp -p "$ENVF" "$BACKUP/netbox.env" && sudo chmod 0600 "$BACKUP/netbox.env"'
check "the copy is the file, byte for byte" rc0 "" 'sudo cmp "$ENVF" "$BACKUP/netbox.env"'

ON_FAIL='undo'
ON_FAIL_WHAT="env/netbox.env back from the copy, and netbox and netbox-worker recreated"
step "append the two lines to env/netbox.env (same file, owner and mode)" \
    '[ -z "$(tail -c1 "$ENVF")" ] || echo >> "$ENVF"; added >> "$ENVF"'
check "env/netbox.env differs from the copy by the two lines alone" eq \
    "> CENSUS_REPORTING_ENABLED=false | > ISOLATED_DEPLOYMENT=true" \
    'sudo diff "$BACKUP/netbox.env" "$ENVF" | grep "^>" | paste -sd"|" | sed "s/|/ | /g"'
step "recreate netbox and netbox-worker" 'recreate'
check "NetBox is healthy after its recreate" rc0 "" 'healthy netbox'
check "netbox's environment holds both" eq "1 1" \
    'echo "$(env_count netbox CENSUS_REPORTING_ENABLED=false) $(env_count netbox ISOLATED_DEPLOYMENT=true)"'
check "netbox-worker's environment holds both" eq "1 1" \
    'echo "$(env_count netbox-worker CENSUS_REPORTING_ENABLED=false) $(env_count netbox-worker ISOLATED_DEPLOYMENT=true)"'
check "NetBox's own settings read census off and isolated on" eq "False True" \
    'docker exec "$(container netbox)" /opt/netbox/venv/bin/python /opt/netbox/netbox/manage.py shell -c "from django.conf import settings as s; print(s.CENSUS_REPORTING_ENABLED, s.ISOLATED_DEPLOYMENT)" 2>/dev/null | tail -1'
check "NetBox answers its login page" re '^(200|302)$' \
    'curl -s -o /dev/null -w "%{http_code}" -m 10 http://$(hostname -I | cut -d" " -f1):8000/login/'
echo "   the copy: $BACKUP"
summary
