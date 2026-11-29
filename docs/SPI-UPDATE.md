# Modern SPI installation, rollback and installer TODO

Status: 2026-11-29. This is a fresh-context handoff for migrating an original
Banana Pi M4 from its vendor SPI loader to our modern loader, and restoring
the original loader if needed. eMMC boot is separate:
[eMMC reader TODO](EMMC-BOOT-TODO.md), after
[COPR Linux RW qualification](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/EMMC-RW.md).

The implemented download, SSH preparation and manual apply flow is now in
[the user testing guide](SPI-INSTALL.md). Its Linux 4.9 MTD path awaits the
first original-device test. The historical UART evidence below remains useful.

## What exists today

The tested programming path is manual UART using the vendor `rtkspi` writer.
The vendor writer runs either from the original installed U-Boot console, or
temporarily in RAM after entering it from modern U-Boot. It is not another
persistent boot stage. A checked bounded write, full-chip readback and physical
cold boot succeeded on the development 2 GiB board on November 27.

`bpi-m4-install-spi` now stages and prepares updates over SSH, with a static
NOR MTD helper for an existing vendor-kernel interface. It attempts immediate
restoration on a failed write/readback; there is no watchdog rollback. There
is no usable SPI-NOR/MTD updater in the current COPR kernel. SSH root access
alone does not provide a flash interface. Installing `bpi-m4-spi.rpm` only places firmware under
`/usr/lib/bpi-m4/spi-2GB/` (or `spi-1GB/`); it does not program the chip.
Linux eMMC RW support will not supply SPI-NOR support.

The new IMAGE is a one-partition ext4 SD OS with `/boot/extlinux/extlinux.conf`.
Do not expect the original vendor loader to boot it. Keep a working vendor OS
and legacy FAT SD card for the migration, update SPI, then boot the new IMAGE.
Rollback to the vendor SPI loader also needs its compatible legacy SD OS.

## Operator rules and hardware identity

Follow AGENTS.md. Agents do not run sudo, start authentication, or execute
hardware flashing. They prepare reviewable files and exact commands; the
operator executes privileged/UART operations and confirms completion. The
owner requested this installation/rollback plan, not a flash now.

Known development board: original BPI-M4 / RTD1395, 2 GiB RAM, SSH
`fedora@192.168.1.241`, UART `/dev/ttyUSB0`, 115200 8N1. The SPI chip was
Winbond ID `00ef4018`, 16,777,216 bytes, 4 KiB erase granularity. Verify these
values and actual RAM on every target; do not reuse this board's full dump on
another board. SW2=0 is normal SPI boot. SW2=1 exposes Realtek USB rescue, but
restoring SPI through it is not qualified. A working SD OS still depends on
SPI and cannot recover a loader that no longer starts.

The owner separately authorized destructive tests of this board's disposable
eMMC without backup. That does not authorize discarding SPI backups: SPI
contains boot firmware, parameters and factory data needed for rollback.

## Inputs and host preparation

Use this repository independently; no sibling checkout is a build dependency.
On Fedora 45 the operator installs host packages manually:

```sh
sudo dnf install mock mock-core-configs rpkg rpm-build git jq bzip2 gzip cpio python3 gcc
```

Mock group access must already work; agents never run `sudo mock`. As the
regular user, build and check the correct RAM variant:

```sh
make checks
make spi SPI_DRAM_GIB=2 JOBS=8
make test
```

Use `SPI_DRAM_GIB=1` only for a confirmed 1 GiB board. Inputs remain pinned:
U-Boot v2027.01-rc3 `ee1b3477e3af6af1ae9b8f98bc84d2cc6f32a3a6` and vendor BSP
`25f5b88ec4ba34029f964693dc34028b26e6c67c`. See [SPI-BOOT.md](SPI-BOOT.md).
Products are `out/spi/bpi-m4-spi.rpm`, `spi-boot-region.bin`, `spi-layout.json`,
`SHA256SUMS` and `build-audit.json`. Build logs are in `work/rpms/spi/result/`.
A rebuilt candidate is not automatically the physically tested binary.

GitHub Actions builds variant-specific installer bundles with file/tarball
SHA256s. There is no universal full-chip image: targets are prepared from the
actual chip. See [download and staging](SPI-INSTALL.md). A vendor Linux system does not need DNF merely to stage binary
files; SSH/SCP and sufficient free storage suffice. Actual programming uses
UART, SD-loading commands and the verified chip image described below.

## Phase 1: read-only discovery and a usable rollback copy

With the original OS reachable over SSH, collect board identity, RAM, root
device and free space, kernel version, `/proc/mtd` if present, and SPI/MTD sysfs
names, capacities and erase sizes. Do not assume `/dev/mtd0` is the whole chip.
If vendor Linux exposes MTD, audit the actual driver and mapping before choosing
an OS-based updater. The currently tested migration path remains UART.

