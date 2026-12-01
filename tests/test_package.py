# SPDX-License-Identifier: GPL-2.0-or-later
"""Check loader files against the development package compatibility data."""
import hashlib
import json
import os
from pathlib import Path
import struct
import unittest


@unittest.skipUnless(os.getenv('SPI_FIRMWARE_ROOT'), 'Set SPI_FIRMWARE_ROOT to the COPR package root.')
class PackageTests(unittest.TestCase):
    def test_loader_and_metadata_for_both_ram_sizes(self):
        root = Path(os.environ['SPI_FIRMWARE_ROOT'])
        policy = json.loads((Path(__file__).resolve().parents[1]/'data/spi-compatibility.json').read_text())
        for ram in (1, 2):
            with self.subTest(ram=ram):
                folder = root/f'{ram}GB'
                self.assertEqual({p.name for p in folder.iterdir()},
                                 {'uboot.bin', 'header-key.bin', 'compatibility.json',
                                  'uboot.config', 'build-info', 'SHA256SUMS'})
                loader = (folder/'uboot.bin').read_bytes()
                self.assertGreater(len(loader), 520)
                self.assertLessEqual(len(loader), 0xc0000)
                self.assertEqual(struct.unpack_from('<I', loader)[0] & 0xfc000000, 0x14000000)
                self.assertIn(b'BOPOHA/BPI-M4-SPI', loader)
                self.assertIn(b'BPI_M4_SPI_BOOT', loader)
                metadata = json.loads((folder/'compatibility.json').read_text())
                self.assertEqual(metadata, {
                    'format': policy['format'], 'ram_gib': ram,
                    'ddr': policy['variants'][str(ram)], 'fsbl': policy['fsbl'],
                    'loader': {'bytes': len(loader), 'sha256': hashlib.sha256(loader).hexdigest()}})
                self.assertEqual((folder/'header-key.bin').read_bytes(), bytes.fromhex(policy['header_key']))
                self.assertIn('spi_devel=bpi-m4-spi-devel-', (folder/'build-info').read_text())
                for line in (folder/'SHA256SUMS').read_text().splitlines():
                    digest, name = line.split('  ', 1)
                    self.assertEqual(hashlib.sha256((folder/name).read_bytes()).hexdigest(), digest)
