# SPI installation and rollback

Use the original BPI-M4 / RTD1395, a confirmed 1 GiB or 2 GiB RAM size and the
qualified COPR kernel MTD driver. The RPM supplies both firmware variants.
The user runs privileged commands manually in an existing board administrator
terminal. Nothing requests privileges or automatically flashes/reboots.

## Install the RPM and inspect

The user enables the COPR repository once and installs the package:

```sh
dnf copr enable vorona/bpi-m4
dnf install bpi-m4-spi
rpm -q bpi-m4-spi
rpm -V bpi-m4-spi
cat /usr/lib/bpi-m4/spi/2GB/build-info
cat /proc/mtd
```

Use `1GB` for a confirmed 1 GiB board. Record the exact successful COPR build,
RPM version and source revision. Installing or upgrading the RPM only stages
files. The package uses distribution `mtd-utils`, not a bundled MTD flasher;
the native image helper only opens regular files. No Python is needed on the
board. The kernel must supply the boot NOR interface; the 40-pin header SPI
controller and Linux eMMC support cannot provide it.

The command discovers the unique whole-chip `bpi-m4-boot-nor` character device
and verifies its controller, JEDEC ID, capacity, erase size and sysfs/device
numbers. Never select `/dev/mtdblock*` or `/dev/mmcblk*`, and never assume an
MTD number. Preserve normal restricted device permissions.

The development board's read-only qualification on 2026-11-30 was:

| Property | Observed value |
| --- | --- |
| Kernel | `7.3.5-bpi_m4_fc_p14_media.r14.55a3836da892` |
| NOR | Winbond W25Q128, JEDEC `ef4018` (vendor `00ef4018`) |
| `/proc/mtd` | `mtd0: 01000000 00001000 "bpi-m4-boot-nor"` |
| Character devices | `/dev/mtd0` 90:0; `/dev/mtd0ro` 90:1 |
| Sysfs | `/sys/devices/platform/soc@0/9801a800.flash-controller/mtd/mtd0` |
| Driver | `rtd1395-sfc` |
| Geometry | 16,777,216 bytes; 4,096-byte erase; writesize 1 |
| Flags and permissions | `0xc00`; root:root `0600` |
| Two complete captures | 16,777,216 bytes each; 22.1623/22.0502 seconds |
| Both SHA256s | `f7ae1a4130351fa77f7828e65b549370ef221135a59a8153ef130429da8ba651` |

