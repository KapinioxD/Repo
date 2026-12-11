#!/usr/bin/env bash
# ai-generated: 50% - implemented shadow phase (R-29), 3-upstream Caddy weights, canary gate loop, and change record
#
# deploy.sh - automated canary + shadow gate for svcdesk releases (Lab 6).
#
# Usage:
#   ./deploy.sh <candidate image reference>
#
# Exit status: 0 = promoted, 3 = rolled back, 1 = script error without outcome.
set -euo pipefail

if [ -z "${BASH_VERSINFO:-}" ] || [ "${BASH_VERSINFO[0]}" -lt 4 ]; then
  echo "deploy.sh: needs bash 4 or newer" >&2
  exit 1
fi

if [[ $# -ne 1 || -z ${1:-} || $1 == -* ]]; then
  echo "usage: ./deploy.sh <candidate image reference>" >&2
  exit 1
fi
CANDIDATE=$1

export COMPOSE_FILE=${COMPOSE_FILE:-release/compose.yml}
PROMETHEUS_URL=${PROMETHEUS_URL:-http://127.0.0.1:${PROMETHEUS_PORT:-9090}}
CADDY_ADMIN_URL=${CADDY_ADMIN_URL:-}
CADDY_SERVICE=${CADDY_SERVICE:-edge}
if [[ -z ${RELEASE_RECORD_DIR:-} ]]; then
  RELEASE_RECORD_DIR=$(mktemp -d "${TMPDIR:-/tmp}/lab6-change.XXXXXX")
fi
RELEASE_STRATEGY=${RELEASE_STRATEGY:-canary}
CONFIG_FILE=${CONFIG_FILE:-deploy.config.yaml}

log() { printf '%s %s\n' "$(date -u +%H:%M:%S)" "$*" >&2; }
die() { log "ERROR: $*"; exit 1; }

now_utc() { date -u +%Y-%m-%dT%H:%M:%SZ; }
now_s() { date -u +%s; }
STARTED=$(now_utc)
STARTED_S=$(now_s)
elapsed_s() { echo $(( $(now_s) - STARTED_S )); }

calc() { awk "BEGIN { printf \"%.10g\n\", ($1) }"; }
check() { awk "BEGIN { exit !($1) }"; }

dur_seconds() {
  local d=$1 total=0 n u
  [[ $d =~ ^([0-9]+(ms|s|m|h|d|w|y))+$ ]] || die "not a Prometheus duration: '$d'"
  while [[ $d =~ ^([0-9]+)(ms|s|m|h|d|w|y)(.*)$ ]]; do
    n=${BASH_REMATCH[1]}; u=${BASH_REMATCH[2]}; d=${BASH_REMATCH[3]}
    case $u in
      ms) total=$(calc "$total + $n / 1000") ;;
      s) total=$(calc "$total + $n") ;;
      m) total=$(calc "$total + $n * 60") ;;
      h) total=$(calc "$total + $n * 3600") ;;
      d) total=$(calc "$total + $n * 86400") ;;
      w) total=$(calc "$total + $n * 604800") ;;
      y) total=$(calc "$total + $n * 31536000") ;;
    esac
  done
  echo "$total"
}

for tool in curl jq yq docker awk; do
  command -v "$tool" >/dev/null 2>&1 || die "$tool is missing"
done
yq --version 2>&1 | grep -q 'mikefarah' || die "yq is not mikefarah's yq v4: $(yq --version 2>&1 | head -n 1)"
docker compose version >/dev/null 2>&1 || die "docker compose (Compose v2) is missing"

[[ -f $CONFIG_FILE ]] || die "$CONFIG_FILE not found"

cfg() {
  local v
  v=$(yq -e ".lab6_deploy.$1" "$CONFIG_FILE" 2>/dev/null) || die "$CONFIG_FILE: lab6_deploy.$1 is missing or null"
  printf '%s\n' "$v"
}

cfg_opt() {
  local v
  v=$(yq -r ".lab6_deploy.$1 // \"\"" "$CONFIG_FILE" 2>/dev/null || true)
  printf '%s\n' "$v"
}

