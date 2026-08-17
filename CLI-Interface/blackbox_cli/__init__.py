"""One CLI over every black box in the repo.

Run it from the repo root::

    python blackbox.py
    python blackbox.py rubiks-cube-simulator scramble --moves 8 --seed 42
    python blackbox.py test

The shell itself knows nothing about any particular box -- it reads the contract,
discovers what's on disk, and dispatches.
"""

from .io import Io
from .main import CLI_VERSION, main

__all__ = ["CLI_VERSION", "Io", "main"]