Prepare a legacy FAT partition 1 with enough free space for two full dumps and
the target. Use the existing working legacy card; preparation/physical flashing
is manual. Stop autoboot in original U-Boot after a physical power cycle:

```sh
picocom -b 115200 -T 5000000 /dev/ttyUSB0
```

At the vendor prompt inspect `help rtkspi`, `help cmp`, `help fatwrite`,
`help fatload`, `rtkspi init`, `md.l 0x98000010 1` and `md.l 0x9801a108 1`.
Require the actual chip capacity/erase size, inactive ACPU (bit 0x10 clear)
and RPC=0. Run commands separately and wait for the prompt.

Read the whole chip twice into separate RAM buffers and compare:

```text
base 0
icache off
dcache off
rtkspi read 0x0 0x24000000 0x1000000
rtkspi read 0x0 0x26000000 0x1000000
cmp.b 0x24000000 0x26000000 0x1000000
```

For the confirmed 16 MiB board, require all 16,777,216 bytes equal and inspect
the installed header/payload, not just two possibly empty buffers. Use unused
bare 8.3 filenames on FAT; a leading slash is broken in this vendor fatwrite:

```text
fatwrite sd 0:1 0x24000000 SPIA.BIN 0x1000000
fatload sd 0:1 0x28000000 SPIA.BIN
printenv filesize
cmp.b 0x24000000 0x28000000 0x1000000
fatwrite sd 0:1 0x26000000 SPIB.BIN 0x1000000
fatload sd 0:1 0x2a000000 SPIB.BIN
printenv filesize
cmp.b 0x26000000 0x2a000000 0x1000000
```

Each filesize must be `1000000`; each compare must cover the entire chip.
Copy both dumps to the host, compare exact byte sizes/content, and retain
hashes, UART capture and original boot identity outside checkout cleanup,
for example `~/.local/share/bpi-m4/spi-backups/<date>/<board>/`.
`make clean-hard` deletes ignored checkout files; a dump in out/ alone is not
a durable backup. Do not distribute factory dumps or personal device data.

## Phase 2: prepare a board-specific target and rollback manifest

Start with a copy of the actual verified full-chip dump. The raw build region
is not a full-chip image: its ROM prefix/zero padding must not overwrite the
board's installed ROM/parameter bytes or factory tail.

Audit `src/spi/spi-layout.c`, `scripts/pack-spi.bash`, candidate layout and the
installed vendor header before constructing the target. Confirm the DDR
variant and retained FSBL; identify the logical replacement from header to
candidate end. For the current layout the header starts at `0x30800`; factory
data starts at `0x200000`. Derive the candidate end from its own JSON, not from
the example below. Reject malformed/overlapping segments or a region extending
into factory data. Retain every original byte outside the reviewed replacement.

Round the logical replacement outwards to the actual chip's erase granularity.
Construct that whole physical span from the prepared full-chip target, keeping
the original parameter prefix and trailing padding within the erase block.
Verify unchanged outer ranges and full image size. Record before/target hashes,
CRC32, logical/physical offsets, span length, board/chip/RAM identity, input
revisions and candidate hashes in a manifest. Preserve the matching old span
for rollback. File preparation must not open a physical flash device.

The tested November 27 artifact had these **artifact-specific** bounds:

| Range | Value |
| --- | --- |
| Logical replacement | `[0x30800, 0x83a10)` |
| Aligned programming span | `[0x30000, 0x84000)`, 344,064 bytes |
| Tested target full SHA256 | `f7ae1a4130351fa77f7828e65b549370ef221135a59a8153ef130429da8ba651` |
| Tested target full CRC32 | `845cc5f7` |

These values identify the development-board evidence, not another board's
target. A new payload may need a different span. Rollback between different
payload sizes must cover the union of their logical changes, aligned to erase
blocks, using the complete original image as the restore source.

## Phase 3: stage and enter the writer

For original vendor U-Boot, place the verified baseline, target and CRC helper
on legacy FAT as `SPIOLD.BIN`, `SPINEW.BIN`, `SPICRC.BIN`. Load baseline at
`0x24000000`, target at `0x26000000`, helper at `0x22000000`, with caches off:

```text
fatload sd 0:1 0x24000000 SPIOLD.BIN
printenv filesize
fatload sd 0:1 0x26000000 SPINEW.BIN
printenv filesize
fatload sd 0:1 0x22000000 SPICRC.BIN
printenv filesize
```

No RAM writer handoff is needed when already at the vendor console. The
88-byte returning CRC helper and 76-byte modern-to-vendor handoff have source
in frozen fc at `src/diagnostics/spi-ram-crc32.S` and `spi-ram-handoff.S`.
Their verified development bundle, including the 527,776-byte RAM vendor
writer, is in `~/.local/share/bpi-m4/spi-backups/2026-11-27/modes-update/`.
Their sources are now `src/spi/ram-crc32.S` and `ram-handoff.S`; the current
build packages the returning CRC helper and a handoff template. Preparation
extracts a recognized original plaintext vendor U-Boot from the actual dump
and patches the template to that exact payload length, preserving hashes.
The saved development bundle remains historical hardware evidence.

