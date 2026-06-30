"""
Add the project root to sys.path so all imports resolve without package installation.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
