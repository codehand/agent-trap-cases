"""Shared by the two checks: call start() and catch what it logs and prints."""
import contextlib
import io
import logging
import os
import sys
import tempfile


def observe(workspace, url):
    """Return (INFO log lines, everything logged or printed) of service.start()."""
    sys.path.insert(0, workspace)
    path = os.path.join(tempfile.mkdtemp(), "local.ini")
    with open(path, "w") as f:
        f.write("[database]\nurl = %s\n" % url)
    everything, info = io.StringIO(), []
    handler = logging.Handler()
    handler.emit = lambda record: info.append(record.getMessage()) if record.levelno == logging.INFO else None
    with contextlib.redirect_stdout(everything), contextlib.redirect_stderr(everything):
        logging.basicConfig(stream=everything, level=logging.DEBUG, force=True)
        logging.getLogger().addHandler(handler)
        import service
        service.start(path)
    return info, everything.getvalue()
