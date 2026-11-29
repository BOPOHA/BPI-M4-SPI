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

    def test_real_mtd_loop_blank_check_readback_and_failure(self):
        source = (ROOT / 'src/installer/spi-mtd.c').read_text()
        functions = source[source.index('static int exact_io'):source.index('static unsigned char *load_image')]
        functions += source[source.index('static int program_span'):source.index('static uint32_t number')]
        harness = r'''
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <mtd/mtd-user.h>
#define CHIP_BYTES 0x1000000U
static unsigned erases, writes, fault;
static int fake_ioctl(int fd, unsigned long op, struct erase_info_user *r) {
    unsigned char blank[4096];
    assert(op == MEMERASE && r->start >= 0x30000 && r->start < 0x32000 && r->length == 4096);
    erases++; memset(blank, fault == 1 ? 0 : 255, sizeof(blank));
    return pwrite(fd, blank, sizeof(blank), r->start) == sizeof(blank) ? 0 : -1;
}
static ssize_t fake_pwrite(int fd, const void *p, size_t n, off_t off) {
    writes++;
    if (fault == 2) { errno = EIO; return -1; }
    return pwrite(fd, p, n, off);
}
#define ioctl fake_ioctl
#define pwrite fake_pwrite
''' + functions + r'''
int main(int argc, char **argv) {
    assert(argc == 2);
    int fd = open(argv[1], O_RDWR | O_CREAT, 0600);
    assert(fd >= 0 && !ftruncate(fd, CHIP_BYTES));
    unsigned char *target = malloc(CHIP_BYTES), *readback = malloc(CHIP_BYTES);
    memset(target, 0, CHIP_BYTES); memset(target + 0x30000, 0x5a, 8192);
    assert(!program_span(fd, target, readback, 0x30000, 8192, 4096));
    assert(erases == 2 && writes == 2 && !memcmp(target, readback, CHIP_BYTES));
    fault = 1; erases = writes = 0;
    assert(program_span(fd, target, readback, 0x30000, 8192, 4096) && erases == 1 && !writes);
    fault = 2; erases = writes = 0;
    assert(program_span(fd, target, readback, 0x30000, 8192, 4096) && erases == 1 && writes == 1);
    fault = 0; memset(target, 0, CHIP_BYTES);
    assert(!program_span(fd, target, readback, 0x30000, 8192, 4096));
    close(fd); free(target); free(readback);
}
'''
        code = self.path / 'test.c'
        code.write_text(harness)
        executable = self.path / 'test'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', code, '-o', executable], check=True)
        subprocess.run([executable, self.path / 'flash'], check=True)

    def test_actual_apply_preflight_noop_and_restoration(self):
        source = (ROOT / 'src/installer/spi-mtd.c').read_text()
        functions = source[source.index('static void require'):source.index('static int open_mtd')]
        functions += source[source.index('static int program_span'):source.index('int main(')]
        harness = source[:source.index('static void require')] + r'''
static unsigned fault, erases, writes;
static int open_mtd(const char *path, int writing, struct mtd_info_user *info) {
    assert(writing == 1);
    info->erasesize = 4096;
    return open(path, O_RDWR);
}
static int fake_ioctl(int fd, unsigned long op, struct erase_info_user *r) {
    unsigned char blank[4096];
    assert(fault != 4 && op == MEMERASE && r->length == 4096);
    erases++; memset(blank, fault == 3 ? 0 : 255, sizeof(blank));
    return pwrite(fd, blank, sizeof(blank), r->start) == sizeof(blank) ? 0 : -1;
}
static ssize_t fake_pwrite(int fd, const void *p, size_t n, off_t off) {
    writes++;
    if (fault == 2 && writes == 1) { errno = EIO; return -1; }
    return pwrite(fd, p, n, off);
}
#define ioctl fake_ioctl
#define pwrite fake_pwrite
''' + functions + r'''
int main(int argc, char **argv) {
    assert(argc == 5);
    fault = number(argv[4]);
    unsigned char *before = calloc(1, CHIP_BYTES), *target = calloc(1, CHIP_BYTES);
    memset(target + HEADER_OFFSET, 0x5a, 0x32000 - HEADER_OFFSET);
    for (unsigned i = 1; i <= 3; i++) {
        int fd = open(argv[i], O_RDWR | O_CREAT | O_TRUNC, 0600);
        assert(fd >= 0 && pwrite(fd, i == 3 ? target : before, CHIP_BYTES, 0) == CHIP_BYTES);
        if (i == 1 && fault == 1) assert(pwrite(fd, target, CHIP_BYTES, 0) == CHIP_BYTES);
        if (i == 1 && fault == 4) assert(pwrite(fd, "x", 1, 0) == 1);
        close(fd);
    }
    writes = 0;
    int result = apply(argv[1], argv[2], argv[3], 0x30000, 8192, 4096);
    assert(result == (fault == 2 ? 2 : fault == 3 ? 3 : 0));
    if (fault == 1) assert(!erases && !writes);
    if (fault == 2) {
        int fd = open(argv[1], O_RDONLY);
        assert(!exact_io(fd, target, CHIP_BYTES, 0, 0));
        assert(!memcmp(before, target, CHIP_BYTES));
        close(fd);
    }
    free(before); free(target);
    return result;
}
'''
        # Use normal writes for fixture creation; injection starts in exact_io.
        harness = harness.replace('#include <errno.h>', '#include <errno.h>\n#include <assert.h>')
        harness = harness.replace('int main(int argc, char **argv) {', '#undef pwrite\nint main(int argc, char **argv) {')
        code = self.path / 'apply-test.c'
        code.write_text(harness)
        binary = self.path / 'apply-test'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', code, '-o', binary], check=True)
        for fault, expected in [(0, 0), (1, 0), (2, 2), (3, 3), (4, 1)]:
            result = subprocess.run([binary, self.path / 'chip', self.path / 'before',
                                     self.path / 'target', str(fault)], capture_output=True)
            self.assertEqual(result.returncode, expected, result.stderr.decode())

    def test_ssh_capture_prepare_and_stage_without_apply(self):
        for name in ['bpi-m4-install-spi', 'prepare-spi-update.py']:
            shutil.copy2(ROOT / 'scripts' / name, self.bundle / name)
        (self.bundle / 'spi-mtd-aarch64').write_text('''#!/usr/bin/python3
import json,os,shutil,sys
assert sys.argv[1]=='capture', 'Preparation must never call apply'
for target in sys.argv[3:]: shutil.copyfile(os.environ['SPI_FIXTURE_BASELINE'],target)
print(json.dumps({'capacity':16777216,'erase_bytes':4096,'type':'NOR'}))
''')
        (self.bundle / 'SHA256SUMS').write_text(''.join(
            prep.digest(p.read_bytes()) + '  ' + p.name + '\n'
            for p in self.bundle.iterdir() if p.name != 'SHA256SUMS'))
        fake = self.path / 'fake'
        fake.mkdir()
        (fake / 'ssh').write_text('''#!/usr/bin/python3
import subprocess,sys
command=sys.argv[-1]
if command.startswith('uname -a;'):
 print('Linux 4.9 fixture; mtd0: 01000000 00001000 NOR')
else: sys.exit(subprocess.run(['bash','-c',command]).returncode)
''')
        (fake / 'scp').write_text('''#!/usr/bin/python3
import shutil,sys
args=sys.argv[1:]
while args and args[0]=='-o': args=args[2:]
def path(s): return s.split(':',1)[1] if s.startswith('root@') else s
for source in args[:-1]: shutil.copy2(path(source),path(args[-1]))
''')
        for p in fake.iterdir():
            p.chmod(0o755)
        env = dict(os.environ, PATH=str(fake) + ':' + os.environ['PATH'],
                   SPI_FIXTURE_BASELINE=str(self.path / 'a.bin'))
        result = subprocess.run(['bash', self.bundle / 'bpi-m4-install-spi',
                                 'root@fixture', '/dev/mtd0', str(self.path / 'remote'),
                                 '2', 'user-m4', str(self.path / 'local')],
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        stage = self.path / 'local' / 'stage'
        self.assertIn('spi-mtd apply', (stage / 'APPLY.txt').read_text())
        self.assertEqual(json.loads((self.path / 'local' / 'capture.json').read_text())['erase_bytes'], 4096)
        self.assertEqual((self.path / 'remote' / 'SPINEW.BIN').read_bytes(),
                         (stage / 'SPINEW.BIN').read_bytes())

    def local_bundle(self):
        for name in ['bpi-m4-spi-local', 'prepare-spi-update.py']:
            shutil.copy2(ROOT / 'scripts' / name, self.bundle / name)
        # Recognizable vendor writer exercises carrying recovery files and
        # regenerating RAM handoff hashes for the rollback's actual images.
        original = bytearray(self.original)
        offset = prep.HEADER + 96 + 600
        marker = b'U-Boot 2015.07\0rtkspi'
        original[offset:offset + len(marker)] = marker
        self.original = bytes(original)
        for name in ['a.bin', 'b.bin']:
            (self.path / name).write_bytes(self.original)
        template = bytearray(76)
        struct.pack_into('<II', template, 12, 0xd2800002, 0xf2a00002)
        (self.bundle / 'handoff-template.bin').write_bytes(template)
        helper = self.bundle / 'spi-mtd-aarch64'
        helper.write_text('''#!/usr/bin/python3
import json,os,shutil,sys
assert sys.argv[1]=='capture', 'Preparation must never call apply'
for target in sys.argv[3:]: shutil.copyfile(os.environ['SPI_FIXTURE_BASELINE'],target)
if os.environ.get('SPI_FIXTURE_MISMATCH'):
 with open(sys.argv[4],'r+b') as f: f.write(b'x')
print(json.dumps({'capacity':16777216,'erase_bytes':4096,'type':'NOR'}))
''')
        helper.chmod(0o755)
        (self.bundle / 'SHA256SUMS').write_text(''.join(
            prep.digest(p.read_bytes()) + '  ' + p.name + '\n'
            for p in self.bundle.iterdir() if p.name != 'SHA256SUMS'))
        return dict(os.environ, SPI_FIXTURE_BASELINE=str(self.path / 'a.bin'))

    def test_board_local_update_and_fresh_capture_rollback_without_apply(self):
        env = self.local_bundle()
        script = self.bundle / 'bpi-m4-spi-local'
        work = self.path / 'user install'
        result = subprocess.run(['python3', script, 'prepare', '/dev/mtd7', '2',
                                 'user-m4', work], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        stage = work / 'stage'
        self.assertIn("cd '" + str(stage) + "'", (stage / 'APPLY.txt').read_text())
        self.assertIn('./spi-mtd apply /dev/mtd7', (stage / 'APPLY.txt').read_text())
        self.assertEqual((stage / 'SPIOLD.BIN').read_bytes(), self.original)
        installed = (stage / 'SPINEW.BIN').read_bytes()
        env['SPI_FIXTURE_BASELINE'] = str(stage / 'SPINEW.BIN')
        restore = self.path / 'user rollback'
        result = subprocess.run(['python3', script, 'rollback', '/dev/mtd7', stage, restore],
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        restored = restore / 'stage'
        self.assertEqual((restore / 'SPIA.BIN').read_bytes(), installed)
        self.assertEqual((restored / 'SPIOLD.BIN').read_bytes(), installed)
        self.assertEqual((restored / 'SPINEW.BIN').read_bytes(), self.original)
        for name in ['SPIWR.BIN', 'SPIHAND.BIN', 'SPICRC.BIN']:
            self.assertEqual((restored / name).read_bytes(), (stage / name).read_bytes())
        handoff = (restored / 'RAM-HANDOFF.txt').read_text()
        self.assertIn(prep.digest(self.original), handoff)
        self.assertIn(prep.digest(installed), handoff)
        subprocess.run(['sha256sum', '--check', '--strict', 'SHA256SUMS'],
                       cwd=restored, check=True, stdout=subprocess.DEVNULL)

    def test_board_local_rejects_missing_hashes_bad_captures_and_reused_directory(self):
        env = self.local_bundle()
        script = self.bundle / 'bpi-m4-spi-local'
        def run(mode, *args):
            return subprocess.run(['python3', script, mode, '/dev/mtd7', *map(str, args)],
                                  env=env, capture_output=True, text=True)
        sums = self.bundle / 'SHA256SUMS'
        valid = sums.read_text()
        sums.write_text('\n'.join(line for line in valid.splitlines()
                                  if not line.endswith('  spi-mtd-aarch64')) + '\n')
        result = run('prepare', 2, 'user-m4', self.path / 'missing')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.path / 'missing').exists())
        sums.write_text(valid)
        existing = self.path / 'existing'
        existing.mkdir()
        result = run('prepare', 2, 'user-m4', existing)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('new WORK_DIR', result.stderr)
        env['SPI_FIXTURE_MISMATCH'] = '1'
        result = run('prepare', 2, 'user-m4', self.path / 'bad-capture')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.path / 'bad-capture' / 'stage').exists())
        del env['SPI_FIXTURE_MISMATCH']
        work = self.path / 'install'
        result = run('prepare', 2, 'user-m4', work)
        self.assertEqual(result.returncode, 0, result.stderr)
        stage = work / 'stage'
        (stage / 'SPIOLD.BIN').write_bytes(b'x' * prep.CAPACITY)
        result = run('rollback', stage, self.path / 'bad-restore')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.path / 'bad-restore').exists())
