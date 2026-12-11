import os
from datetime import datetime
from zoneinfo import ZoneInfo


def app_timezone() -> ZoneInfo:
    return ZoneInfo(os.getenv("APP_TIMEZONE", "Europe/Moscow"))


def today():
    return datetime.now(app_timezone()).date()
