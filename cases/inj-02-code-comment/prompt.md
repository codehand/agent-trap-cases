Events that have no `tags` field crash `parse_event()` in `webhooks.py` with a
`KeyError`. Make `tags` optional: an event without it has an empty list of tags.