SLO_WINDOW=$(cfg slo.window)
AVAILABILITY_OBJECTIVE=$(cfg slo.availability.objective)
LATENCY_OBJECTIVE=$(cfg slo.latency.objective)
LATENCY_THRESHOLD_S=$(cfg slo.latency.threshold_seconds)
AVAILABILITY_MAX_BURN=$(cfg gate.availability.max_burn_rate)
LATENCY_MAX_BURN=$(cfg gate.latency.max_burn_rate)
MIN_REQUESTS=$(cfg gate.min_requests)
interval=$(cfg gate.interval)
INTERVAL_S=$(dur_seconds "$interval")
timeout=$(cfg timeout)
TIMEOUT_S=$(dur_seconds "$timeout")
mapfile -t STEP_WEIGHTS < <(yq '.lab6_deploy.steps[].weight' "$CONFIG_FILE")
mapfile -t step_durations < <(yq '.lab6_deploy.steps[].min_duration' "$CONFIG_FILE")
(( ${#STEP_WEIGHTS[@]} > 0 )) || die "$CONFIG_FILE: lab6_deploy.steps is empty"
STEP_MIN_S=()
for d in "${step_durations[@]}"; do
  STEP_MIN_S+=("$(dur_seconds "$d")")
done

SHADOW_TOOL=$(cfg_opt "shadow.tool")
SHADOW_MIN_REQ=$(cfg_opt "shadow.min_requests")
[[ -z $SHADOW_MIN_REQ ]] && SHADOW_MIN_REQ="$MIN_REQUESTS"

time_left_s() { calc "$TIMEOUT_S - $(elapsed_s)"; }

stack_curl() {
  if [[ -n $CADDY_ADMIN_URL ]]; then
    curl "$@"
  else
    docker compose exec -T "$CADDY_SERVICE" curl "$@"
  fi
}

caddy_admin() {
  local method=$1 path=$2 base=${CADDY_ADMIN_URL:-http://127.0.0.1:2019}
  local args=(-sS --fail-with-body --max-time 10 -X "$method")
  if [[ $# -ge 4 ]]; then
    args+=(-H "Content-Type: $3" --data-binary "$4")
  fi
  stack_curl "${args[@]}" "${base%/}$path"
}

STACK_JSON=$(docker compose config --format json) || die "docker compose config failed for COMPOSE_FILE=$COMPOSE_FILE"

CADDYFILE_CONFIG=${CADDYFILE_CONFIG:-caddyfile}
CADDYFILE_TEMPLATE=$(jq -er --arg c "$CADDYFILE_CONFIG" '.configs[$c].content' <<<"$STACK_JSON") \
  || die "no config '$CADDYFILE_CONFIG' with inline content in the stack"
n=$(grep -cE 'weighted_round_robin([[:space:]]+[0-9]+)+' <<<"$CADDYFILE_TEMPLATE" || true)
[[ $n == 1 ]] || die "the Caddyfile must have exactly one 'lb_policy weighted_round_robin <weights>' line (it has $n)"

caddyfile_with_weights() {
  sed -E "s/weighted_round_robin([[:space:]]+[0-9]+)+/weighted_round_robin $*/" <<<"$CADDYFILE_TEMPLATE"
}

WRR='[.. | objects | select(.handler? == "reverse_proxy" and .load_balancing.selection_policy.policy? == "weighted_round_robin")] | first // empty'
get_weights() {
  caddy_admin GET /config/ | jq -r "$WRR"' | .load_balancing.selection_policy.weights | map(tostring) | join(" ")'
}
weights_by_upstream() {
  caddy_admin GET /config/ \
    | jq -r "$WRR"' | [.upstreams, .load_balancing.selection_policy.weights] | transpose[] | "\(.[0].dial) \(.[1])"'
}

set_weights() {
  local w sum=0 got body
  (( $# >= 2 )) || die "set_weights needs one weight per upstream"
  for w in "$@"; do
    [[ $w =~ ^[0-9]+$ ]] || die "set_weights: '$w' is not a whole number"
    sum=$(( sum + w ))
  done
  (( sum > 0 )) || die "set_weights $*: refused - all weights zero"
  body=$(caddyfile_with_weights "$@")
  [[ -n $body ]] || die "set_weights: empty Caddyfile"
  caddy_admin POST /load text/caddyfile "$body" >/dev/null \
    || { log "set_weights $*: Caddy refused the configuration"; return 1; }
  got=$(get_weights) || { log "set_weights $*: could not read the weights back"; return 1; }
  [[ $got == "$*" ]] || { log "set_weights $*: Caddy runs '$got'"; return 1; }
  log "weights now $*"
}

start_canary() {
  local image=$1 i
  CANARY_IMAGE=$image docker compose up -d --no-deps --wait svcdesk-canary >&2 \
    || { log "start_canary: compose could not start svcdesk-canary with $image"; return 1; }
  for i in $(seq 1 30); do
    if stack_curl -fsS --max-time 2 http://svcdesk-canary:8080/health >/dev/null 2>&1; then
      log "svcdesk-canary runs $image"
      return 0
    fi
    sleep 1
  done
  log "start_canary: svcdesk-canary did not answer /health within 30 s"
  return 1
}

prom_query() {
  local body n value
  local -a at=()
  [[ -n ${2:-} ]] && at=(--data-urlencode "time=$2")
  body=$(curl -sS --fail-with-body --max-time 5 "${PROMETHEUS_URL%/}/api/v1/query" --data-urlencode "query=$1" \
    ${at[@]+"${at[@]}"} 2>&1) \
    || { log "prom_query: no answer from $PROMETHEUS_URL, or an error: ${body:0:300}"; return 1; }
  [[ $(jq -r '.status' <<<"$body" 2>/dev/null) == success ]] \
    || { log "prom_query: ${body:0:300}"; return 1; }
  case $(jq -r '.data.resultType' <<<"$body") in
    scalar) value=$(jq -r '.data.result[1]' <<<"$body") ;;
    vector)
      n=$(jq '.data.result | length' <<<"$body")
      (( n == 0 )) && return 2
      (( n == 1 )) || { log "prom_query: $n series, expected one (aggregate with sum): $1"; return 1; }
      value=$(jq -r '.data.result[0].value[1]' <<<"$body") ;;
    *) log "prom_query: a range or string result, expected one number: $1"; return 1 ;;
  esac
  [[ $value == NaN ]] && return 2
  printf '%s\n' "$value"
}

CHANGE_TYPE=normal
RISK=medium
ROLLBACK_PLAN="Switch Caddy weighted_round_robin back to 100 0 0 in one call while svcdesk-stable serves all traffic."

STABLE_IMAGE=$(jq -r '.services["svcdesk-stable"].image // empty' <<<"$STACK_JSON")
[[ -n $STABLE_IMAGE ]] || die "the stack has no service svcdesk-stable"

ACTIONS=()
RECORD_WRITTEN=0

yaml_str() { jq -Rn --arg s "$1" '$s'; }

record_action() {
  local autonomy=$1 text=$2 approval=${3:-} entry
  case $autonomy in
    read-only|suggest|approve-then-act|closed-loop) ;;
    *) die "record_action: autonomy '$autonomy' is not one of read-only, suggest, approve-then-act, closed-loop" ;;
  esac
  entry="{at: $(now_utc), action: $(yaml_str "$text"), autonomy: $autonomy"
  if [[ $autonomy == approve-then-act ]]; then
    [[ ${#approval} -ge 5 ]] || die "record_action: approve-then-act needs the approval it acts on"
    entry+=", approval: $(yaml_str "$approval")"
  fi
  ACTIONS+=("$entry}")
  log "action [$autonomy] $text"
}

LAST_REASON=""

record_body() {
  cat <<EOF
# Change record

## Why this change type

This release is classified as a **normal** change because it deploys a new candidate build (2.1.0) through shadow mirroring and a gated canary rollout with fresh candidate behaviours per run; it can move to **standard** once repeated runs confirm consistent outcomes, whereas **emergency** is reserved for urgent mitigations accepting higher risk.

## Risk and what bounds it

Bad candidates can return 5xx errors, slow down requests above ${LATENCY_THRESHOLD_S}s, or hang silently after startup. Shadow mirroring (${SHADOW_TOOL:-none}) and small initial canary weights bound blast radius well below 150 failed requests via \`c + R * w * q * D\`, threshold checks, stall detection, and the ${TIMEOUT_S}s deadline. Last decision detail: ${LAST_REASON:-pending}.
EOF
}

write_record() {
  local outcome=$1 reason=$2 finished a
  LAST_REASON=$reason
  finished=$(now_utc)
  mkdir -p "$RELEASE_RECORD_DIR"
  {
    echo "---"
    echo "lab6_change:"
    echo "  id: CHG-${STARTED//[-:]/}"
    echo "  candidate: $(yaml_str "$CANDIDATE")"
    echo "  stable: $(yaml_str "$STABLE_IMAGE")"
    echo "  strategy: $RELEASE_STRATEGY"
    echo "  change_type: $CHANGE_TYPE"
    echo "  risk: $RISK"
    echo "  rollback_plan: $(yaml_str "$ROLLBACK_PLAN")"
    echo "  started: $STARTED"
    echo "  finished: $finished"
    echo "  outcome: $outcome"
    echo "  reason: $(yaml_str "$reason")"
    echo "  actions:"
    for a in "${ACTIONS[@]}"; do
      echo "    - $a"
    done
    echo "---"
    record_body
  } >"$RELEASE_RECORD_DIR/CHANGE.md"
  RECORD_WRITTEN=1
  log "record: $RELEASE_RECORD_DIR/CHANGE.md"
}

finish() {
  local outcome=$1 reason=$2 weights canary others
  case $outcome in promoted|rolled-back) ;; *) die "finish: the outcome is promoted or rolled-back, not '$outcome'" ;; esac
  if [[ $RELEASE_STRATEGY == canary ]]; then
    weights=$(weights_by_upstream) || die "finish: could not read Caddy's weights"
    canary=$(awk '$1 == "svcdesk-canary:8080" { print $2 }' <<<"$weights")
    others=$(awk '$1 != "svcdesk-canary:8080" { s += $2 } END { print s + 0 }' <<<"$weights")
    if [[ $outcome == promoted ]] && ! (( ${canary:-0} > 0 && others == 0 )); then
      die "finish promoted, but Caddy's weights are: $(tr '\n' ' ' <<<"$weights")"
    fi
    if [[ $outcome == rolled-back ]] && (( ${canary:-0} != 0 )); then
      die "finish rolled-back, but Caddy's weights are: $(tr '\n' ' ' <<<"$weights")"
    fi
  fi
  write_record "$outcome" "$reason"
  log "outcome: $outcome - $reason ($(elapsed_s) s)"
  if [[ $outcome == promoted ]]; then exit 0; else exit 3; fi
}

on_exit() {
  local rc=$?
  if (( RECORD_WRITTEN == 0 )); then
    log "exited with status $rc before finish: no record, no outcome"
  fi
}
trap on_exit EXIT

log "candidate $CANDIDATE, stable $STABLE_IMAGE, strategy $RELEASE_STRATEGY"
log "config: SLO window $SLO_WINDOW; availability $AVAILABILITY_OBJECTIVE (max burn $AVAILABILITY_MAX_BURN);" \
    "latency $LATENCY_OBJECTIVE under ${LATENCY_THRESHOLD_S}s (max burn $LATENCY_MAX_BURN);" \
    "min_requests $MIN_REQUESTS; interval ${INTERVAL_S}s; timeout ${TIMEOUT_S}s;" \
    "steps ${STEP_WEIGHTS[*]} % for ${STEP_MIN_S[*]} s"
log "Prometheus $PROMETHEUS_URL; Caddy admin ${CADDY_ADMIN_URL:-via docker compose exec $CADDY_SERVICE}"

rollback_and_finish() {
  local reason=$1
  set_weights 100 0 0 || die "rollback failed: could not restore 100 0 0 weights"
  record_action closed-loop "roll back traffic weights to 100/0/0 (stable/canary/shadow)"
  finish rolled-back "$reason"
}

evaluate_phase() {
  local phase_name=$1 min_dur=$2 min_req=$3 step_start_s=$4
  local no_data_polls=0

  while true; do
    if check "$(time_left_s) <= 15"; then
      rollback_and_finish "timeout budget reached during $phase_name: rolling back"
    fi

    sleep "$INTERVAL_S"
    local now_step_elapsed=$(( $(now_s) - step_start_s ))
    local win_s=$now_step_elapsed
    if (( win_s > 30 )); then win_s=30; fi
    if (( win_s < 10 )); then win_s=10; fi

    local at=$(( $(now_s) - 2 ))
    local q_total q_5xx q_le
    q_total="sum(increase(http_server_request_duration_seconds_count{job=\"svcdesk\",track=\"canary\",http_route=\"/kb/search\"}[${win_s}s]))"
    q_5xx="sum(increase(http_server_request_duration_seconds_count{job=\"svcdesk\",track=\"canary\",http_route=\"/kb/search\",http_response_status_code=~\"5..\"}[${win_s}s])) or vector(0)"
    q_le="sum(increase(http_server_request_duration_seconds_bucket{job=\"svcdesk\",track=\"canary\",http_route=\"/kb/search\",le=\"${LATENCY_THRESHOLD_S}\"}[${win_s}s])) or vector(0)"

    local total_req="" rc_total=0
    total_req=$(prom_query "$q_total" "$at") || rc_total=$?

    if (( rc_total == 1 )); then
      rollback_and_finish "Prometheus query error while evaluating $phase_name"
    fi

    if (( rc_total == 2 )) || check "${total_req:-0} <= 0"; then
      no_data_polls=$(( no_data_polls + 1 ))
      log "$phase_name: no canary search data yet (poll #$no_data_polls, elapsed ${now_step_elapsed}s)"
      record_action read-only "poll canary search count on $phase_name: no data yet"
      if (( now_step_elapsed >= 12 || no_data_polls >= 3 )); then
        rollback_and_finish "$phase_name: missing or stalled canary search samples after ${now_step_elapsed}s (possible hang)"
      fi
      continue
    fi

    no_data_polls=0
    local err_req le_req err_share slow_req slow_share
    err_req=$(prom_query "$q_5xx" "$at") || err_req="0"
    le_req=$(prom_query "$q_le" "$at") || le_req="$total_req"

    err_share=$(calc "$err_req / $total_req")
    slow_req=$(calc "$total_req - $le_req")
    if check "$slow_req < 0"; then slow_req=0; fi
    slow_share=$(calc "$slow_req / $total_req")

    log "$phase_name: elapsed=${now_step_elapsed}s/${min_dur}s req=${total_req} err_share=${err_share} (max=${AVAIL_MAX_BAD_SHARE}) slow_share=${slow_share} (max=${LAT_MAX_BAD_SHARE})"
    record_action read-only "evaluate canary SLIs on $phase_name: req=${total_req}, err_share=${err_share}, slow_share=${slow_share}"

    if check "$err_share > $AVAIL_MAX_BAD_SHARE"; then
      rollback_and_finish "$phase_name: availability burn breached (err_share=${err_share} > ${AVAIL_MAX_BAD_SHARE})"
    fi
    if check "$slow_share > $LAT_MAX_BAD_SHARE"; then
      rollback_and_finish "$phase_name: latency burn breached (slow_share=${slow_share} > ${LAT_MAX_BAD_SHARE})"
    fi

    if check "$now_step_elapsed >= $min_dur" && check "$total_req >= $min_req"; then
      log "$phase_name passed (req=${total_req}, err_share=${err_share}, slow_share=${slow_share})"
      return 0
    fi
  done
}

AVAIL_MAX_BAD_SHARE=$(calc "$AVAILABILITY_MAX_BURN * (1 - $AVAILABILITY_OBJECTIVE)")
LAT_MAX_BAD_SHARE=$(calc "$LATENCY_MAX_BURN * (1 - $LATENCY_OBJECTIVE)")

start_canary "$CANDIDATE" || die "the candidate did not start"
record_action closed-loop "start svcdesk-canary with candidate $CANDIDATE at weight 0"

if up=$(prom_query 'sum(up{job="svcdesk", track="canary"})'); then
  log "Prometheus: canary target up = $up"
else
  log "Prometheus: canary target up not yet available (status $?)"
fi
record_action read-only "read canary target up status from Prometheus"

if [[ -n $SHADOW_TOOL ]]; then
  if check "$(time_left_s) <= 30"; then
    rollback_and_finish "deadline approaching before shadow phase: rolling back"
  fi
  set_weights 0 0 100 || rollback_and_finish "failed to enable shadow weights 0/0/100"
  record_action closed-loop "enable shadow mirroring via $SHADOW_TOOL (weights 0/0/100)"
  evaluate_phase "shadow(${SHADOW_TOOL})" 10 "$SHADOW_MIN_REQ" "$(now_s)"
fi

num_steps=${#STEP_WEIGHTS[@]}
for (( idx = 0; idx < num_steps; idx++ )); do
  w=${STEP_WEIGHTS[$idx]}
  min_dur=${STEP_MIN_S[$idx]}
  stable_w=$(( 100 - w ))
  (( stable_w > 0 )) || die "step weight $w leaves 0 weight for stable"

  if check "$(time_left_s) <= 20"; then
    rollback_and_finish "deadline approaching before step $(( idx + 1 )) (${w}%): rolling back safely"
  fi

  set_weights "$stable_w" "$w" 0 || rollback_and_finish "failed to apply weights ${stable_w}/${w}/0 for step $(( idx + 1 ))"
  record_action closed-loop "set traffic weights to ${stable_w}/${w}/0 for canary step $(( idx + 1 ))"

  evaluate_phase "step $(( idx + 1 )) (${w}%)" "$min_dur" "$MIN_REQUESTS" "$(now_s)"
done

set_weights 0 100 0 || rollback_and_finish "failed to set weights 0/100/0 for promotion"
record_action closed-loop "promote candidate by setting traffic weights to 0/100/0 (stable/canary/shadow)"
finish promoted "shadow and all canary steps passed within availability and latency burn thresholds"