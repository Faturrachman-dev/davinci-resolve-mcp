# Windows + DaVinci Resolve Free + Claude Desktop

Step-by-step setup for using this MCP from the **Claude desktop app** on a
Windows PC running the **free** edition of DaVinci Resolve. Verified end to end
on Windows 11 with Resolve **18.5.0b.20 Free** and Python 3.12: connect, import,
beat-cut planning, timeline building, DRT timeline copy, render.

The free edition blocks external scripting, so the server talks to Resolve
through the **in-app bridge**, a small script you start from Resolve's
Workspace ▸ Scripts menu. Everything stays on `127.0.0.1`.

## What you need

| Item | Notes |
|---|---|
| DaVinci Resolve Free **18.5 – 21.0.x** | 21.1+ Free removed Python from the Scripts menu (issue #203); the bridge cannot run there. |
| Python **3.12** (64-bit) from python.org | Tick "Add python.exe to PATH". Resolve's Scripts menu also needs a Python 3 installed this way to list `.py` scripts. |
| Git for Windows | To clone the repo. |
| ffmpeg on PATH | Optional; silence/level tools. |
| Claude desktop app | Windows build (Microsoft Store/MSIX or the claude.ai installer). |

## 1. Clone and install

PowerShell:

```powershell
cd $HOME
git clone https://github.com/Faturrachman-dev/davinci-resolve-mcp.git
cd davinci-resolve-mcp
py -3.12 install.py --clients claude-desktop
```

The installer creates `venv\`, finds Resolve, and writes the `davinci-resolve`
entry into Claude Desktop's config. It detects the MSIX location
(`%LOCALAPPDATA%\Packages\Claude_<id>\LocalCache\Roaming\Claude\claude_desktop_config.json`)
automatically.

On the free edition the installer's **Verify** step fails — that is expected.
It tries external scripting, which free blocks. On Resolve 18.x with Python 3.12
it reports `No module named 'imp'`; that is also harmless with the bridge. The
config is still written.

Optional extras for beat cutting (`edit_engine` `plan_beat_cuts`) and numeric
analysis — install into the **venv**, not your global Python:

```powershell
.\venv\Scripts\pip.exe install librosa numpy
```

## 2. Install the bridge into Resolve

```powershell
$env:PYTHONIOENCODING = "utf-8"
py -3.12 scripts\install_resolve_bridge.py
```

This copies `resolve_bridge` into both
`%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Utility` and
`%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility`, and
writes an auth token to `%USERPROFILE%\.config\davinci-resolve-mcp\bridge.json`.
Run it once per machine (again only after updating the repo).

## 3. Start the bridge (every Resolve session)

1. Start DaVinci Resolve (restart it once after step 2 so it re-scans scripts).
2. Open a project — the Scripts menu is empty in the Project Manager.
3. **Workspace ▸ Scripts ▸ resolve_bridge** — click **once**.

It listens on `127.0.0.1:49632` until Resolve quits. Both script folders list a
copy, so the menu may show it twice; clicking a second time prints
`WinError 10048` in the Console — harmless, the first one keeps serving.

If only `resolve_bridge_canary` appears, Resolve did not find a Python 3: install
Python from python.org (step "What you need") and restart Resolve.

## 4. Connect Claude Desktop

1. Fully quit Claude Desktop (tray icon ▸ Quit) and start it again — it reads
   the config only at startup.
2. **Settings ▸ Developer**: `davinci-resolve` should show as running.
3. In a chat, the tools menu lists `davinci-resolve`. Ask:
   *"Use davinci-resolve to show the current project and timeline."*

To edit the entry by hand: Settings ▸ Developer ▸ **Edit Config**. Shape:

```json
{
  "mcpServers": {
    "davinci-resolve": {
      "command": "C:\\Users\\<you>\\davinci-resolve-mcp\\venv\\Scripts\\python.exe",
      "args": ["C:\\Users\\<you>\\davinci-resolve-mcp\\src\\server.py"],
      "env": {
        "RESOLVE_SCRIPT_API": "C:\\ProgramData\\Blackmagic Design\\DaVinci Resolve\\Support\\Developer\\Scripting",
        "RESOLVE_SCRIPT_LIB": "C:\\Program Files\\Blackmagic Design\\DaVinci Resolve\\fusionscript.dll",
        "PYTHONPATH": "C:\\ProgramData\\Blackmagic Design\\DaVinci Resolve\\Support\\Developer\\Scripting\\Modules"
      }
    }
  }
}
```

**Work / Team / Enterprise accounts:** an organisation admin can disable local
MCP servers in Claude Desktop. If Settings ▸ Developer is missing or the server
never appears, ask the admin to allow local MCP servers.

**claude.ai in a browser / "custom connectors" do not apply.** Those need a
public HTTPS MCP endpoint; this server and the bridge are deliberately
localhost-only and must not be exposed to the internet.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Tools answer "not connected" | Bridge not started this session — step 3. |
| `plan_beat_cuts` "librosa is not installed" | Install extras into `venv` (step 1). |
| A tool hangs and nothing changes | Check Resolve for a modal dialog (e.g. frame-rate change on first import) and dismiss it. |
| `Unknown action` errors | Each tool lists its valid actions in the error; Claude retries with them. |

Log file: `logs\server.log` in the repo.

## Resolve 18.5 scripting limits (measured)

Missing on 18.5 beta: `Timeline.AddTrack`, `Timeline.DeleteClips`, TimelineItem
keyframe methods, clip speed get/set. Consequences:

- New timelines start with one video and one audio track; add tracks by hand
  before asking for multi-track layouts.
- Existing clips cannot be deleted or re-timed by script — rebuild instead.
- To copy a timeline exactly (speed ramps, transforms, adjustment clips), use
  `timeline export_timeline_checked` with format `DRT`, then
  `import_timeline_checked` — positional re-append cannot carry speed.
- Source frames are counted in the clip's own rate, fixed at import from the
  project rate. Set the project frame rate before importing media.

Resolve **21.0.4 Free** has most of these and is the newest build the bridge
supports.
