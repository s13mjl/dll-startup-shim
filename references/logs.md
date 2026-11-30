# Log locations

Read these before changing anything. The newest file is usually the current run.

## Unity

| Runtime | Path |
|---|---|
| Mono / IL2CPP (player) | `%USERPROFILE%\AppData\LocalLow\<Company>\<Product>\Player.log` |
| Previous run | same folder, `Player-prev.log` |
| Standalone build | `<game>\<Product>_Data\output_log.txt` (older versions) |

Unity writes the stack of every exception raised inside `Update`, so a per-frame exception shows as a repeating block. Measure log growth over 30 seconds before judging.

## Unreal Engine

| Kind | Path |
|---|---|
| Editor | `<Project>\Saved\Logs\<Project>.log` |
| Packaged | `%LOCALAPPDATA%\<Project>\Saved\Logs\<Project>.log` |
| Crash | `%LOCALAPPDATA%\<Project>\Saved\Crashes\` |

## Generic

| Source | How to get it |
|---|---|
| Stdout / stderr | launch from a console and redirect: `app.exe > run.log 2>&1` |
| Windows event log | `Get-WinEvent -LogName Application -MaxEvents 50` |
| DLL load trace | Process Monitor, filter `Operation is Load Image` and `Path contains <dll name>` |

## What to look for

- `failed`, `error`, `exception`, `not initialized`, `invalid` near the SDK name
- repeating identical stack blocks (per-frame throw)
- timestamps: a gap right after SDK init means a blocking wait
- the last line before exit identifies the failing subsystem

## Growth check

```powershell
$p = "<path to log>"
$a = (Get-Item $p).Length
Start-Sleep -Seconds 30
$b = (Get-Item $p).Length
"growth KB: {0:N1}" -f (($b - $a) / 1KB)
```

Under 50 KB per minute is healthy. Hundreds of KB means something throws every frame.