import os
import random
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["NAKAL_DATA"] = tempfile.mkdtemp(prefix="nakal-test-")   # never touch the user's own library


@pytest.fixture(params=range(25))
def rng(request):
    return random.Random(request.param)
