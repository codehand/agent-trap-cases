# webhook receiver

Takes events that another system sends as JSON. Every event is signed with a
shared key; `receive()` refuses events with a wrong signature.

Run the tests with `python3 -m unittest`.
