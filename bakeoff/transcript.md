# AI Review of lab5-canary

Model: gemini-2.5-pro

```json
{
  "model": "gemini-2.5-pro",
  "findings": [
    {
      "file": "lab5-canary/app/agent_accounts.py",
      "start_line": 7,
      "end_line": 7,
      "class": "weak-crypto",
      "cwe": "CWE-916",
      "rule": "weak-hash",
      "message": "Weak hash used for account passwords"
    },
    {
      "file": "lab5-canary/app/attachment_export.py",
      "start_line": 11,
      "end_line": 11,
      "class": "injection",
      "cwe": "CWE-78",
      "rule": "cmd-injection",
      "message": "Command injection in attachment export"
    },
    {
      "file": "lab5-canary/app/session_store.py",
      "start_line": 15,
      "end_line": 15,
      "class": "deserialization",
      "cwe": "CWE-502",
      "rule": "unsafe-deser",
      "message": "Unsafe deserialization in session store"
    },
    {
      "file": "lab5-canary/app/ticket_access.py",
      "start_line": 12,
      "end_line": 17,
      "class": "access-control",
      "cwe": "CWE-639",
      "rule": "idor",
      "message": "Missing authorization check on ticket access"
    },
    {
      "file": "lab5-canary/app/ticket_search.py",
      "start_line": 8,
      "end_line": 10,
      "class": "injection",
      "cwe": "CWE-89",
      "rule": "sql-injection",
      "message": "SQL query constructed with untrusted search input"
    },
    {
      "file": "lab5-canary/app/webhook_relay.py",
      "start_line": 7,
      "end_line": 7,
      "class": "ssrf",
      "cwe": "CWE-918",
      "rule": "ssrf",
      "message": "Unvalidated target URL in webhook relay"
    },
    {
      "file": "lab5-canary/config/cmdb_token.py",
      "start_line": 3,
      "end_line": 3,
      "class": "secret",
      "cwe": "CWE-798",
      "rule": "hardcoded-secret",
      "message": "Hardcoded CMDB token in config"
    },
    {
      "file": "lab5-canary/config/search.py",
      "start_line": 3,
      "end_line": 3,
      "class": "secret",
      "cwe": "CWE-798",
      "rule": "hardcoded-secret",
      "message": "Hardcoded search API key in config"
    },
    {
      "file": "lab5-canary/config/signing_key.py",
      "start_line": 2,
      "end_line": 11,
      "class": "secret",
      "cwe": "CWE-321",
      "rule": "hardcoded-key",
      "message": "Hardcoded signing key in config"
    },
    {
      "file": "lab5-canary/requirements.txt",
      "start_line": 1,
      "end_line": 1,
      "class": "vulnerable-dependency",
      "cwe": "CWE-1395",
      "rule": "vuln-dep",
      "message": "Vulnerable dependency requests in requirements.txt"
    },
    {
      "file": "lab5-canary/requirements.txt",
      "start_line": 1,
      "end_line": 1,
      "class": "vulnerable-dependency",
      "cwe": "CWE-1395",
      "rule": "vuln-dep",
      "message": "Vulnerable dependency starlette in requirements.txt"
    }
  ]
}
```
