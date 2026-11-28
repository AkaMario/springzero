"""Los tests no dependen del .env de cada máquina: fijan los valores que cambian el comportamiento."""

import os

os.environ.setdefault("FACES_ENABLED", "false")
os.environ.setdefault("ADMIN_TOKEN", "")
