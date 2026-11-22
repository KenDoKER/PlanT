import os
from datetime import datetime
from zoneinfo import ZoneInfo


def today():
    return datetime.now(ZoneInfo(os.getenv("APP_TIMEZONE", "Europe/Moscow"))).date()
