---
lab6_change:
  id: CHG-20261211T162303Z
  candidate: "itsmlab.local/lab6-candidate:950c643637ba"
  stable: "ghcr.io/swasik/svcdesk-v2-seeded:2.0.0"
  strategy: canary
  change_type: normal
  risk: medium
  rollback_plan: "Switch Caddy weighted_round_robin back to 100 0 in one call while svcdesk-stable continues serving all traffic."
  started: 2026-12-11T16:23:03Z
  finished: 2026-12-11T16:24:25Z
  outcome: promoted
  reason: "all canary steps passed within availability and latency burn thresholds"
  actions:
    - {at: 2026-12-11T16:23:04Z, action: "start svcdesk-canary with candidate itsmlab.local/lab6-candidate:950c643637ba at weight 0", autonomy: closed-loop}
    - {at: 2026-12-11T16:23:04Z, action: "read canary target up status from Prometheus", autonomy: read-only}
    - {at: 2026-12-11T16:23:04Z, action: "set traffic weights to 90/10 for canary step 1", autonomy: closed-loop}
    - {at: 2026-12-11T16:23:09Z, action: "poll canary search count on step 1 (10%): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:23:14Z, action: "poll canary search count on step 1 (10%): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:23:19Z, action: "evaluate canary SLIs at 10%: req=36.016, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:23:24Z, action: "evaluate canary SLIs at 10%: req=56.01599999999999, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:23:29Z, action: "evaluate canary SLIs at 10%: req=76.016, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:23:34Z, action: "evaluate canary SLIs at 10%: req=96.01600000000002, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:23:39Z, action: "evaluate canary SLIs at 10%: req=120, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:23:39Z, action: "set traffic weights to 70/30 for canary step 2", autonomy: closed-loop}
    - {at: 2026-12-11T16:23:44Z, action: "evaluate canary SLIs at 30%: req=40, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:23:49Z, action: "evaluate canary SLIs at 30%: req=120, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:23:54Z, action: "evaluate canary SLIs at 30%: req=180.01800180018, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:23:59Z, action: "evaluate canary SLIs at 30%: req=240.0160010667378, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:24:04Z, action: "evaluate canary SLIs at 30%: req=300, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:24:04Z, action: "set traffic weights to 30/70 for canary step 3", autonomy: closed-loop}
    - {at: 2026-12-11T16:24:10Z, action: "evaluate canary SLIs at 70%: req=120, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:24:15Z, action: "evaluate canary SLIs at 70%: req=305.86117223444694, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:24:20Z, action: "evaluate canary SLIs at 70%: req=446.4446444644464, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:24:25Z, action: "evaluate canary SLIs at 70%: req=586.6391092739516, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:24:25Z, action: "promote candidate by setting traffic weights to 0/100 (stable/canary)", autonomy: closed-loop}
---
# Change record

## Why this change type

This release is classified as a **normal** change because it deploys a new candidate build (2.1.0) through a multi-step canary gate and each release attempt introduces fresh candidate behaviours; once a specific rollout pattern is proven across runs, it can be treated as a **standard** change, whereas an **emergency** change would skip normal gating only for a critical security or outage fix at the cost of higher blast-radius risk.

## Risk and what bounds it

While a candidate receives a small initial weight (e.g. 10%), bad candidates can return 5xx errors, add latency above 0.3s, or hang without failing /health. Even at ~40 req/s and 10% weight (~4 req/s), worst-case blast radius is bounded by `c + R * w * q * D`, early rollback on burn-rate breaches or missing canary samples after startup, and a script deadline of 165s (well under the 180s runner kill). The gate cannot see unmeasured side effects outside /kb/search metrics. Last decision detail: all canary steps passed within availability and latency burn thresholds.
