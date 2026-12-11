---
lab6_change:
  id: CHG-20261211T163122Z
  candidate: "itsmlab.local/lab6-candidate:0c0db3e7a8b2"
  stable: "ghcr.io/swasik/svcdesk-v2-seeded:2.0.0"
  strategy: canary
  change_type: normal
  risk: medium
  rollback_plan: "Switch Caddy weighted_round_robin back to 100 0 0 in one call while svcdesk-stable serves all traffic."
  started: 2026-12-11T16:31:22Z
  finished: 2026-12-11T16:32:39Z
  outcome: promoted
  reason: "shadow and all canary steps passed within availability and latency burn thresholds"
  actions:
    - {at: 2026-12-11T16:31:23Z, action: "start svcdesk-canary with candidate itsmlab.local/lab6-candidate:0c0db3e7a8b2 at weight 0", autonomy: closed-loop}
    - {at: 2026-12-11T16:31:23Z, action: "read canary target up status from Prometheus", autonomy: read-only}
    - {at: 2026-12-11T16:31:23Z, action: "enable shadow mirroring via nginx (weights 0/0/100)", autonomy: closed-loop}
    - {at: 2026-12-11T16:31:28Z, action: "poll canary search count on shadow(nginx): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:31:33Z, action: "poll canary search count on shadow(nginx): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:31:38Z, action: "evaluate canary SLIs on shadow(nginx): req=468.88379999999995, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:31:38Z, action: "set traffic weights to 90/10/0 for canary step 1", autonomy: closed-loop}
    - {at: 2026-12-11T16:31:43Z, action: "evaluate canary SLIs on step 1 (10%): req=400, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:31:48Z, action: "evaluate canary SLIs on step 1 (10%): req=176, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:31:53Z, action: "evaluate canary SLIs on step 1 (10%): req=162, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:31:58Z, action: "evaluate canary SLIs on step 1 (10%): req=170.66666666666666, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:03Z, action: "evaluate canary SLIs on step 1 (10%): req=185, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:03Z, action: "set traffic weights to 70/30/0 for canary step 2", autonomy: closed-loop}
    - {at: 2026-12-11T16:32:09Z, action: "evaluate canary SLIs on step 2 (30%): req=40, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:14Z, action: "evaluate canary SLIs on step 2 (30%): req=110.02200440088016, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:19Z, action: "evaluate canary SLIs on step 2 (30%): req=170.68942525670087, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:24Z, action: "evaluate canary SLIs on step 2 (30%): req=231.02310231023108, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:24Z, action: "set traffic weights to 30/70/0 for canary step 3", autonomy: closed-loop}
    - {at: 2026-12-11T16:32:29Z, action: "evaluate canary SLIs on step 3 (70%): req=199.99999999999994, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:34Z, action: "evaluate canary SLIs on step 3 (70%): req=279.99999999999994, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:39Z, action: "evaluate canary SLIs on step 3 (70%): req=418.49999999999994, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:32:39Z, action: "promote candidate by setting traffic weights to 0/100/0 (stable/canary/shadow)", autonomy: closed-loop}
---
# Change record

## Why this change type

This release is classified as a **normal** change because it deploys a new candidate build (2.1.0) through shadow mirroring and a gated canary rollout with fresh candidate behaviours per run; it can move to **standard** once repeated runs confirm consistent outcomes, whereas **emergency** is reserved for urgent mitigations accepting higher risk.

## Risk and what bounds it

Bad candidates can return 5xx errors, slow down requests above 0.3s, or hang silently after startup. Shadow mirroring (nginx) and small initial canary weights bound blast radius well below 150 failed requests via `c + R * w * q * D`, threshold checks, stall detection, and the 165s deadline. Last decision detail: shadow and all canary steps passed within availability and latency burn thresholds.
