"""Write takes/test_canon.wav: the line from tools/sketch_canon.py (searched to work as a canon
an octave below and a third above, 2 beats later at 100 bpm), played alone, starting on a
downbeat. Try it with Source = Test file, Aim left for the first 10 s, right for the next 10.

  python3 tools/make_test_canon.py
"""
import shutil
from pathlib import Path

import sketch_canon

ROOT = Path(__file__).resolve().parent.parent
sketch_canon.main()
shutil.copy(ROOT / '.build' / 'canon' / 'alone.wav', ROOT / 'takes' / 'test_canon.wav')
print(ROOT / 'takes' / 'test_canon.wav')
