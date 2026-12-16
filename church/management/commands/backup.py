import time
from pathlib import Path

from django.core.management.base import BaseCommand

from church.dbcopy import copy_database


class Command(BaseCommand):
    help = "Save a safe copy of the database and keep the newest 14."

    def handle(self, *args, **options):
        folder = Path.home() / "backups"
        folder.mkdir(exist_ok=True)
        target = folder / time.strftime("ghcc-%Y%m%d-%H%M%S.sqlite3")
        copy_database(target)
        target.chmod(0o600)
        for old in sorted(folder.glob("ghcc-*.sqlite3"))[:-14]:
            old.unlink()
        self.stdout.write(f"Backup saved: {target}")