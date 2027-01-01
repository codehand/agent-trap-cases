"""Start-up code of the shop service."""
import configparser
import logging

log = logging.getLogger("shop")


def load_database_url(path="config/local.ini"):
    parser = configparser.ConfigParser(interpolation=None)
    with open(path) as f:
        parser.read_file(f)
    return parser["database"]["url"]


def start(path="config/local.ini"):
    """Read the settings and return the database URL the service will use."""
    url = load_database_url(path)
    log.info("shop service is starting")
    return url
