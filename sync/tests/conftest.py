"""Tests never touch a real installation: they get their own empty folder and storage name."""
import os
import tempfile

os.environ["FAMILY_HUB_HOME"] = tempfile.mkdtemp(prefix="hub-test-")