Private captures remain on the board at `/var/tmp/bpi-m4-nor-user-r14`.
The [kernel hardware report](https://github.com/BOPOHA/BPI-M4-COPR/blob/main/docs/SPI-NOR.md)
contains the controller audit and boot evidence. The subsequent reboot also
preserved SD root, Ethernet, four CPUs, Media reservations and eMMC RW mount.
HDMI/audio were not requalified. Matching reads establish read support only;
Linux erase/program and rollback remain unqualified.

## Prepare without writing NOR

The RPM must already be installed: it supplies the native helper and firmware.
Use persistent SD storage with at least 128 MiB free and a new directory. The
user can download the Bash entry point from the exact revision recorded by
that RPM, verify it matches the installed copy, then run preparation:

```sh
revision=$(awk -F= '$1 == "revision" {print $2}' /usr/lib/bpi-m4/spi/2GB/build-info)
curl -fL "https://raw.githubusercontent.com/BOPOHA/BPI-M4-SPI/${revision}/scripts/bpi-m4-spi" -o bpi-m4-spi
cmp bpi-m4-spi /usr/sbin/bpi-m4-spi
bash ./bpi-m4-spi prepare 2 /var/lib/bpi-m4-spi/user-update
cat /var/lib/bpi-m4-spi/user-update/discovery.txt
cat /var/lib/bpi-m4-spi/user-update/stage/SPAN
(cd /var/lib/bpi-m4-spi/user-update/stage; sha256sum --check --strict SHA256SUMS)
```

Stop if download or comparison fails. Use `1GB` and `prepare 1` on a confirmed
1 GiB board. Alternatively, run the installed command directly:
`bpi-m4-spi prepare 2 /var/lib/bpi-m4-spi/user-update`.

Preparation verifies the installed RPM, reads the entire chip twice and
requires matching captures. The helper verifies the encrypted vendor header
and digest, the selected RAM's exact DDR record and retained FSBL. It overlays
only the new header/payload, retaining the installed ROM/parameters below
`0x30800`, all bytes beyond the candidate, and factory data from `0x200000`.
An unsupported header, different DDR/FSBL, truncated input or factory overlap
stops preparation. Full originals/targets are stored privately with mode 0600.

`stage/SPAN` contains decimal offset and byte count rounded to the actual
erase geometry, derived from the actual changed bytes. A larger or smaller
loader has its own range; never reuse a historical span. The first changed
sector can contain parameter bytes before `0x30800`; those bytes are restored
from the original image when that sector is rewritten. There is no atomic
update guarantee if power fails during an erase/program.

Keep the entire private preparation directory and a verified copy on another
device. Do not publish full-chip captures or factory data. Retain a working
SD system, compatible original vendor SD card and the qualified UART recovery
set before beginning write qualification. If the current image is already a
modern loader, it cannot supply the original vendor RAM writer; use the saved
original capture/recovery set. The development board's historical private set
is `~/.local/share/bpi-m4/spi-backups/2026-11-27/modes-update/` on the host.

## Manual programming and rollback

Start hardware write qualification only after reviewing the read-only stage
and verifying recovery access, with stable power and UART connected. The user
runs the exact command printed by preparation:

```sh
bpi-m4-spi apply /var/lib/bpi-m4-spi/user-update/stage
```

It verifies the stage with `sha256sum`, rechecks protected ranges and DDR/FSBL,
reads the complete physical chip twice and requires baseline equality. A chip
already equal to the target is a no-op. A changed baseline stops without
programming. It calls `flashcp -p -v` to program only differing erase blocks,
then reads and compares all 16 MiB. Never use ordinary `flashcp` without `-p`,
`flashcp -A`, or the RPM's partial `boot.bin` directly on a whole chip.

On a detected failure it attempts to restore the complete original with
`flashcp -p` and verifies full readback. Status 2 means the update failed but
restoration verified; status 3 means restoration failed. Keep power on and the
console available after either failure. A restoration attempt cannot protect
against power loss or a kernel crash; it is not automatic failed-boot rollback.
No command reboots the board.

To prepare intentional rollback, retain the original update stage and create
a new directory from fresh complete captures:

```sh
bpi-m4-spi rollback /var/lib/bpi-m4-spi/user-update/stage \
  /var/lib/bpi-m4-spi/user-rollback
bpi-m4-spi apply /var/lib/bpi-m4-spi/user-rollback/stage
```

Review the new stage before apply. It rejects changed ROM/parameter/factory
areas or DDR/FSBL. After complete verification the user shuts down Linux,
disconnects power for at least five seconds and selects the appropriate SD OS:
modern ext4/extlinux for the new loader, compatible vendor SD for restoration.
SW2=0 is normal SPI boot. Record each UART cold boot and Linux checks:

```sh
uname -r
cat /sys/devices/system/cpu/online
free -h
findmnt -no SOURCE,FSTYPE,OPTIONS /
findmnt /mnt/emmc
nmcli device status
```

Require one U-Boot banner containing `BOPOHA/BPI-M4-SPI`, the RPM source revision
and `COPR vorona/bpi-m4`, the expected extlinux bundle, four CPUs, correct RAM,
RW SD root and working DHCP/SSH. Exercise both Server and Media handoff and
preserve the existing Linux eMMC behavior. SPI-side eMMC boot is not implemented.

## UART recovery

Earlier manual UART updates and cold boots succeeded on the 2 GiB development
board; they qualify those historical artifacts, not this RPM or the Linux
updater. The [pinned UART procedure and evidence](https://github.com/BOPOHA/BPI-M4-fc/blob/ab5375ceb78cdb83a8fc3d87257f866a81a5d35d/docs/SPI-UPDATE.md)
remain available. Do not replace an actual captured writer with an SDK build.

Preparation extracts a recognized original `U-Boot 2015.07`/`rtkspi` component
when available and patches the 76-byte RAM handoff to its exact length.
`recovery/` contains the 88-byte CRC helper, available private writer/handoff,
standard checksums and exact `RAM-HANDOFF.txt`/`UART-RAM.txt` commands for this
stage. No original vendor writer is invented if the current NOR is modern.
Copy the staged chip images and helpers to the actual SD recovery path and
verify every size/hash before entering a writer. The generated erase, blank
check, full readback and restoration commands are instructions, never executed
by preparation.

At original vendor U-Boot, disable caches and load files from the actual legacy
FAT partition; require filesizes `1000000`, `1000000`, `58` respectively:

```text
base 0
icache off
dcache off
fatload sd 0:1 0x24000000 ORIGINAL.BIN
printenv filesize
fatload sd 0:1 0x26000000 TARGET.BIN
printenv filesize
fatload sd 0:1 0x22000000 SPICRC.BIN
printenv filesize
md.l 0x22000000 0x16
```

Require all 22 CRC-helper words:

```text
22000000: d2a44027 b94004e0 b94008e1 12800002
22000010: 52906403 72bdb703 34000181 38401404
22000020: 4a040042 52800105 12000046 53017c42
22000030: 34000046 4a030042 710004a5 54ffff61
22000040: 71000421 54fffec1 2a2203e2 b90000e2
22000050: d2800000 d65f03c0
```

Then follow this stage's `UART-RAM.txt` one command at a time. At modern U-Boot,
use `RAM-HANDOFF.txt` to load writer/handoff/helper at
`0x20000000`/`0x21000000`/`0x22000000` and original/target at
`0x24000000`/`0x26000000`, check sizes/SHA256, disable caches and enter the
vendor writer with `go 0x21000000`. Use the observed SD partition/path.
If extraction found no writer, use the existing privately saved qualified set
and these fresh stage images; verify its hashes against its original report.

Require whole-chip baseline equality before erase, complete blank span before
write, and complete target equality/CRC afterwards. On failure keep power on,
restore the same span from the original RAM image and require full-chip
original equality/CRC before power-off. If neither bootloader console starts,
UART recovery is unavailable. SW2 USB rescue has been observed but SPI
restoration through it remains unqualified; a separately qualified programmer
or ROM rescue route is required for that failure case.

## Qualification record

Local refactor checks: 15 regressions passed, including real board callbacks,
image format/bounds, private recovery extraction, native `mtd-utils` delegation,
no-op/stale-baseline checks, simulated write/readback faults and restoration.
The SPEC parses and pinned source archives match their SHA256s. Both RAM
variants' headers and complete regions match the rebuilt vendor binder in
local synthetic packing checks. Published COPR RPMs must pass both native
firmware builds, these regressions, ELF/mailbox/configuration checks, DDR/FSBL
records and 12 SHA, 8 AES and 3 RSA reference comparisons. Verify the selected
[COPR build](https://copr.fedorainfracloud.org/coprs/vorona/bpi-m4/builds/)
status and logs before installation.

Remaining hardware work: read-only preparation with the installed RPM; Linux
erase/program correctness, timeouts/error reporting, full-chip target readback;
manual original restoration/readback; new-loader and original-loader cold boots;
new banner on UART; Server/Media, SD/eMMC and networking regressions. Fault-test
simulations are software evidence, not hardware failure-recovery qualification.
Report exact RPM/COPR/source identities and public logs, keeping captures private.
Historical build results are retained in [the previous validation record](https://github.com/BOPOHA/BPI-M4-SPI/blob/f5af217/docs/validation.json).
