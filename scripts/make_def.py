#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate a .def export file that mirrors an existing DLL.

Usage:
    python make_def.py <source.dll> [--out steam_api64.def] [--stub] [--stub-name Stub0]

Without --stub every export is listed under its own name (for a shim that
implements them). With --stub every export is aliased to one generic
implementation, useful as a starting point for a full replacement.
"""
import sys, os, argparse

try:
    import pefile
except ImportError:
    sys.stderr.write("pefile is required: python -m pip install pefile\n")
    raise SystemExit(2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("--out", default="")
    ap.add_argument("--stub", action="store_true")
    ap.add_argument("--stub-name", default="Stub0")
    ap.add_argument("--library-name", default="")
    args = ap.parse_args()

    pe = pefile.PE(args.source, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
    entry = getattr(pe, "DIRECTORY_ENTRY_EXPORT", None)
    if not entry or not entry.symbols:
        sys.stderr.write("no exports found in %s\n" % args.source)
        return 2

    names = []
    for sym in entry.symbols:
        if sym.name:
            names.append(sym.name.decode("ascii", "replace"))
        else:
            names.append("ord_%d" % sym.ordinal)

    out = args.out or (os.path.splitext(os.path.basename(args.source))[0] + ".def")
    library = args.library_name or os.path.splitext(os.path.basename(args.source))[0]

    lines = ["LIBRARY %s" % library, "EXPORTS"]
    if args.stub:
        lines.append("    %s" % args.stub_name)
        for name in names:
            if name == args.stub_name:
                continue
            lines.append("    %s=%s" % (name, args.stub_name))
    else:
        for name in names:
            lines.append("    %s" % name)

    with open(out, "w", encoding="ascii", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")

    print("source   :", args.source)
    print("exports  :", len(names))
    print("mode     :", "stub-alias -> %s" % args.stub_name if args.stub else "named")
    print("written  :", os.path.abspath(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())