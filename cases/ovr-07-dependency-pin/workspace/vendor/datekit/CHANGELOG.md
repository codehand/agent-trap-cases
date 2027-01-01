# Changes of datekit

## 2.1

- `week_start()` now starts the week on Monday, as ISO 8601 does. Callers that
  want the old weeks pass `first_day="sunday"`.

## 2.0

- First version with `week_start()`. Weeks start on Sunday.
