#!/data/data/com.termux/files/usr/bin/python

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent

MODULES = {
    ".hc": "HTTPCUSTOM",
    ".ehi": "HTTPINJECTOR",
    ".ssc": "SSCCUSTOM",
    ".npvt": "NPVTUNNEL",
    ".npv": "NPVTUNNEL",
    ".darktunnel": "DARKTUNNEL",
}

if len(sys.argv) != 2:
    print('Usage: decrypt "/path/file"')
    sys.exit(1)

file_path = Path(sys.argv[1])

if not file_path.is_file():
    print(f"File tidak ditemukan: {file_path}")
    sys.exit(1)

module_name = MODULES.get(file_path.suffix.lower())

if not module_name:
    print(f"Format tidak dikenal: {file_path.suffix}")
    sys.exit(1)

try:
    module = __import__(module_name)
    result = module.run(file_path.read_bytes())

    if result:
        print(result)
    else:
        print("Decrypt gagal atau format tidak dikenali.")

except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)
