"""Test helper. Keep deployment settings out of unit tests and undo test settings."""
import os
from settings import NEW, OLD
from unittest.mock import patch

def isolate(case):
    """Give one test a private environment without the host's Atlas settings."""
    env = patch.dict(os.environ)
    env.start()
    case.addCleanup(env.stop)
    for name in [n for n in os.environ if n.startswith((NEW,OLD))]:
        del os.environ[name]
