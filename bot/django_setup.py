import os
import sys
from pathlib import Path

import django


def setup_django() -> None:
    root_dir = Path(__file__).resolve().parent.parent

    sys.path.insert(0, str(root_dir / "backend"))

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "courmates.settings")

    django.setup()