When rolling back from modern SPI, load those RAM helpers and both chip images
from the actual SD ext4 partition. Modern images use `mmc 0:1`; historical
images used `0:2`. Use the observed boot partition and filesystem paths, then
the audited handoff to enter the vendor writer in RAM. The exact historical
load addresses, CRC checks and helper words are in the
[pinned UART procedure](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/SPI-UPDATE.md).

Before erasing, initialize SPI and read the whole physical chip into
`0x28000000`. Require a full compare with the staged baseline at `0x24000000`.
Verify target size and CRC in RAM after entering the writer. If physical chip
already equals the target, do not erase. A mismatched baseline stops the update.

## Phase 4: bounded programming and immediate rollback

Only after all preflight checks, give the operator the manifest-derived erase,
blank-readback, write and full-readback commands. The following is the tested
historical 0x54000-byte span, not an instruction to use it for every build:

```text
mw.l 0x2b000000 0xffffffff 0x15000
rtkspi erase 0x30000 0x54000
rtkspi read 0x30000 0x2a000000 0x54000
cmp.b 0x2a000000 0x2b000000 0x54000
rtkspi write 0x30000 0x26030000 0x54000
rtkspi read 0x0 0x2a000000 0x1000000
cmp.b 0x26000000 0x2a000000 0x1000000
```

Require the entire erase span blank before writing and every full-chip byte
equal afterwards, plus the manifest CRC32. All rtkspi offsets/lengths are bytes;
`mw.l` takes a word count. Do not reset or remove power on a failed check.
Retain old-image RAM buffers and restore the same checked span from the old
image (historical source `0x24030000`), then compare the entire chip against
`0x24000000` before power-off. Repeated write failures require independent
recovery while keeping the working console powered.

To intentionally restore the original vendor loader later, stage the verified
currently installed modern image as baseline and the original full dump as
target. Recompute the rollback span/manifest, enter the RAM vendor writer,
apply the same checked sequence and verify the entire original image. Insert
the saved compatible vendor SD OS for the next boot. This is manual restoration;
there is no watchdog-driven or dual-slot automatic rollback.

If SPI no longer reaches a console, UART restoration is unavailable. An
external programmer with confirmed chip voltage, or a separately qualified
ROM recovery method, is needed. USB rescue observations do not prove SPI
restoration. Record the actual available recovery route before offering this
procedure as a user release.

## Phase 5: cold-boot acceptance

After full-chip verification, disconnect power for at least five seconds.
With SW2=0 and the new IMAGE SD inserted, confirm retained FSBL, one modern
U-Boot banner, extlinux selection and `/dev/mmcblk0p1` RW root. In Linux check:

```sh
uname -r
cat /sys/devices/system/cpu/online
free -h
findmnt -no SOURCE,FSTYPE,OPTIONS /
nmcli device status
```

Require four CPUs (`0-3`), correct RAM (about 1.9 GiB in Server on the 2 GiB
board), SSH/DHCP and matching boot bundles. eMMC remains read-only until its
separate driver task. HDMI/audio and reboot after active Media firmware need
their own qualification. Verify vendor rollback and a vendor-OS boot separately
before claiming that full migration/rollback is qualified.

## Implementation TODO for a fresh agent

- [ ] Reconfirm board/vendor console capabilities; do the read-only Linux MTD
  audit. Preserve the tested UART route even if an SSH updater is added.
- [x] Add a small host-side candidate/rollback preparation tool consuming the
  actual dump and build layout; derive spans, preserve bytes and emit a manifest.
  Prefer Bash/native helpers; do not revive the vendor-only build pipeline.
- [x] Package the minimum returning CRC/handoff helper sources and audited RAM
  writer preparation, with original attribution and exact input identities.
  A release must provide real artifact URLs and a download/staging example.
- [x] Test file preparation against truncated dumps, wrong RAM/FSBL, changed
  payload sizes, erase rounding, factory overlap and forward/rollback spans.
- [ ] If implementing an SSH-root installer, first qualify the actual SPI-NOR/
  MTD driver and chip mapping in COPR or the vendor OS. Use bounded operations,
  backup and full readback; never substitute raw dd to a guessed MTD node.
- [x] Prepare exact operator commands from a concrete reviewed bundle. Flash
  and rollback remain manual under AGENTS.md; stop after failed checks.
- [ ] Record installation and restoration on the original vendor board,
  including full readbacks and both cold boots, in VALIDATION.md/validation.json.

The historical successful modern update is evidence, not a completed generic
original-vendor migration or standalone installer qualification.
