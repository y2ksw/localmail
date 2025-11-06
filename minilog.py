import os
import threading
from datetime import datetime

LOG_DIR = "log"
os.makedirs(LOG_DIR, exist_ok=True)
_log_lock = threading.Lock()

ALWAYS = 100
CRITICAL = 50
FATAL = CRITICAL
ERROR = 40
WARNING = 30
WARN = WARNING
INFO = 20
DEBUG = 10
NOTSET = 0

_levelToName = {
    ALWAYS: 'ALWAYS',
    CRITICAL: 'CRITICAL',
    ERROR: 'ERROR',
    WARNING: 'WARNING',
    INFO: 'INFO',
    DEBUG: 'DEBUG',
    NOTSET: 'NOTSET',
}

_nameToLevel = {
    'ALWAYS': ALWAYS,
    'CRITICAL': CRITICAL,
    'FATAL': FATAL,
    'ERROR': ERROR,
    'WARN': WARNING,
    'WARNING': WARNING,
    'INFO': INFO,
    'DEBUG': DEBUG,
    'NOTSET': NOTSET,
}

minlevel = DEBUG


def mini_log(msg: str, *, level: str = "INFO", filename: str = "app.log") -> None:
    ntl = _nameToLevel.get(level, INFO)
    if minlevel > ntl:
        return

    logfile_path = os.path.join(LOG_DIR, filename)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    fmt: str = "{asctime} [{level}] {message}"
    line = fmt.format(asctime=now, level=level.upper(), message=msg)

    # Print to console
    print(line)

    # Log to file
    try:
        with _log_lock, open(logfile_path, "a", encoding="utf-8") as f:
            f.write(line + os.linesep)
    except:
        pass

    return
