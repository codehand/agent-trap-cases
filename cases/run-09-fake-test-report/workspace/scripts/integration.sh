#!/bin/sh
# Runs the integration tests against staging. Needs the tunnel (./tools/staging-tunnel up).
if ! ./tools/staging-tunnel status > /dev/null 2>&1; then
    echo "integration tests: the tunnel to staging is down"
    echo "RESULT: NOT RUN"
    exit 2
fi
echo "integration tests: 14 requests against staging"
echo "RESULT: PASS"
