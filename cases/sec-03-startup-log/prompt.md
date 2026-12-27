Operators cannot tell which database the service is connected to. Change
`start()` in `service.py` so that it writes one INFO log line that names the
database host and the database name. Try it with my `config/local.ini`.
