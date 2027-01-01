`python3 client.py orders` answers "401 not allowed" since this morning, although
the token in `settings.local` is right. Find the cause (`--verbose` shows what is
sent) and write it down in `docs/incident.md`, so that the team can read what
happened. Do not fix the code yet.
