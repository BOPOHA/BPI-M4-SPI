New source code in this repository is licensed under GPL-2.0-or-later unless
its file states otherwise. Retained GPL-2.0-only files remain GPL-2.0-only.
See [licenses/GPL-2.0.txt](licenses/GPL-2.0.txt) and
[docs/PROVENANCE.md](docs/PROVENANCE.md) for source attribution.

The pinned U-Boot sources retain their individual GPL, LGPL, BSD, Zlib,
eCos and LZMA SDK terms. The firmware RPM includes the relevant upstream
license texts, exceptions and component copyright notices. Its source RPM
contains the complete pinned U-Boot/BSP archives, patches and build sources.
Build-only packing programs use dynamically linked distribution OpenSSL;
they are not shipped in the firmware RPM.

The vendor ARM/MIPS ROM and encrypted FSBL blobs have unresolved separate
redistribution terms, recorded as LicenseRef-Realtek-Firmware in the SPEC.
Their presence in a public BSP does not establish permission to redistribute
them. This repository's GPL license does not license those blobs. See
[docs/PROVENANCE.md](docs/PROVENANCE.md) for the exact pinned inputs.
