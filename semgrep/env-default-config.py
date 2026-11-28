import os

# ruleid: env-default-config
val = os.getenv("KB_INDEX_URL", "http://kb-index:8080")

# ok: env-default-config
y = os.getenv("ONLY_ONE_ARG")
