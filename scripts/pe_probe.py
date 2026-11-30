#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Enumerate the client-SDK surface of PE files.

Usage:
    python pe_probe.py <file_or_dir> [--keywords steam_api64,RestartApp] [--max-symbols 40]

Output blocks per file:
    file / machine / size / sha256
    imports (dll -> count, first N names)
    delay imports
    exports (count + first N names)
    string hits (keyword -> count, first offsets)
"""
import sys, os, re, hashlib, struct, argparse

try:
    import pefile
except ImportError:
    sys.stderr.write("pefile is required: python -m pip install pefile\n")
    raise SystemExit(2)

PE_EXT = (".exe", ".dll", ".sys", ".ocx", ".node", ".so")


def sha256(path, chunk=1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def collect_files(target):
    if os.path.isfile(target):
        return [target]
    out = []
    for root, _dirs, files in os.walk(target):
        for name in files:
            if name.lower().endswith(PE_EXT):
                out.append(os.path.join(root, name))
    return sorted(out)


_STRING_RE = re.compile(rb"[\x20-\x7e]{5,200}")


def ascii_strings(data):
    """Yield (offset, text) for printable ASCII runs."""
    for match in _STRING_RE.finditer(data):
        yield match.start(), match.group().decode("ascii", "replace")


def probe(path, keywords, max_symbols):
    print("=" * 78)
    print("file    :", path)
    try:
        pe = pefile.PE(path, fast_load=True)
    except Exception as exc:
        print("error   :", exc)
        return
    pe.parse_data_directories(directories=[
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"],
    ])
    print("machine : 0x%04X" % pe.FILE_HEADER.Machine)
    print("size    :", os.path.getsize(path))
    print("sha256  :", sha256(path))

    for attr, label in (("DIRECTORY_ENTRY_IMPORT", "imports"),
                        ("DIRECTORY_ENTRY_DELAY_IMPORT", "delay-imports")):
        entries = getattr(pe, attr, None) or []
        if not entries:
            print("%s: (none)" % label)
            continue
        print("%s:" % label)
        for entry in entries:
            names = []
            for imp in entry.imports:
                names.append(imp.name.decode("ascii", "replace") if imp.name else "ord_%d" % imp.ordinal)
            print("  %s  count=%d" % (entry.dll.decode("ascii", "replace"), len(names)))
            for n in names[:max_symbols]:
                print("    ", n)

    exports = getattr(pe, "DIRECTORY_ENTRY_EXPORT", None)
    if exports and exports.symbols:
        names = [(s.ordinal, s.name.decode("ascii", "replace") if s.name else "ord_%d" % s.ordinal)
                 for s in exports.symbols]
        print("exports: count=%d" % len(names))
        for ordinal, name in names[:max_symbols]:
            print("    %4d  %s" % (ordinal, name))
        if len(names) > max_symbols:
            print("    ... (%d more)" % (len(names) - max_symbols))
    else:
        print("exports: (none)")

    if keywords:
        with open(path, "rb") as f:
            data = f.read()
        hits = {}
        lower_keywords = [k.lower() for k in keywords]
        for offset, text in ascii_strings(data):
            low = text.lower()
            for kw in lower_keywords:
                if kw in low:
                    hits.setdefault(kw, []).append((offset, text[:120]))
        print("string-hits:")
        if not hits:
            print("  (none)")
        for kw, items in sorted(hits.items()):
            print("  %-24s count=%d" % (kw, len(items)))
            for offset, text in items[:5]:
                print("      0x%08X  %s" % (offset, text))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--keywords", default="",
                    help="comma separated substrings, or path to a file with one keyword per line")
    ap.add_argument("--max-symbols", type=int, default=40)
    args = ap.parse_args()

    keywords = []
    if args.keywords:
        if os.path.isfile(args.keywords):
            with open(args.keywords, encoding="utf-8") as f:
                keywords = [ln.strip() for ln in f if ln.strip() and not ln.startswith("#")]
        else:
            keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]

    files = collect_files(args.target)
    if not files:
        print("no PE files under", args.target)
        return 1
    for path in files:
        probe(path, keywords, args.max_symbols)
    return 0


if __name__ == "__main__":
    sys.exit(main())