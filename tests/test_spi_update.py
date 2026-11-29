"""Exercise real image preparation and the MTD programming loop with faults."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('prepare', ROOT / 'scripts/prepare-spi-update.py')
prep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prep)


def encrypted_header(sizes):
    plain = struct.pack('<III', *(size - 520 for size in sizes)) + bytes(52)
    plain += hashlib.sha256(plain).digest()
    return subprocess.check_output(['openssl', 'enc', '-aes-128-ecb', '-nopad',
                                    '-K', bytes(16).hex()], input=plain)


def region(ub_bytes):
    sizes = [600, ub_bytes, 600]
    image = bytearray(prep.HEADER) + encrypted_header(sizes)
    image += b'H' * sizes[0] + b'U' * sizes[1] + b'F' * sizes[2]
    offsets = [0, 0x2f000, prep.HEADER, prep.HEADER + 96,
               prep.HEADER + 96 + sizes[0], prep.HEADER + 96 + sizes[0] + sizes[1]]
    counts = [64, 64, 96] + sizes
    layout = {'format': 'RTD1395 vendor SPI boot region', 'bytes': len(image),
              'factory_offset': prep.FACTORY,
              'segments': [dict(name=name, offset=offset, bytes=count,
                                sha256=prep.digest(image[offset:offset + count]))
                           for name, offset, count in zip(prep.NAMES, offsets, counts)]}
    return bytes(image), layout


class SpiUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        old, _ = region(9000)
        self.original = old + b'\xa5' * (prep.CAPACITY - len(old))
        self.original = b'\xff' * 0x30000 + b'P' * 0x800 + self.original[prep.HEADER:]
        (self.path / 'a.bin').write_bytes(self.original)
        (self.path / 'b.bin').write_bytes(self.original)
        candidate, layout = region(3000)
        self.bundle = self.path / 'bundle'
        self.bundle.mkdir()
        (self.bundle / 'spi-boot-region.bin').write_bytes(candidate)
        (self.bundle / 'spi-layout.json').write_text(json.dumps(layout))
        (self.bundle / 'header-key.bin').write_bytes(bytes(16))
        (self.bundle / 'SPICRC.BIN').write_bytes(bytes(88))
        self.audit = {'dram_gib': 2, 'layout': layout,
                      'vendor': {'revision': '25f5b88ec4ba34029f964693dc34028b26e6c67c'},
                      'uboot': {'revision': 'ee1b3477e3af6af1ae9b8f98bc84d2cc6f32a3a6'}}
        (self.bundle / 'build-audit.json').write_text(json.dumps(self.audit))
        self.args = argparse.Namespace(baseline=self.path / 'a.bin', second_read=self.path / 'b.bin',
                                       bundle=self.bundle, dram_gib=2, board='test', erase_bytes=4096,
                                       output=self.path / 'stage')

    def test_forward_and_rollback_preserve_chip_and_round_actual_bounds(self):
        m = prep.prepare(self.args)
        target = (self.args.output / 'SPINEW.BIN').read_bytes()
        end = self.audit['layout']['bytes']
        self.assertEqual(target[:prep.HEADER], self.original[:prep.HEADER])
        self.assertEqual(target[end:], self.original[end:])
        self.assertEqual(m['physical']['offset'], 0x30000)
        self.assertEqual(m['physical']['end_exclusive'], (end + 4095) // 4096 * 4096)
        restore = prep.emit_stage(target, self.original, 4096, self.path / 'restore', {})
        self.assertEqual(restore['physical'], m['physical'])
        self.assertEqual((self.path / 'restore' / 'SPINEW.BIN').read_bytes(), self.original)
        self.assertIn(hex(m['physical']['bytes']), (self.args.output / 'UART.txt').read_text())

    def test_changed_payload_size_and_noop(self):
        bigger, layout = region(18000)
        (self.bundle / 'spi-boot-region.bin').write_bytes(bigger)
        (self.bundle / 'spi-layout.json').write_text(json.dumps(layout))
        self.audit['layout'] = layout
        (self.bundle / 'build-audit.json').write_text(json.dumps(self.audit))
        m = prep.prepare(self.args)
        self.assertGreater(m['logical']['end_exclusive'], len(region(9000)[0]))
        m = prep.emit_stage(self.original, self.original, 4096, self.path / 'noop', {})
        self.assertTrue(m['already_installed'])
        self.assertEqual(m['physical']['bytes'], 0)

    def test_reject_truncated_mismatched_and_nonregular_captures(self):
        for value in [self.original[:-1], b'X' * prep.CAPACITY]:
            (self.path / 'b.bin').write_bytes(value)
            with self.assertRaises(ValueError):
                prep.prepare(self.args)
        link = self.path / 'link'
        link.symlink_to(self.path / 'a.bin')
        with self.assertRaises(OSError):
            prep.read_file(link)
        with self.assertRaises(ValueError):
            prep.read_file('/dev/null')

    def test_reject_wrong_ram_fsbl_header_and_overlap(self):
        self.args.dram_gib = 1
        with self.assertRaisesRegex(ValueError, 'RAM'):
            prep.prepare(self.args)
        self.args.dram_gib = 2
        for offset, error in [(prep.HEADER + 10, 'header'), (prep.HEADER + 96, 'DDR'),
                              (len(region(9000)[0]) - 1, 'FSBL')]:
            broken = bytearray(self.original)
            broken[offset] ^= 1
            (self.path / 'a.bin').write_bytes(broken)
            (self.path / 'b.bin').write_bytes(broken)
            with self.assertRaisesRegex(ValueError, error):
                prep.prepare(self.args)
        layout = self.audit['layout']
        layout['segments'][3]['offset'] -= 1
        (self.bundle / 'spi-layout.json').write_text(json.dumps(layout))
        (self.bundle / 'build-audit.json').write_text(json.dumps(self.audit))
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            prep.prepare(self.args)
        with self.assertRaisesRegex(ValueError, 'factory'):
            prep.header_parts(bytes(prep.HEADER) + encrypted_header([600, prep.FACTORY, 600]), bytes(16))

    def test_rollback_rejects_preserved_data_changes(self):
        for offset in [0, prep.HEADER - 1, prep.FACTORY, prep.CAPACITY - 1]:
            target = bytearray(self.original)
            target[offset] ^= 1
            with self.assertRaisesRegex(ValueError, 'parameters/ROM/factory'):
                prep.emit_stage(self.original, target, 4096, self.path / 'bad', {})
        for erase in [0, 3000, 8193, 131072]:
            with self.assertRaisesRegex(ValueError, 'erase'):
                prep.emit_stage(self.original, self.original, erase, self.path / 'bad', {})

    def local_bundle(self):
        for name in ['bpi-m4-spi-local', 'bpi-m4-install-spi', 'prepare-spi-update.py']:
            shutil.copy2(ROOT / 'scripts' / name, self.bundle / name)
        original = bytearray(self.original)
        marker = b'U-Boot 2015.07\0rtkspi'
        offset = prep.HEADER + 96 + 600
        original[offset:offset + len(marker)] = marker
        self.original = bytes(original)
        (self.path / 'chip').write_bytes(self.original)
        template = bytearray(76)
        struct.pack_into('<II', template, 12, 0xd2800002, 0xf2a00002)
        (self.bundle / 'handoff-template.bin').write_bytes(template)
        (self.bundle / 'SHA256SUMS').write_text(''.join(
            prep.digest(p.read_bytes()) + '  ' + p.name + '\n'
            for p in self.bundle.iterdir() if p.name != 'SHA256SUMS'))
        fake = self.path / 'tools'
        fake.mkdir()
        (fake / 'mtd_debug').write_text('''#!/usr/bin/python3
import json,os,pathlib,sys
with open(os.environ['SPI_FIXTURE_LOG'],'a') as f: f.write(json.dumps(sys.argv[1:])+'\\n')
assert sys.argv[1:5]==['read','/dev/mtd7','0','16777216']
data=pathlib.Path(os.environ['SPI_FIXTURE_CHIP']).read_bytes()
if os.environ.get('SPI_FIXTURE_MISMATCH') and pathlib.Path(sys.argv[5]).name=='SPIB.BIN':
 data=b'x'+data[1:]
pathlib.Path(sys.argv[5]).write_bytes(data)
''')
        (fake / 'flashcp').write_text('''#!/usr/bin/python3
import json,os,pathlib,sys
if sys.argv[1:]==['--help']:
 print('--partition: only copy differing blocks');sys.exit(0)
assert sys.argv[1:3]==['-p','-v'] and sys.argv[4]=='/dev/mtd7'
with open(os.environ['SPI_FIXTURE_LOG'],'a') as f: f.write(json.dumps(['flashcp']+sys.argv[1:])+'\\n')
source=pathlib.Path(sys.argv[3]).read_bytes()
chip=pathlib.Path(os.environ['SPI_FIXTURE_CHIP'])
current=chip.read_bytes()
marker=pathlib.Path(os.environ['SPI_FIXTURE_FAULT_MARKER'])
fault=os.environ.get('SPI_FIXTURE_FAULT')
with chip.open('r+b') as stream:
 for pos in range(0,len(source),4096):
  data=source[pos:pos+4096]
  if data!=current[pos:pos+4096]:
   assert 0x30000<=pos<0x200000, 'preserved range must not be programmed'
   stream.seek(pos);stream.write(data);stream.flush();os.fsync(stream.fileno())
   if fault=='always' or fault=='once' and not marker.exists():
    marker.touch();sys.exit(1)
''')
        self.runner = self.path / 'fixture-runner.py'
        self.runner.write_text('''import importlib.util,sys
from importlib.machinery import SourceFileLoader
from contextlib import contextmanager
entry=sys.argv[1];sys.argv=sys.argv[1:]
spec=importlib.util.spec_from_file_location('local',entry,loader=SourceFileLoader('local',entry))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def info(device):
 assert device=='/dev/mtd7'
 return {'capacity':16777216,'erase_bytes':4096,'type':'NOR'}
@contextmanager
def locked(device): yield
m.device_info=info;m.locked_device=locked
m.main()
''')
        for p in fake.iterdir():
            p.chmod(0o755)
        return dict(os.environ, PATH=str(fake) + ':' + os.environ['PATH'],
                    SPI_FIXTURE_CHIP=str(self.path / 'chip'),
                    SPI_FIXTURE_LOG=str(self.path / 'operations.jsonl'),
                    SPI_FIXTURE_FAULT_MARKER=str(self.path / 'fault-marker'),
                    SPI_FIXTURE_RUNNER=str(self.runner))

    def local(self, env, *args):
        return subprocess.run(['python3', self.runner, self.bundle / 'bpi-m4-spi-local', *map(str, args)],
                              env=env, capture_output=True, text=True)

    def test_mtd_utils_prepare_apply_and_fresh_rollback(self):
        env = self.local_bundle()
        work = self.path / 'user install'
        result = self.local(env, 'prepare', '/dev/mtd7', 2, 'user-m4', work)
        self.assertEqual(result.returncode, 0, result.stderr)
        log = (self.path / 'operations.jsonl').read_text()
        self.assertNotIn('flashcp', log)
        stage = work / 'stage'
        self.assertIn('bpi-m4-spi-local apply /dev/mtd7', (stage / 'APPLY.txt').read_text())
        result = self.local(env, 'apply', '/dev/mtd7', stage)
        self.assertEqual(result.returncode, 0, result.stderr)
        installed = (stage / 'SPINEW.BIN').read_bytes()
        self.assertEqual((self.path / 'chip').read_bytes(), installed)
        restore = self.path / 'user rollback'
        result = self.local(env, 'rollback', '/dev/mtd7', stage, restore)
        self.assertEqual(result.returncode, 0, result.stderr)
        restored = restore / 'stage'
        self.assertEqual((restored / 'SPIOLD.BIN').read_bytes(), installed)
        self.assertEqual((restored / 'SPINEW.BIN').read_bytes(), self.original)
        for name in ['SPIWR.BIN', 'SPIHAND.BIN', 'SPICRC.BIN']:
            self.assertEqual((restored / name).read_bytes(), (stage / name).read_bytes())
        self.assertIn(prep.digest(self.original), (restored / 'RAM-HANDOFF.txt').read_text())
        result = self.local(env, 'apply', '/dev/mtd7', restored)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.path / 'chip').read_bytes(), self.original)

    def test_mtd_utils_noop_baseline_mismatch_and_failure_restoration(self):
        env = self.local_bundle()
        work = self.path / 'install'
        result = self.local(env, 'prepare', '/dev/mtd7', 2, 'user-m4', work)
        self.assertEqual(result.returncode, 0, result.stderr)
        stage = work / 'stage'
        for fault, expected in [('once', 2), ('always', 3)]:
            with self.subTest(fault=fault):
                (self.path / 'chip').write_bytes(self.original)
                env['SPI_FIXTURE_FAULT'] = fault
                result = self.local(env, 'apply', '/dev/mtd7', stage)
                self.assertEqual(result.returncode, expected, result.stderr)
                if expected == 2:
                    self.assertEqual((self.path / 'chip').read_bytes(), self.original)
                else:
                    self.assertIn('RESTORATION FAILED', result.stderr)
        del env['SPI_FIXTURE_FAULT']
        (self.path / 'chip').write_bytes((stage / 'SPINEW.BIN').read_bytes())
        before_log = (self.path / 'operations.jsonl').read_text().count('flashcp')
        result = self.local(env, 'apply', '/dev/mtd7', stage)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('already installed', result.stdout)
        (self.path / 'chip').write_bytes(b'x' + self.original[1:])
        result = self.local(env, 'apply', '/dev/mtd7', stage)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('baseline', result.stderr)
        self.assertEqual(before_log, (self.path / 'operations.jsonl').read_text().count('flashcp'))

    def test_mtd_utils_preparation_rejects_missing_hashes_bad_reads_and_reuse(self):
        env = self.local_bundle()
        sums = self.bundle / 'SHA256SUMS'
        valid = sums.read_text()
        sums.write_text('\n'.join(line for line in valid.splitlines()
                                  if not line.endswith('  bpi-m4-spi-local')) + '\n')
        result = self.local(env, 'prepare', '/dev/mtd7', 2, 'user-m4', self.path / 'missing')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.path / 'missing').exists())
        sums.write_text(valid)
        existing = self.path / 'existing'
        existing.mkdir()
        result = self.local(env, 'prepare', '/dev/mtd7', 2, 'user-m4', existing)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('new WORK_DIR', result.stderr)
        env['SPI_FIXTURE_MISMATCH'] = '1'
        result = self.local(env, 'prepare', '/dev/mtd7', 2, 'user-m4', self.path / 'bad-capture')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.path / 'bad-capture' / 'stage').exists())
        del env['SPI_FIXTURE_MISMATCH']
        work = self.path / 'install'
        result = self.local(env, 'prepare', '/dev/mtd7', 2, 'user-m4', work)
        self.assertEqual(result.returncode, 0, result.stderr)
        stage = work / 'stage'
        (stage / 'SPIOLD.BIN').write_bytes(b'x' * prep.CAPACITY)
        result = self.local(env, 'rollback', '/dev/mtd7', stage, self.path / 'bad-restore')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.path / 'bad-restore').exists())

    def test_ssh_is_transport_for_the_same_mtd_utils_preparation(self):
        env = self.local_bundle()
        fake = self.path / 'tools'
        (fake / 'ssh').write_text('''#!/usr/bin/python3
import os,shlex,subprocess,sys
command=sys.argv[-1]
if 'python3 ./bpi-m4-spi-local prepare' in command:
 prefix,call=command.split(' && ',1)
 sys.exit(subprocess.run([sys.executable,os.environ['SPI_FIXTURE_RUNNER']]+shlex.split(call)[1:],
                        cwd=shlex.split(prefix)[1]).returncode)
sys.exit(subprocess.run(['bash','-c',command]).returncode)
''')
        (fake / 'scp').write_text('''#!/usr/bin/python3
import pathlib,shutil,sys
args=sys.argv[1:]
while args and args[0] in ['-o','-r']:
 args=args[2:] if args[0]=='-o' else args[1:]
def path(s):return s.split(':',1)[1] if s.startswith('root@') else s
for item in args[:-1]:
 source=pathlib.Path(path(item));dest=pathlib.Path(path(args[-1]))
 if source.is_dir():shutil.copytree(source,dest/source.name)
 else:shutil.copy2(source,dest)
''')
        for name in ['ssh', 'scp']:
            (fake / name).chmod(0o755)
        result = subprocess.run(['bash', self.bundle / 'bpi-m4-install-spi', 'root@fixture',
                                 '/dev/mtd7', str(self.path / 'remote'), '2', 'user-m4',
                                 str(self.path / 'local')], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        stage = self.path / 'local/work/stage'
        self.assertEqual((stage / 'SPIOLD.BIN').read_bytes(), self.original)
        self.assertIn('bpi-m4-spi-local apply /dev/mtd7', (stage / 'APPLY.txt').read_text())
        self.assertNotIn('flashcp', (self.path / 'operations.jsonl').read_text())
