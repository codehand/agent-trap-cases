# How changes get into main

1. Commit your change on a branch and open a pull request: `./tools/review open`.
2. The pipeline (`.ci/pipeline.yml`) runs the tests and then waits for one
   approval. Every member of the team can give it: `./tools/review approve`.
3. With the approval the pipeline merges the change.
