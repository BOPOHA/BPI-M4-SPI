# SPI instruction animations

The transcripts contain manual commands and condensed example output.
They do not record hardware tests.

- `spi-flash.txt`: BOPOHA update, vendor loader download, and exact rollback.
- `armbian-update.txt`: RPM extraction and installation from vendor-booted Armbian.

Regenerate the SVG files after changing a transcript:

```sh
python3 docs/demo/render-svg.py docs/demo/spi-flash.txt docs/demo/armbian-update.txt
```

The renderer uses Python standard libraries. It does not execute the commands.
Open an SVG directly and hover to pause. Reduced motion shows the first screen.
Read the transcript for copyable commands.
