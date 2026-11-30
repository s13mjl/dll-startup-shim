# dll-startup-shim

A procedural skill for agent runtimes. It turns one class of binary task into a fixed, verifiable sequence: make an executable start reliably when its external client SDK DLL is proxied, replaced, or patched.

`SKILL.md` is the procedure. `scripts/` holds three deterministic helpers. Nothing here is a library or a build system.

## What the procedure covers

- enumerate how a program reaches its client SDK DLL — direct imports, delay imports, string references
- locate the two call sites that decide startup behaviour: the transfer/restart check and the initialization entry
- choose exactly one intervention layer — proxy forwarding, full replacement, or a single call-site patch
- build, verify against runtime logs, and record every changed byte

Every step has an exit condition. The procedure forbids advancing until the condition holds, and forbids writing to a target file without a read-only baseline copy.

## Layout

```
dll-startup-shim/
├── SKILL.md
├── scripts/
│   ├── pe_probe.py     enumerate imports, exports and string hits of PE files
│   ├── make_def.py     generate a .def that mirrors a DLL export table
│   └── rva_patch.py    patch bytes at an RVA with a mandatory expect check
└── references/
    ├── logs.md         where runtimes write logs, how to judge log growth
    └── sdk-surface.md  common client DLLs, symbol prefixes, wrapper caching traps
```

## Requirements

- Python 3.8+ with `pefile`, for the scripts
- MSVC x64 only when building a replacement DLL (`cl /LD /MT /EHsc ... /DEF:...`)
- Windows for end-to-end use; the Python helpers also run elsewhere for PE parsing

## Usage

```
python scripts/pe_probe.py <file_or_dir> --keywords <keyword_file>
python scripts/make_def.py <source.dll> --out out.def [--stub]
python scripts/rva_patch.py <file> <rva> <hex> --expect <old_hex>
python scripts/rva_patch.py <file> <rva> --restore
```

`rva_patch.py` refuses to write without `--expect`, keeps the first copy as `<file>.orig`, and verifies the write afterwards. `--restore` copies that baseline back.

## Install

Drop the folder into the skills directory your agent product reads:

- project scope — `<workspace>/.trae/skills/dll-startup-shim/`
- global scope — `~/.trae/skills/dll-startup-shim/` (CN edition uses `~/.trae-cn/skills/`)

Keep the directory name `dll-startup-shim`; the frontmatter `name` matches it.

## Design rules

- one change at a time, verify after each
- a byte mismatch means a different build — stop, do not guess offsets
- the `.orig` baseline is read-only
- export count must match the original DLL exactly
- claim success only after three consistent runs

## License

MIT