#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Prepare regular files only; preserve the actual board's SPI contents."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import zlib

HEADER = 0x30800
FACTORY = 0x200000
CAPACITY = 0x1000000
NAMES = ['arm-rom', 'mips-rom', 'header', 'hwsettings', 'uboot', 'fsbl']


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_file(path, limit=CAPACITY):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= limit,
                'input must be a nonempty, bounded regular file: ' + str(path))
        data = stream.read(limit + 1)
        require(len(data) == info.st_size, 'input changed while reading')
        return data


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(data):
    return {'bytes': len(data), 'sha256': digest(data),
            'crc32': '%08x' % (zlib.crc32(data) & 0xffffffff)}


def header_parts(image, key):
    require(len(image) >= HEADER + 96 and len(key) == 16, 'invalid header/key size')
    plain = subprocess.run(['openssl', 'enc', '-d', '-aes-128-ecb', '-nopad',
                            '-K', key.hex()], input=image[HEADER:HEADER + 96],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
    require(plain[64:] == hashlib.sha256(plain[:64]).digest(),
            'installed/candidate header digest failed')
    require(not any(plain[12:64]), 'unsupported vendor header fields')
    sizes = [value + 520 for value in struct.unpack('<III', plain[:12])]
    require(all(value > 520 for value in sizes), 'empty header component')
    end = HEADER + 96 + sum(sizes)
    require(end <= min(len(image), FACTORY), 'header overlaps factory data')
    hw = HEADER + 96
    fsbl = hw + sizes[0] + sizes[1]
    return image[hw:hw + sizes[0]], image[fsbl:end], end, sizes


def layout_check(region, layout, key):
    require(layout.get('format') == 'RTD1395 vendor SPI boot region' and
            type(layout.get('bytes')) is int and layout['bytes'] == len(region) and
            layout.get('factory_offset') == FACTORY, 'unsupported candidate layout')
    segments = layout.get('segments', [])
    require([s.get('name') for s in segments] == NAMES, 'wrong/duplicate layout segments')
    previous = 0
    for s in segments:
        offset, size = s.get('offset'), s.get('bytes')
        require(type(offset) is int and type(size) is int and size > 0 and
                offset >= previous and offset + size <= len(region),
                'malformed/overlapping layout segment')
        require(digest(region[offset:offset + size]) == s.get('sha256'),
                'candidate segment digest failed: ' + s['name'])
        previous = offset + size
    require(segments[0]['offset'] == 0 and segments[0]['bytes'] <= 0x2f000 and
            segments[1]['offset'] == 0x2f000 and segments[1]['bytes'] <= 0x1000 and
            segments[2]['offset'] == HEADER and segments[2]['bytes'] == 96,
            'wrong ROM/header offsets')
    for a, b in zip(segments[2:], segments[3:]):
        require(a['offset'] + a['bytes'] == b['offset'], 'noncontiguous payload layout')
    hw, fsbl, end, sizes = header_parts(region, key)
    require(end == len(region) and sizes == [s['bytes'] for s in segments[3:]],
            'header and layout disagree')
    return hw, fsbl


def emit_stage(baseline, target, erase, output, extra, helpers=None):
    require(len(baseline) == len(target) == CAPACITY, 'expected a complete 16 MiB chip')
    require(type(erase) is int and erase >= 4096 and erase <= 65536 and
            not erase & (erase - 1), 'unsupported erase granularity')
    require(baseline[:HEADER] == target[:HEADER] and baseline[FACTORY:] == target[FACTORY:],
            'target changes parameters/ROM/factory data')
    changed = [i for i in range(HEADER, FACTORY) if baseline[i] != target[i]]
    first, end = (HEADER, changed[-1] + 1) if changed else (HEADER, HEADER)
    if changed and 'candidate' in extra:
        end = max(end, extra['candidate']['bytes'])
    start = first // erase * erase
    stop = (end + erase - 1) // erase * erase if changed else start
    require(stop <= FACTORY, 'erase rounding overlaps factory data')
    manifest = dict(extra, format='bpi-m4-spi-update-v1', hardware_validated=False,
                    before=identity(baseline), target=identity(target),
                    logical={'offset': first, 'end_exclusive': end},
                    physical={'offset': start, 'bytes': stop - start,
                              'end_exclusive': stop, 'erase_bytes': erase},
                    already_installed=not changed)
    manifest['helpers'] = {name: identity(data) for name, data in (helpers or {}).items()}
    output = Path(output)
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    files = {'SPIOLD.BIN': baseline, 'SPINEW.BIN': target,
             'old-span.bin': baseline[start:stop], 'new-span.bin': target[start:stop],
             'manifest.json': (json.dumps(manifest, indent=2) + '\n').encode()}
    files.update(helpers or {})
    for name, data in files.items():
        (output / name).write_bytes(data)
        (output / name).chmod(0o600)
    sums = ''.join('%s  %s\n' % (digest(data), name) for name, data in files.items())
    (output / 'SHA256SUMS').write_text(sums)
    commands = uart_commands(manifest)
    (output / 'UART.txt').write_text(commands)
    (output / 'UART-RAM.txt').write_text('\n'.join(
        line for line in commands.splitlines()
        if not line.startswith(('fatload ', 'printenv filesize', 'Require BOTH filesizes',
                                'Require CRC helper filesize'))) + '\n')
    if helpers and 'SPIWR.BIN' in helpers:
        ram = ['Replace /spi-recovery and mmc 0:1 with the actual SD path/partition.',
               'Run each load/hash separately and require the exact hash before continuing.']
        addresses = {'SPIWR.BIN': 0x20000000, 'SPIHAND.BIN': 0x21000000,
                     'SPICRC.BIN': 0x22000000, 'SPIOLD.BIN': 0x24000000,
                     'SPINEW.BIN': 0x26000000}
        for name, address in addresses.items():
            data = files[name]
            ram += [f'ext4load mmc 0:1 0x{address:x} /spi-recovery/{name}',
                    f'Require filesize {len(data):x}.',
                    f'hash sha256 0x{address:x} 0x{len(data):x}',
                    'Require SHA256 ' + digest(data)]
        ram += ['base 0', 'icache off', 'dcache off', 'go 0x21000000',
                'Wait for vendor console, then use UART-RAM.txt (images already loaded).']
        (output / 'RAM-HANDOFF.txt').write_text('\n'.join(ram) + '\n')
    return manifest


def uart_commands(m):
    p = m['physical']
    start, count = p['offset'], p['bytes']
    prefix = ('Run ONE command at a time; check each result before continuing.\n'
              'Do not reset or remove power after a failed check.\n'
              'Require SPI ID 00ef4018, 16 MiB and the manifest erase size.\n'
              'Require ACPU bit 0x10 clear and RPC zero.\n'
              'base 0\nicache off\ndcache off\nrtkspi init\n'
              'md.l 0x98000010 1\nmd.l 0x9801a108 1\n'
              'fatload sd 0:1 0x24000000 SPIOLD.BIN\nprintenv filesize\n'
              'fatload sd 0:1 0x26000000 SPINEW.BIN\nprintenv filesize\n'
              'fatload sd 0:1 0x22000000 SPICRC.BIN\nprintenv filesize\n'
              'Require BOTH filesizes 1000000.\n'
              'Require CRC helper filesize 58 and all 22 helper words from INSTALL.md.\n'
              'rtkspi read 0x0 0x28000000 0x1000000\n'
              'cmp.b 0x24000000 0x28000000 0x1000000\n'
              'Require all 16777216 bytes equal to baseline.\n'
              'mw.l 0x22010000 0\nmw.l 0x22010004 0x26000000\n'
              'mw.l 0x22010008 0x1000000\ngo 0x22000000\nmd.l 0x22010000 3\n'
              f'Require target RAM CRC32 {m["target"]["crc32"]}, source 26000000, size 01000000.\n'
              'cmp.b 0x26000000 0x28000000 0x1000000\n'
              'If target matches already, STOP: no erase/write required.\n')
    if m['already_installed']:
        return prefix + 'Prepared target already equals baseline. No programming commands.\n'
    return prefix + (f'mw.l 0x2b000000 0xffffffff 0x{count // 4:x}\n'
                     f'rtkspi erase 0x{start:x} 0x{count:x}\n'
                     f'rtkspi read 0x{start:x} 0x2a000000 0x{count:x}\n'
                     f'cmp.b 0x2a000000 0x2b000000 0x{count:x}\n'
                     f'Require all {count} bytes blank, then:\n'
                     f'rtkspi write 0x{start:x} 0x{0x26000000 + start:x} 0x{count:x}\n'
                     'rtkspi read 0x0 0x2a000000 0x1000000\n'
                     'cmp.b 0x26000000 0x2a000000 0x1000000\n'
                     'mw.l 0x22010000 0\nmw.l 0x22010004 0x2a000000\n'
                     'mw.l 0x22010008 0x1000000\ngo 0x22000000\nmd.l 0x22010000 3\n'
                     f'Require full readback CRC32 {m["target"]["crc32"]}.\n'
                     'Require all 16777216 bytes equal before power-off.\n'
                     'ON FAILURE: keep power on, erase/blank-check the SAME span, then:\n'
                     f'rtkspi write 0x{start:x} 0x{0x24000000 + start:x} 0x{count:x}\n'
                     'rtkspi read 0x0 0x2a000000 0x1000000\n'
                     'cmp.b 0x24000000 0x2a000000 0x1000000\n'
                     'mw.l 0x22010000 0\nmw.l 0x22010004 0x2a000000\n'
                     'mw.l 0x22010008 0x1000000\ngo 0x22000000\nmd.l 0x22010000 3\n'
                     f'Require restored CRC32 {m["before"]["crc32"]}.\n'
                     'Require all 16777216 bytes equal to original before power-off.\n')


def prepare(args):
    baseline = read_file(args.baseline)
    require(len(baseline) == CAPACITY and baseline == read_file(args.second_read),
            'full-chip captures differ or are truncated')
    bundle = Path(args.bundle)
    region = read_file(bundle / 'spi-boot-region.bin', FACTORY)
    layout = json.loads(read_file(bundle / 'spi-layout.json'))
    audit = json.loads(read_file(bundle / 'build-audit.json'))
    key = read_file(bundle / 'header-key.bin', 16)
    require(audit.get('dram_gib') == args.dram_gib and audit.get('layout') == layout and
            audit.get('vendor', {}).get('revision') == '25f5b88ec4ba34029f964693dc34028b26e6c67c' and
            audit.get('uboot', {}).get('revision') == 'ee1b3477e3af6af1ae9b8f98bc84d2cc6f32a3a6',
            'wrong RAM variant or inconsistent build audit')
    hw, fsbl = layout_check(region, layout, key)
    old_hw, old_fsbl, _, old_sizes = header_parts(baseline, key)
    require(old_hw == hw, 'installed DDR settings do not match this RAM variant')
    require(old_fsbl == fsbl, 'installed FSBL differs from retained candidate FSBL')
    target = baseline[:HEADER] + region[HEADER:] + baseline[len(region):]
    helpers = {'SPICRC.BIN': read_file(bundle / 'SPICRC.BIN', 88)}
    require(len(helpers['SPICRC.BIN']) == 88, 'wrong returning CRC helper')
    # Keep the actual original plaintext vendor U-Boot as the private RAM writer.
    # No vendor-only build or someone else's chip dump is needed for restoration.
    offset = HEADER + 96 + old_sizes[0]
    writer = baseline[offset:offset + old_sizes[1]]
    if b'U-Boot 2015.07' in writer and b'rtkspi' in writer:
        require(0 < len(writer) <= 0xc0000, 'RAM writer exceeds bounded handoff')
        template = bytearray(read_file(bundle / 'handoff-template.bin', 76))
        require(len(template) == 76 and struct.unpack_from('<II', template, 12) ==
                (0xd2800002, 0xf2a00002), 'unsupported handoff instruction template')
        struct.pack_into('<II', template, 12,
                         0xd2800002 | ((len(writer) & 65535) << 5),
                         0xf2a00002 | ((len(writer) >> 16) << 5))
        helpers.update({'SPIWR.BIN': writer, 'SPIHAND.BIN': bytes(template)})
    return emit_stage(baseline, target, args.erase_bytes, args.output,
                      {'board': args.board, 'chip_id': '00ef4018', 'dram_gib': args.dram_gib,
                       'build': audit, 'candidate': identity(region),
                       'ram_writer': identity(writer) if 'SPIWR.BIN' in helpers else None}, helpers)


def rollback(args):
    current, original = read_file(args.current), read_file(args.original)
    helpers = {}
    extra = {'operation': 'rollback'}
    if args.recovery_stage:
        saved = Path(args.recovery_stage)
        manifest = json.loads(read_file(saved / 'manifest.json'))
        require(manifest.get('format') == 'bpi-m4-spi-update-v1' and
                manifest.get('before') == identity(original),
                'recovery stage does not describe the original chip image')
        limits = {'SPICRC.BIN': 88, 'SPIHAND.BIN': 76, 'SPIWR.BIN': 0xc0000}
        for name, expected in manifest.get('helpers', {}).items():
            require(name in limits, 'unsupported recovery helper')
            data = read_file(saved / name, limits[name])
            require(identity(data) == expected, 'saved recovery helper digest failed: ' + name)
            helpers[name] = data
        require('SPICRC.BIN' in helpers and len(helpers['SPICRC.BIN']) == 88 and
                ('SPIWR.BIN' in helpers) == ('SPIHAND.BIN' in helpers),
                'incomplete recovery helper set')
        if 'SPIHAND.BIN' in helpers:
            require(len(helpers['SPIHAND.BIN']) == 76, 'invalid recovery handoff size')
        extra.update({name: manifest[name] for name in ['board', 'chip_id', 'dram_gib', 'ram_writer']
                      if name in manifest})
    return emit_stage(current, original, args.erase_bytes, args.output, extra, helpers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='mode')
    forward = sub.add_parser('prepare')
    forward.add_argument('--bundle', required=True)
    forward.add_argument('--baseline', required=True)
    forward.add_argument('--second-read', required=True)
    forward.add_argument('--dram-gib', type=int, choices=[1, 2], required=True)
    forward.add_argument('--board', required=True, help='your private board label')
    forward.add_argument('--erase-bytes', type=int, default=4096)
    forward.add_argument('--output', required=True)
    restore = sub.add_parser('rollback')
    restore.add_argument('--current', required=True)
    restore.add_argument('--original', required=True)
    restore.add_argument('--erase-bytes', type=int, default=4096)
    restore.add_argument('--output', required=True)
    restore.add_argument('--recovery-stage', help='saved forward stage; verify and carry its UART helpers')
    args = parser.parse_args()
    if args.mode is None:
        parser.error('choose prepare or rollback')
    try:
        if args.mode == 'prepare':
            result = prepare(args)
        else:
            result = rollback(args)
        print(json.dumps(result['physical']))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, 'SPI preparation failed: %s\n' % exc)


if __name__ == '__main__':
    main()
