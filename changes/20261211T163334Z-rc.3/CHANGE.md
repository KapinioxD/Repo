---
lab6_change:
  id: CHG-20261211T163334Z
  candidate: "itsmlab.local/lab6-candidate:a2892715fad3"
  stable: "ghcr.io/swasik/svcdesk-v2-seeded:2.0.0"
  strategy: canary
  change_type: normal
  risk: medium
  rollback_plan: "Switch Caddy weighted_round_robin back to 100 0 0 in one call while svcdesk-stable serves all traffic."
  started: 2026-12-11T16:33:34Z
  finished: 2026-12-11T16:33:50Z
  outcome: rolled-back
  reason: "shadow(nginx): latency burn breached (slow_share=0.567164179 > 0.1)"
  actions:
    - {at: 2026-12-11T16:33:35Z, action: "start svcdesk-canary with candidate itsmlab.local/lab6-candidate:a2892715fad3 at weight 0", autonomy: closed-loop}
    - {at: 2026-12-11T16:33:35Z, action: "read canary target up status from Prometheus", autonomy: read-only}
    - {at: 2026-12-11T16:33:35Z, action: "enable shadow mirroring via nginx (weights 0/0/100)", autonomy: closed-loop}
    - {at: 2026-12-11T16:33:40Z, action: "poll canary search count on shadow(nginx): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:33:45Z, action: "poll canary search count on shadow(nginx): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:33:50Z, action: "evaluate canary SLIs on shadow(nginx): req=476.5904723779023, err_share=0, slow_share=0.567164179", autonomy: read-only}
    - {at: 2026-12-11T16:33:50Z, action: "roll back traffic weights to 100/0/0 (stable/canary/shadow)", autonomy: closed-loop}
---
# Change record

## Why this change type

This release is classified as a **normal** change because it deploys a new candidate build (2.1.0) through shadow mirroring and a gated canary rollout with fresh candidate behaviours per run; it can move to **standard** once repeated runs confirm consistent outcomes, whereas **emergency** is reserved for urgent mitigations accepting higher risk.

## Risk and what bounds it

Bad candidates can return 5xx errors, slow down requests above 0.3s, or hang silently after startup. Shadow mirroring (nginx) and small initial canary weights bound blast radius well below 150 failed requests via `c + R * w * q * D`, threshold checks, stall detection, and the 165s deadline. Last decision detail: shadow(nginx): latency burn breached (slow_share=0.567164179 > 0.1).
