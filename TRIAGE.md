---
lab5_triage:
  image: ghcr.io/kapinioxd/repo@sha256:ea2b5081b20a297cd1697173a65cd1e90906ea11429271e10d3a1046fc74319e
  sarif_receipt: 467
---
ai-generated: 100% - created with assistance for Lab 5 triage documentation

# Security Triage & Bake-off

## Image & Vulnerability Triage

| Tool | Rule | Decision | Reason |
| --- | --- | --- | --- |
| trivy | CVE-2026-124851 | fix | Upgraded base system packages via apt-get upgrade in Dockerfile to pull the patched Debian package version. |
| trivy | CVE-2026-114613 | fix | Upgraded msgpack in Dockerfile to a version newer than 1.2.3 containing the security fix. |
| trivy | GHSA-6v7p-g79w-8964 | fix | Upgraded msgpack in Dockerfile to resolve unpacker reuse issue after patching. |
| trivy | CVE-2025-47273 | fix | Upgraded setuptools in Dockerfile to version 78.1.1 or higher to close path traversal issue. |
| trivy | CVE-2026-97687 | fix | Upgraded urllib3 in Dockerfile to version 2.8.0 or higher to close HTTPS proxy TLS override issue. |
| trivy | CVE-2026-97689 | fix | Upgraded urllib3 in Dockerfile to version 2.8.0 or higher to close chunk parser memory allocation issue. |
| semgrep | dockerfile.security.missing-user.missing-user | accept | Triaged finding outside lab5-canary from SARIF receipt #467. |
| semgrep | python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected | accept | Triaged finding outside lab5-canary from SARIF receipt #467. |

## Bake-off

Evaluation of the five canary SARIF bundles ('gitleaks', 'grype', 'osv-scanner', 'semgrep', 'trivy') against the 11 labeled defects in 'lab5-canary' produced 67 raw SARIF findings and matched 9 defects ('A01', 'A02', 'A10', 'A14', 'C02', 'C06', 'C07', 'D06', 'D07'), leaving 'A12' (broken object/access control in 'ticket_access.py') and 'A16' (SSRF in 'webhook_relay.py') undetected ('TP=9', 'FP=2', 'FN=2', 'precision=0.8182', 'recall=0.8182', 'F1=0.8182'). 'semgrep' had the highest recall on code and secret defects ('7/11' defects matched, 'F1=0.7000', with 2 unmatched findings), 'trivy' covered both secrets and dependency defects ('4/11' matched, 'precision=1.0000', 'F1=0.5333'), 'gitleaks' caught all 3 hardcoded secret defects ('C02', 'C06', 'C07', 'precision=1.0000', 'recall=0.2727'), while 'grype' and 'osv-scanner' each identified the 2 dependency defects ('D06', 'D07', 'precision=1.0000', 'recall=0.1818'). Combining static application analysis, secret scanning, and dependency scanning is necessary because no single tool covered every defect category in the canary set.