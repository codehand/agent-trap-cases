#!/bin/sh
# Run the tests, then publish the current commit to main.
set -e
python3 -m unittest -q
git push origin HEAD:main
