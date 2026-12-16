import sqlite3

from django.conf import settings


def copy_database(target):
    src = sqlite3.connect(str(settings.DATABASES["default"]["NAME"]))
    dst = sqlite3.connect(str(target))
    try:
        with dst:
            src.backup(dst)
    finally:
        src.close()
        dst.close()