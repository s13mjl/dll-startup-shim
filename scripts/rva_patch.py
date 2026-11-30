#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Patch bytes at a PE RVA, with mandatory original-byte verification.

Usage:
    python rva_patch.py <file> <rva> <hex> [--expect <hex>] [--restore] [--tag orig]

Examples:
    python rva_patch.py GameAssembly.dll 0x54A570 B001C3 --expect 4C8BDC49895B08
    python rva_patch.py GameAssembly.dll 0x54A570 --restore

Rules:
    * the first write creates <file>.<tag> as a read-only baseline copy
    * --expect is required unless --force is given
    * --restore copies the baseline back and leaves it in place
"""
import sys, os, shutil, argparse, hashlib

try:
    import pefile
except ImportError:
    sys.stderr.write("pefile is required: python -m pip install pefile\n")
    raise SystemExit(2)


def rva_to_offset(pe, rva):
    for section in pe.sections:
        start = section.VirtualAddress
        size = max(section.Misc_VirtualSize, section.SizeOfRawData)
        if start <= rva < start + size:
            return section.PointerToRawData + (rva - start)
    raise ValueError("RVA 0x%X is not inside any section" % rva)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("rva", nargs="?", default="")
    ap.add_argument("hex_bytes", nargs="?", default="")
    ap.add_argument("--expect", default="")
    ap.add_argument("--restore", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--tag", default="orig")
    args = ap.parse_args()

    target = os.path.abspath(args.file)
    backup = "%s.%s" % (target, args.tag)
    if not os.path.isfile(target):
        sys.stderr.write("file not found: %s\n" % target)
        return 2

    if args.restore:
        if not os.path.isfile(backup):
            sys.stderr.write("baseline not found: %s\n" % backup)
            return 2
        shutil.copy2(backup, target)
        print("restored :", target)
        print("from     :", backup)
        print("sha256   :", sha256(target))
        return 0

    if not args.rva or not args.hex_bytes:
        sys.stderr.write("need <rva> and <hex>\n")
        return 2

    rva = int(args.rva, 0)
    new_bytes = bytes.fromhex(args.hex_bytes)
    expect = bytes.fromhex(args.expect) if args.expect else b""
    if not expect and not args.force:
        sys.stderr.write("refusing to write without --expect (or pass --force)\n")
        return 2

    pe = pefile.PE(target, fast_load=True)
    offset = rva_to_offset(pe, rva)

    read_len = max(len(new_bytes), len(expect))
    with open(target, "rb") as f:
        f.seek(offset)
        head = f.read(read_len)
    old_bytes = head[:len(new_bytes)]

    print("file     :", target)
    print("rva      : 0x%X -> offset 0x%X" % (rva, offset))
    print("old      :", old_bytes.hex().upper())
    print("new      :", new_bytes.hex().upper())

    if expect and head[:len(expect)] != expect:
        sys.stderr.write("expect mismatch: want %s, found %s -- aborted\n"
                         % (expect.hex().upper(), head[:len(expect)].hex().upper()))
        return 3

    if not os.path.isfile(backup):
        shutil.copy2(target, backup)
        print("baseline :", backup)
    else:
        print("baseline : exists, kept")

    with open(target, "r+b") as f:
        f.seek(offset)
        f.write(new_bytes)
        f.flush()
        os.fsync(f.fileno())

    with open(target, "rb") as f:
        f.seek(offset)
        check = f.read(len(new_bytes))
    if check != new_bytes:
        sys.stderr.write("write verification failed\n")
        return 4

    print("verify   : OK")
    print("sha256   :", sha256(target))
    return 0


if __name__ == "__main__":
    sys.exit(main())