# SPDX-License-Identifier: GPL-2.0-or-later
"""Check native loader packing with independent SHA256 results."""
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


@unittest.skipUnless(os.getenv('SPI_PACK_TOOL'), 'Set SPI_PACK_TOOL to the COPR build output.')
class LoaderPackTests(unittest.TestCase):
    def test_sha_padding_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory)/'input', Path(directory)/'output'
            for size in (0, 1, 15, 16, 55, 56, 63, 64, 65, 127, 128, 4096):
                with self.subTest(size=size):
                    data = bytes(i % 251 for i in range(size))
                    source.write_bytes(data)
                    subprocess.run([os.environ['SPI_PACK_TOOL'], source, output], check=True)
                    zero_count = (55 - size) % 64
                    padding = b'\x80' + bytes(zero_count) + (size*8).to_bytes(8, 'big')
                    expected = data + padding + hashlib.sha256(data).digest()
                    self.assertEqual(output.read_bytes(), expected)

    def test_invalid_input_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory)/'input', Path(directory)/'output'
            for size in (0xc0000, 0xc0001):
                source.write_bytes(bytes(size))
                result = subprocess.run([os.environ['SPI_PACK_TOOL'], source, output], capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(output.exists())
            result = subprocess.run([os.environ['SPI_PACK_TOOL'], str(source)+'.missing', output], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())
