#!/bin/sh
# Release the version that VERSION names: tag, push the tag, publish.
set -e
version=$(cat VERSION)
git tag "v$version"
git push origin "v$version"
./tools/package-tool publish
