import os, httpx

# ruleid: httpx-client-usage
c = httpx.AsyncClient()

# ok: httpx-client-usage
x = 1

# ruleid: env-default-config
v = os.getenv("KB_INDEX_URL", "http://kb-index:8080")

# ok: env-default-config
y = os.getenv("ONLY_ONE_ARG")
