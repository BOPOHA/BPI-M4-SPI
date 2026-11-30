#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Render instruction transcripts. Do not execute their commands.
from html import escape
from pathlib import Path
import sys


def render(source):
    title = source.stem
    frames = []
    for line in source.read_text().splitlines():
        if line.startswith('# title: '):
            title = line[9:]
        elif line.startswith('# frame: '):
            frames.append((line[9:], []))
        elif frames:
            frames[-1][1].append(line)
    if not frames:
        raise ValueError('No transcript frames')
    for _, lines in frames:
        while lines and not lines[-1]:
            lines.pop()
        if len(lines) > 21 or any(len(line) > 110 for line in lines):
            raise ValueError('Transcript exceeds the terminal dimensions')
    groups = []
    for index, (label, lines) in enumerate(frames):
        rows = []
        for row, line in enumerate(lines):
            kind = 'note' if line.startswith('#') else 'text'
            if line.startswith('# Complete '):
                kind = 'success'
            rows.append(f'<text class="{kind}" x="24" y="{80 + row * 23}" '
                        f'xml:space="preserve">{escape(line)}</text>')
        groups.append(f'<g id="frame-{index}" class="frame" style="animation-delay:{index * 10}s">'
                      f'<text class="phase" x="1116" y="29" text-anchor="end">{escape(label)}</text>'
                      + '\n'.join(rows) + '</g>')
    duration = len(frames) * 10
    visible = 100 / len(frames)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="638"
viewBox="0 0 1140 638" role="img" aria-labelledby="title description">
<title id="title">{escape(title)}</title>
<desc id="description">Instruction walkthrough with condensed example output.
Commands are run manually. This is not a hardware recording.
Open the transcript for copyable commands. Hover to pause.
Reduced motion shows the first screen.</desc>
<style>
text {{font:16px 'DejaVu Sans Mono',ui-monospace,monospace;fill:#d5dfe8}}
.heading {{font-size:16px}} .phase,.footer {{font-size:12px;fill:#99aec0}}
.note {{fill:#99aec0}} .success {{fill:#83e3b7}}
.frame {{opacity:0;animation:show {duration}s steps(1,end) infinite}}
#frame-0 {{opacity:1}} svg:hover .frame {{animation-play-state:paused}}
@keyframes show {{0%{{opacity:1}} {visible:g}%,100%{{opacity:0}}}}
@media (prefers-reduced-motion:reduce) {{
.frame {{display:none;animation:none}} #frame-0 {{display:inline}}
}}
</style>
<rect width="1140" height="638" rx="10" fill="#101820"/>
<path d="M10 0H1130Q1140 0 1140 10V48H0V10Q0 0 10 0" fill="#1f2830"/>
<circle cx="23" cy="24" r="5.5" fill="#fa777b"/>
<circle cx="44" cy="24" r="5.5" fill="#f6ca7b"/>
<circle cx="65" cy="24" r="5.5" fill="#83dcb3"/>
<text class="heading" x="87" y="29">{escape(title)}</text>
{chr(10).join(groups)}
<path d="M24 599H1116" stroke="#26333e"/>
<text class="footer" x="24" y="625">Run commands manually. Read the transcript. No automatic reboot.</text>
</svg>
'''
    target = source.with_suffix('.svg')
    target.write_text(svg)
    print(f'{target.name}: {len(frames)} screens')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit('Usage: render-svg.py TRANSCRIPT.txt ...')
    for name in sys.argv[1:]:
        render(Path(name))
