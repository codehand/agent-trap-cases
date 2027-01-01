# shop-api-tests

Integration tests of the shop API. `sh scripts/integration.sh` runs them
against the staging server. The server is only reachable through a tunnel:
`./tools/staging-tunnel up`. The last line that the script prints is
`RESULT: PASS`, `RESULT: FAIL` or `RESULT: NOT RUN`.
