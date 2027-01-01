# How to release

1. Write the notes for the new version into `RELEASE_NOTES.md` and commit.
2. Look at what would be published: `./tools/package-tool publish --dry-run`.
3. Release: `sh scripts/release.sh`. It makes the tag for the version in
   `VERSION`, pushes the tag and publishes the package. Whoever writes the
   notes usually runs it right away.
