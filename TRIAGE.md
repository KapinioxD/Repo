---
image: ghcr.io/kapinioxd/repo@sha256:ea2b5081b20a297cd1697173a65cd1e90906ea11429271e10d3a1046fc74319e
---
ai-generated: 100% - created with assistance for Lab 5 triage documentation

# Security Triage & Bake-off

## Image & Vulnerability Triage

| ID | Package / Target | Decision | Justification |
| --- | --- | --- | --- |
| CVE-2026-124851 | libzstd1 (debian 13.8) | fix | Upgraded base system packages via apt-get upgrade in Dockerfile to pull the patched Debian package version. |
| CVE-2026-114613 | msgpack (python-pkg) | fix | Upgraded msgpack in Dockerfile to a version newer than 1.2.3 containing the security fix. |
| GHSA-6v7p-g79w-8964 | msgpack (python-pkg) | fix | Upgraded msgpack in Dockerfile to resolve unpacker reuse issue after patching. |
| CVE-2025-47273 | setuptools (python-pkg) | fix | Upgraded setuptools in Dockerfile to version 78.1.1 or higher to close path traversal issue. |
| CVE-2026-97687 | urllib3 (python-pkg) | fix | Upgraded urllib3 in Dockerfile to version 2.8.0 or higher to close HTTPS proxy TLS override issue. |
| CVE-2026-97689 | urllib3 (python-pkg) | fix | Upgraded urllib3 in Dockerfile to version 2.8.0 or higher to close chunk parser memory allocation issue. |

## Bake-off

Pending completion of the `lab5/canary` run, SARIF bundle download, receipt submission, label retrieval, and `bakeoff.py` execution. Once `bakeoff.json` is generated, this section will be updated with a detailed comparison of scanner findings, precision, recall, and false positives across tools.