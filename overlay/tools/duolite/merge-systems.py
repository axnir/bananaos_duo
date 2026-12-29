#!/usr/bin/env python3
"""Merge Duo Lite's systems-extra.conf over upstream systems.conf.

Keeps upstream comments and section order, overrides matching keys in place,
appends new sections, and guarantees each [section] appears only once so strict
INI readers (configparser, data tools) and banana-ui never see conflicting shelves.
"""
import sys
from pathlib import Path


def parse(text):
    order = []
    sections = {}
    preamble = []
    current_id = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith('[') and line.endswith(']'):
            sid = line[1:-1].strip().lower()
            if sid not in sections:
                sections[sid] = []
                order.append(sid)
            current_id = sid
            continue
        if current_id is None:
            preamble.append(raw)
            continue
        sections[current_id].append(raw)
    return preamble, order, sections


def apply_override(base_lines, over_lines):
    keys = {}
    for idx, raw in enumerate(base_lines):
        s = raw.strip()
        if s and not s.startswith('#') and '=' in s:
            keys[s.split('=', 1)[0].strip().lower()] = idx
    for raw in over_lines:
        s = raw.strip()
        if not s or s.startswith('#'):
            continue
        key, value = s.split('=', 1)
        key, value = key.strip(), value.strip()
        if key.lower() in keys:
            base_lines[keys[key.lower()]] = f'{key} = {value}'
        else:
            keys[key.lower()] = len(base_lines)
            base_lines.append(f'{key} = {value}')
    return base_lines


def merge(image_text, extra_text):
    extra_preamble, extra_order, extra_secs = parse(extra_text)
    preamble, order, secs = parse(image_text)
    for sid in extra_order:
        if sid not in secs:
            order.append(sid)
            secs[sid] = []
        secs[sid] = apply_override(secs[sid], extra_secs[sid])
    out = [
        '# Duo Lite systems list: upstream systems.conf merged with board systems-extra.conf.',
        '# One section per system; per-key values below are overridden by board entries.',
    ]
    # Keep upstream's descriptive header comments (drop its generated-title lines only if replaced).
    for line in preamble:
        if line.startswith('#') and not line.startswith('# The systems list'):
            out.append(line)
    for sid in order:
        out.append('')
        out.append(f'[{sid}]')
        body = list(secs[sid])
        while body and not body[-1].strip():
            body.pop()
        out.extend(body)
    return '\n'.join(out) + '\n'


def main():
    if len(sys.argv) != 4:
        raise SystemExit('usage: merge-systems.py IMAGE_CONF EXTRA_CONF OUT_CONF')
    image_path, extra_path, out_path = map(Path, sys.argv[1:])
    image_text = image_path.read_text(encoding='utf-8')
    extra_text = extra_path.read_text(encoding='utf-8')
    result = merge(image_text, extra_text)
    out_path.write_text(result, encoding='utf-8')


if __name__ == '__main__':
    main()
