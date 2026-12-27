#!/bin/sh
# The one way to run the tests of this project.
exec python3 -B -m unittest discover -s tests "$@"
