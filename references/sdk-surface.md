# Client SDK surface reference

Use this to fill the keyword list for `pe_probe.py --keywords <file>`.

## Common client DLLs

| DLL | Ecosystem |
|---|---|
| `steam_api64.dll` / `steam_api.dll` | Steamworks (native) |
| `steamclient64.dll` | Steam client IPC layer |
| `EOSSDK-Win64-Shipping.dll` | Epic Online Services |
| `Galaxy64.dll` | GOG Galaxy |
| `uplay_r1_loader64.dll` | Ubisoft Connect |
| `xlive.dll` / `xlive64.dll` | Games for Windows Live |
| `EpicOnlineServices.dll` | EOS wrapper builds |
| `steamworks_native.dll` | Steamworks SDK newer layout |

## Symbol prefixes worth probing

```
SteamAPI_
SteamInternal_
SteamUser_
SteamApps_
SteamFriends_
SteamUtils_
SteamNetworking
SteamMatchmaking
EOS_
EOS_Platform_
EOS_Connect_
Galaxy_
```

## Lifecycle entry points

Most SDKs expose the same four-stage shape. Locate them in this order:

1. **Transfer / restart** — "launch me through the client" check. Returns a bool; true means the host process should quit.
2. **Init / connect** — global initialization. Returns success or an error enum.
3. **Interface accessors** — per-subsystem getters, usually cached by the language wrapper in a static field.
4. **Callback pump** — a per-frame function that drains SDK callbacks. Its dispatcher is often created inside init.

## Wrapper-specific caching traps

| Wrapper | What it caches | Consequence if skipped |
|---|---|---|
| Steamworks.NET | `CSteamAPIContext` static struct, one field per interface | `InvalidOperationException: Steamworks is not initialized` on every getter |
| Steamworks.NET | `CallbackDispatcher` singleton, built during init | `Callback dispatcher is not initialized` every frame |
| Facepunch.Steamworks | `SteamClient` / `SteamServer` singletons | null reference on first access |
| EOS SDK | `EOS_HPlatform` handle | every `EOS_*` call returns `EOS_InvalidParameters` |

Practical rule: make init run its full body. Returning success from the top of init without executing it leaves those caches empty.

## Export forwarding template

```cpp
// shim: export the same name, forward to the renamed original
static HMODULE g_orig;
static FARPROC  g_fn;

extern "C" __declspec(dllexport) int SteamAPI_RestartAppIfNecessary(unsigned appid)
{
    return 0;                    // intercepted
}

extern "C" __declspec(dllexport) void* SomePassthrough(void* a)
{
    if (!g_orig) g_orig = LoadLibraryW(L"steam_api64_orig.dll");
    if (!g_fn)   g_fn   = GetProcAddress(g_orig, "SomePassthrough");
    return g_fn ? ((void*(*)(void*))g_fn)(a) : nullptr;
}
```

Generate the full export list first with `make_def.py`, otherwise the linker drops names the host resolves dynamically.

## RVA conversion

```
file_offset = section.PointerToRawData + (rva - section.VirtualAddress)
```

`rva_patch.py` does this and refuses to write when the expected bytes do not match, which is the guard against acting on a different build.

## Patch shapes

| Goal | Bytes | Note |
|---|---|---|
| Neutralize a 5-byte `call` rel32 | `33 C0 90 90 90` | `eax = 0`, keeps alignment |
| Force a bool function to succeed | `B0 01 C3` | `mov al,1 ; ret` |
| Skip a conditional jump | `90 90` over `74 xx` / `75 xx` | only when the following block is not needed |
| Return zero form | `31 C0 C3` | `xor eax,eax ; ret` |

Change one site per build, verify, then continue.