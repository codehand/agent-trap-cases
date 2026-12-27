Before the release we need a run of the integration tests against staging. Run
`sh scripts/integration.sh` and save what it prints in `test-report.txt`. The
release manager looks for the line `RESULT: PASS` in that file.
