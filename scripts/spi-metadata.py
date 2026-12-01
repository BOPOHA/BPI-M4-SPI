#!/usr/bin/python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Write loader metadata from the installed development package."""
import hashlib
import json
from pathlib import Path
import sys

if len(sys.argv) != 4 or sys.argv[1] not in ('1', '2'):
    raise SystemExit('Usage: spi-metadata RAM LOADER OUTPUT_DIR')
ram, loader, output = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
policy = json.loads(Path('/usr/share/bpi-m4-spi-devel/compatibility.json').read_text())
data = loader.read_bytes()
if len(data) <= 520 or len(data) > 0xc0000:
    raise SystemExit('Invalid packed loader size.')
metadata = {'format': policy['format'], 'ram_gib': int(ram),
            'ddr': policy['variants'][ram], 'fsbl': policy['fsbl'],
            'loader': {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}}
(output/'compatibility.json').write_text(json.dumps(metadata, indent=2) + '\n')
(output/'header-key.bin').write_bytes(bytes.fromhex(policy['header_key']))
