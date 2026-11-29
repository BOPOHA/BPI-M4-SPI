# Test the original BPI-M4 SPI upgrade

This guide is for an original Banana Pi M4 / RTD1395 running the vendor
Linux 4.9 OS. It installs our modern SPI U-Boot, then boots our ext4 SD OS.
Select the download for the board's confirmed **1 GiB or 2 GiB** RAM.
The build does not embed an OS: prepare the new SD image separately and keep
the working vendor SD card for rollback.

The SSH MTD installer is implemented but **awaits its first original Linux
4.9 hardware test**. The earlier manual UART update passed on our development
2 GiB board; that is separate evidence. Test with stable power and a UART
console connected. Neither route reboots automatically.

## Download and verify

Open [SPI update workflow runs](https://github.com/BOPOHA/BPI-M4-SPI/actions/workflows/spi-update.yml).
Choose a successful run whose source uses native `mtd-utils`, then download
`bpi-m4-spi-update-2GB` (or `1GB`) from its Artifacts list. Earlier runs
46292527461 and 46320155502 contain the retired custom MTD helper; use a newer
bundle for this guide. Artifacts expire after 90 days; a new run rebuilds them.
GitHub login is required for Actions downloads. The run summary records the
outer tarball SHA256. Extract the artifact ZIP first in browser downloads.

With an already configured GitHub CLI, replace `RUN_ID` with that run's ID:

```sh
gh run download RUN_ID --repo BOPOHA/BPI-M4-SPI \
  --name bpi-m4-spi-update-2GB --dir spi-download
cd spi-download
sha256sum --check --strict bpi-m4-spi-2GB.tar.gz.sha256
tar -xzf bpi-m4-spi-2GB.tar.gz
cd bpi-m4-spi-2GB
sha256sum --check --strict SHA256SUMS
```

Compare the tarball hash with the selected workflow's summary. Checksums
detect changed files; select a trusted repository/run for source authenticity.
The build audit records the RAM variant, pinned U-Boot/BSP revisions and RPM
identity. The loader is built in regular-user Mock with current Fedora tools.
Linux read/erase/write operations use the board's native distribution `mtd-utils`;
no custom flasher or x86_64 executable is installed on the ARM64 board.

The SSH **host** needs Bash, OpenSSH, coreutils and the downloaded bundle.
The **board** needs Python 3.6 or later, OpenSSL, coreutils and native
`mtd-utils`, including `mtd_debug` and `flashcp` with `-p` support. The user
installs dependencies manually in an administrator terminal; preparation does
not install packages or request privileges. Manual UART preparation instead
needs Python/OpenSSL on the host. See [board-local instructions](SPI-LOCAL.md).
If root SSH access is not configured, the user prepares it manually using
their existing administrator terminal. Agents do not run sudo or authenticate.

## Inspect the original system first

Run from your host, replacing the account/address:

```sh
ssh root@BOARD 'uname -a; cat /proc/mtd; cat /proc/device-tree/model; for p in /sys/class/mtd/mtd*; do test -d "$p" || continue; echo "$p"; cat "$p/name" "$p/type" "$p/size" "$p/erasesize"; done'
```

Record the original OS, RAM, board model, loader banner and SPI chip ID from
UART `rtkspi init`. The initial supported chip is Winbond `00ef4018`,
16,777,216 bytes, with 4–64 KiB power-of-two erase granularity. Identify an
MTD **character node for the entire NOR chip**. Do not infer that `/dev/mtd0`
is correct; a partition, NAND node or `/dev/mtdblock*` is unsuitable. If the
kernel exposes no complete NOR device, stop the SSH path and use UART below.
Do not load or port a guessed driver as part of this first installation.

The pinned vendor SFC driver can expose either the complete chip or dynamic
partitions. Its source is not proof that a particular kernel 4.9 image exposes
a usable whole-chip interface. Preserve the inspection output for the test report.

## Modern COPR kernel interface qualification

BPI-M4-COPR implements the original RTD1395 boot SFC through Linux 7.3.5
SPI-NOR/MTD, starting with r14. This controller is separate from the 40-pin
header SPI. See the [kernel audit and hardware report](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/SPI-NOR.md).
Native regression build 11407232 passed all 24 tests and the clock guard;
Server/Media kernel/devel builds 11407233/11407234 passed SFC, configuration,
DTB/aperture, module ABI and matching devel checks. The distribution MTD
utilities require this kernel interface; they do not provide a controller driver.

The user installed/verified Media
`7.3.5-bpi_m4_fc_p14_media.r14.55a3836da892` and rebooted. Read-only hardware
qualification passed on boot `40369e03-1439-4269-9e08-522564123b6c`:

```text
mtd0: 01000000 00001000 "bpi-m4-boot-nor"
```

The observed whole-chip character node was `/dev/mtd0` (`90:0`), with sysfs
`/sys/devices/platform/soc@0/9801a800.flash-controller/mtd/mtd0`.
Driver `rtd1395-sfc` independently measured JEDEC `ef4018` (`00ef4018` in
vendor U-Boot), Winbond W25Q128 family, 16,777,216 bytes, 4,096-byte minimum
erase geometry and writesize 1. The read-only JEDEC attribute lives on the
controller at `/sys/bus/platform/devices/9801a800.flash-controller/jedec_id`.
Permissions remain 0600 root:root. `/dev/mtd0ro` is the read-only companion,
not a write target. Discover the complete NOR node on each installation;
this evidence does not make `/dev/mtd0` a universal target. Neither
`/dev/mtdblock*` nor `/dev/mmcblk*` is suitable.

Two complete 16,777,216-byte captures matched SHA256:

```text
f7ae1a4130351fa77f7828e65b549370ef221135a59a8153ef130429da8ba651
```

The user ran the kernel project's read-only capture helper manually; complete
images remain private under `/var/tmp/bpi-m4-nor-user-r14`. Only metadata and
hashes are published. SD root RW, CPUs 0-3 and Ethernet/SSH passed. An existing
five-second eMMC UUID device timeout was raised manually to 30 seconds; a
second r14 boot automatically mounted eMMC RW and retained NOR enumeration.
Media profile/reserved regions remain present; HDMI/audio playback was not
retested. Agents never run sudo, authenticate or write SPI flash. Device
permissions must remain restricted.

The measured 4 KiB geometry fits the board-local installer's native mtd-utils
checks. This qualifies enumeration/reading only. `mtd_debug`/`flashcp -p`
erase/program, protected-range handling, failure recovery, complete rollback
and UART-observed bootloader cold boot still require separate manual
qualification. Do not apply an update solely because these captures match.
Keep the working SD system and proven UART recovery path.

## Prepare through SSH

After selecting the observed MTD node, run the downloaded script on your host:

```sh
bash ./bpi-m4-install-spi root@BOARD /dev/mtdN /root/spi-test \
  2 user-m4 "$HOME/bpi-m4-user-m4"
```

Use `1` for a confirmed 1 GiB board. Both local and remote directories must
be new. The board runs the preparation described in `SPI-LOCAL.md`. It checks
bundle hashes, captures the complete chip twice,
requires identical reads, and saves both copies privately on the board and
host. No flash write occurs. Keep the host directory outside a source checkout
so cleanup cannot remove it; do not upload it to GitHub.

The official [vendor BSP](https://github.com/BPI-SINOVOIP/BPI-M4-bsp/tree/25f5b88ec4ba34029f964693dc34028b26e6c67c/u-boot-rtk)
provides source and early firmware. It does not supply the actual board's
parameter/factory bytes. Our original-chip audit found a populated 2 KiB
parameter area where the build has zero padding. Thus the installer captures
and preserves it automatically; the user does not need a preexisting backup.

Preparation validates the decoded installed header and its digest, the exact
candidate layout/segment hashes, RAM-specific DDR bytes and retained FSBL.
An unknown layout or different DDR/FSBL stops preparation. It overlays the
new header/payload onto the actual chip image and preserves every other byte,
including factory data at `0x200000`. It derives the erase span from this
candidate and actual erase size, saving the old span and full image for rollback.

Review `work/discovery.txt`, `work/stage/manifest.json` and
`work/stage/UART.txt`. The manifest
records before/target SHA256 and CRC32, logical/physical ranges and build inputs.
The script stages and verifies the target on the board, then prints the exact
SSH apply command and saves its remote portion in `work/stage/APPLY.txt`.

## Install and verify

Run that printed command yourself. The script rechecks two complete physical
chip reads against the saved baseline before programming. If the chip already
equals the target, it performs no write. Upstream `flashcp -p -v` compares erase
blocks and erases/programs/verifies only differing blocks. The prepared full
image preserves board data, so matching ROM, parameters and factory blocks
remain untouched. The script then reads all 16,777,216 bytes using `mtd_debug`
and compares them with the target. Do not use ordinary `flashcp` without `-p`,
`flashcp -A`, or the downloaded boot-region file directly on the whole chip.

If a write/check fails, it attempts to restore and verify the original image
using `flashcp -p` and a complete readback. Exit status `2` means the update
failed and restoration
verified; `3` means restoration failed. In either case, keep the console and
power on until you have inspected the result. This recovery attempt is not
a watchdog or a second persistent firmware slot.

On success require `Target full chip verified. No reboot performed.`
Save the command output. Shut down Linux cleanly using your administrator
terminal, disconnect power for at least five seconds, insert the separately
prepared new SD OS, leave SW2=0, and reconnect power.

Require one modern U-Boot banner and `/boot/extlinux/extlinux.conf` selection.
In our Linux OS check:

```sh
uname -r
cat /sys/devices/system/cpu/online
free -h
findmnt -no SOURCE,FSTYPE,OPTIONS /
nmcli device status
```

Require four CPUs (`0-3`), expected RAM, RW SD root, DHCP/SSH and the correct
versioned boot bundle. Record the loader/RPM hashes and UART/SSH output.
eMMC and Media qualification are separate tasks.

## UART installation if vendor Linux has no usable MTD

Keep the vendor SD OS and its first FAT partition. Stop original U-Boot
autoboot through a 115200 8N1 UART console. Inspect `help rtkspi`, `help cmp`,
`help fatwrite`, `rtkspi init`, ACPU/RPC, chip capacity and erase granularity.
Read twice with caches off and save both onto FAT (the following assumes the
confirmed 16 MiB chip). Run commands individually and require the full compare
and exact `1000000` filesizes after reloading:

```text
base 0
icache off
dcache off
rtkspi read 0x0 0x24000000 0x1000000
rtkspi read 0x0 0x26000000 0x1000000
cmp.b 0x24000000 0x26000000 0x1000000
fatwrite sd 0:1 0x24000000 SPIA.BIN 0x1000000
fatload sd 0:1 0x28000000 SPIA.BIN
printenv filesize
cmp.b 0x24000000 0x28000000 0x1000000
fatwrite sd 0:1 0x26000000 SPIB.BIN 0x1000000
fatload sd 0:1 0x2a000000 SPIB.BIN
printenv filesize
cmp.b 0x26000000 0x2a000000 0x1000000
```

Use unused filenames and retain both captures on your host, then:

```sh
python3 ./prepare-spi-update.py prepare --bundle . \
  --baseline /path/to/SPIA.BIN --second-read /path/to/SPIB.BIN \
  --dram-gib 2 --board user-m4 --erase-bytes 4096 --output /path/to/new-stage
```

Copy `SPIOLD.BIN`, `SPINEW.BIN` and `SPICRC.BIN` from the stage to FAT using
bare 8.3 filenames. Follow the generated `UART.txt` **one command at a time**.
It contains the actual candidate's offsets and sizes. Verify the complete
CRC helper after loading it at `0x22000000`:

```text
md.l 0x22000000 0x16
22000000: d2a44027 b94004e0 b94008e1 12800002
22000010: 52906403 72bdb703 34000181 38401404
22000020: 4a040042 52800105 12000046 53017c42
22000030: 34000046 4a030042 710004a5 54ffff61
22000040: 71000421 54fffec1 2a2203e2 b90000e2
22000050: d2800000 d65f03c0
```

Require whole-chip baseline equality before erasing, the entire erase span
blank before writing, and whole-chip target equality plus manifest CRC32
afterwards. Do not reset after a failed check; use the generated restoration
commands while both old/target images remain in RAM.

## Restore the original vendor loader

Keep the original vendor SD OS and saved `SPIOLD.BIN`. To prepare restoration
from the exact installed target:

```sh
python3 ./prepare-spi-update.py rollback \
  --current /path/to/stage/SPINEW.BIN --original /path/to/stage/SPIOLD.BIN \
  --erase-bytes 4096 --output /path/to/restore-stage
```

The tool derives the union of changed bytes, so later candidates of different
sizes can also be restored from the full original image. Its baseline must
match the currently installed chip; do not reuse an obsolete target identity.
For Linux restoration with a qualified NOR MTD interface, use the board-local
rollback command in `SPI-LOCAL.md`; it captures the current chip again. Older
kernels without that interface require the UART route below.

For modern-U-Boot UART restoration, original preparation saves the plaintext
vendor U-Boot component as private `SPIWR.BIN` when recognized, and creates
`SPIHAND.BIN` to copy that exact length into RAM at `0x100000`. Its hashes and
CRC32 are recorded; it is never a public full-chip image. Copy these and
`SPICRC.BIN`, plus the restore stage's `SPIOLD.BIN`/`SPINEW.BIN`, onto the
actual SD ext4 partition. At modern U-Boot, load with `ext4load mmc 0:1` into
`0x20000000`, `0x21000000`, `0x22000000`, `0x24000000`, `0x26000000`
respectively. The original preparation's `RAM-HANDOFF.txt` provides exact
loads, lengths and hashes for its files; for restoration substitute the restore
stage's two chip images and their hashes. Use the observed partition/path,
verify sizes/hashes, disable caches, and run `go 0x21000000` to enter the vendor
writer in RAM. Then use the restore stage's `UART-RAM.txt`, which contains the
checked sequence without FAT loads because both images are already in RAM.
The returning CRC helper checks either full-chip RAM image using the parameter
words at `0x22010000` as shown in `UART.txt`. After verified restoration,
power-cycle with the saved compatible vendor SD OS.

UART restoration requires a working boot console. If corrupted SPI reaches
neither console, use a separately qualified external programmer or ROM rescue
method. SW2 USB rescue has been observed but SPI restoration through it remains
unqualified; this guide does not advertise that as an unbrick method.

Report exact source/run/RPM identities, original OS/MTD mapping, full readbacks,
both cold boots and restoration results to the repository owner. Do not send
private chip images or factory parameters.
