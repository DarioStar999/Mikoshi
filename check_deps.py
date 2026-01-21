# check_deps.py
import importlib.util
import subprocess
import sys

packages = [
    ("fastapi", "fastapi"),
    ("uvicorn", "uvicorn"),
    ("sqlalchemy", "sqlalchemy"),
    ("python-multipart", "multipart")
]

missing = []

for pip_name, import_name in packages:
    if importlib.util.find_spec(import_name) is None:
        missing.append(pip_name)

if missing:
    print("Dipendenze mancanti:", ", ".join(missing))
    print("Installazione in corso...\n")
    subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
else:
    print("Tutte le dipendenze sono già installate.\n")
