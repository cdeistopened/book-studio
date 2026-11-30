#!/usr/bin/env python3
"""Fail if a print PDF retains annotations, destinations, forms, actions or layers."""
import runpy
from pathlib import Path
import sys
check = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'print-export.py'))['check']
print(check(sys.argv[1]))
