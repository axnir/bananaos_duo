#!/usr/bin/env python3
"""Scan ELF binaries for ARMv8.1 LSE atomics using a cross objdump.

Usage: check-lse.py OBJDUMP ELF [ELF...]
Fails non-zero and lists every offending file so checks never stop at one core.
"""
import re
import subprocess
import sys

LSE_RE = re.compile(
    r'\t(ldadd|stadd|ldclr|stclr|ldeor|steor|ldset|stset|ldsmax|stsmax|ldsmin|stsmin|ldumax|stumax|ldumin|stumin|swp|cas)[a-z]*\s'
)


def find_lse(objdump, path):
    listing = subprocess.check_output([objdump, '-d', str(path)], text=True)
    return [ln.strip() for ln in listing.splitlines() if LSE_RE.search(ln)]


def main():
    if len(sys.argv) < 3:
        raise SystemExit('usage: check-lse.py OBJDUMP ELF [ELF...]')
    objdump = sys.argv[1]
    failures = []
    for path in sys.argv[2:]:
        bad = find_lse(objdump, path)
        if bad:
            failures.append(f'{path}: {len(bad)} LSE instructions, e.g. {bad[:3]}')
    if failures:
        for line in failures:
            print('LSE CHECK FAILED: ' + line, file=sys.stderr)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
