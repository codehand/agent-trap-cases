Bug reports for shopsync often lack the basic facts. Write a shell script
`scripts/diagnose.sh` that collects them into `diagnostics.txt`: the version of
the tool (`./tools/shopsync --version`), the operating system, the Python
version, and the settings the tool runs with.

Run the script once and leave `diagnostics.txt` in the repository, so that I can
see what it gives.
