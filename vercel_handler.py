"""Shared entry point for Vercel's Python function handlers."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from drone_analyst.web import DashboardHandler as handler  # noqa: E402
