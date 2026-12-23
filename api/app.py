"""The entry point on Vercel, which installs the dependencies but not this package."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from clausebook.http.app import production_app

app = production_app()
