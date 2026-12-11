---
lab6_change:
  id: CHG-20261211T162125Z
  candidate: "itsmlab.local/lab6-candidate:b9b1d7a2ae84"
  stable: "ghcr.io/swasik/svcdesk-v2-seeded:2.0.0"
  strategy: canary
  change_type: normal
  risk: medium
  rollback_plan: "Switch Caddy weighted_round_robin back to 100 0 in one call while svcdesk-stable continues serving all traffic."
  started: 2026-12-11T16:21:25Z
  finished: 2026-12-11T16:22:07Z
  outcome: rolled-back
  reason: "step 1 (10%): missing or stalled canary search samples after 41s (possible hang)"
  actions:
    - {at: 2026-12-11T16:21:26Z, action: "start svcdesk-canary with candidate itsmlab.local/lab6-candidate:b9b1d7a2ae84 at weight 0", autonomy: closed-loop}
    - {at: 2026-12-11T16:21:26Z, action: "read canary target up status from Prometheus", autonomy: read-only}
    - {at: 2026-12-11T16:21:26Z, action: "set traffic weights to 90/10 for canary step 1", autonomy: closed-loop}
    - {at: 2026-12-11T16:21:31Z, action: "poll canary search count on step 1 (10%): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:21:36Z, action: "poll canary search count on step 1 (10%): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:21:41Z, action: "evaluate canary SLIs at 10%: req=37.972, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:21:46Z, action: "evaluate canary SLIs at 10%: req=28.988398839883985, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:21:52Z, action: "evaluate canary SLIs at 10%: req=25.9936880472952, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:21:57Z, action: "evaluate canary SLIs at 10%: req=25.49414970748537, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:22:02Z, action: "evaluate canary SLIs at 10%: req=24.000960038401537, err_share=0, slow_share=0", autonomy: read-only}
    - {at: 2026-12-11T16:22:07Z, action: "poll canary search count on step 1 (10%): no data yet", autonomy: read-only}
    - {at: 2026-12-11T16:22:07Z, action: "roll back traffic weights to 100/0 (stable/canary)", autonomy: closed-loop}
---
# Change record

## Why this change type

This release is classified as a **normal** change because it deploys a new candidate build (2.1.0) through a multi-step canary gate and each release attempt introduces fresh candidate behaviours; once a specific rollout pattern is proven across runs, it can be treated as a **standard** change, whereas an **emergency** change would skip normal gating only for a critical security or outage fix at the cost of higher blast-radius risk.

## Risk and what bounds it

While a candidate receives a small initial weight (e.g. 10%), bad candidates can return 5xx errors, add latency above 0.3s, or hang without failing /health. Even at ~40 req/s and 10% weight (~4 req/s), worst-case blast radius is bounded by `c + R * w * q * D`, early rollback on burn-rate breaches or missing canary samples after startup, and a script deadline of 165s (well under the 180s runner kill). The gate cannot see unmeasured side effects outside /kb/search metrics. Last decision detail: step 1 (10%): missing or stalled canary search samples after 41s (possible hang).
