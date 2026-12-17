# CADView v0.3

FreeCAD + local LLM-based natural-language CAD viewer and generator.
Runs entirely locally with no API costs. Copy this folder to another Windows PC
and run it as-is.

License: MIT (original code); bundled components retain their own licenses.
See `LICENSE`.

> **See the [User Guide](사용법.md) for operating instructions.**
> This README is for folder structure and technical reference.

## v0.2 Highlights

- **Three-panel layout** (`1024×768` compatible, `F11` fullscreen)
- **Lightweight isometric wireframe preview**: immediately displays a CAD file
  summary and drawing bounds, even without an LLM server
- **15 languages, 5 themes, and 8px rounded buttons**
  (Dark, Node Aurora, Warm Charcoal, Sepia, and Light)
- **Windowless launch (`Start_GUI.vbs`) and file logging in `logs/`**;
  50ms port detection enables startup in 1–2 seconds

## Folder Structure

```text
CADView/
  main.py                 GUI entry point
  requirements.txt        pip dependencies (PyQt6, requests)
  core/
    config.py             path, port, and other settings
    llm_client.py         calls the local llama-server
    freecad_bridge.py     runs FreeCADCmd and handles its results
  gui/
    main_window.py        PyQt6 main window
  freecad_macro/
    build_from_json.py    build script run by FreeCADCmd
  scripts/
    start_llm_server.bat   starts the local LLM server
    start_freecad_gui.bat  launches portable FreeCAD with the FreeCAD AI add-on
    prepare_usb.bat        (development PC only) populates llm/ and freecad/
  llm/                     llama-server.exe and model files
  FreeCAD_<version>-Windows-x86_64.../  portable FreeCAD installation
  freecad_user/Mod/freecad-ai/          FreeCAD AI add-on
                            (loaded with --module-path; does not use %APPDATA%)
```

## Standalone Windows Application

Download `CADView.exe` from [Releases](https://github.com/p78349-crypto/-CADView.FreeCAD/releases) and run it directly. No Python installation or pip dependencies are required.
- Settings (`settings.json`), `logs\`, and `output\` are saved next to the executable.
- Portable FreeCAD (`FreeCAD_1.1.3-Windows-x86_64-py311\bin\FreeCADCmd.exe` or installed FreeCAD) and `llm\` remain optional external folders placed next to the executable when needed.

## Two Ways to Use CADView

1. **FreeCAD AI add-on (recommended)**: Run
   `scripts\start_freecad_gui.bat` to launch portable FreeCAD with the
   "FreeCAD AI" workbench. In Preferences → FreeCAD AI, set Provider to
   `Custom` and set Base URL to `http://127.0.0.1:8038/v1` (existing local
   models) or `http://127.0.0.1:8090/v1` (CADView-specific FunctionGemma)
   to create CAD models from natural-language prompts in the chat window.
2. **CADView GUI (for headless automation)**: Follow the Preparation and
   Run sections below, then run `python main.py`. It invokes FreeCADCmd.exe
   indirectly to quickly create simple shapes such as boxes and cylinders.

## Preparation (First-Time Setup)

1. Download the **portable 7z build (not the installer)** from the official
   FreeCAD GitHub Releases page, extract it, and place the folder in this
   project root. It must contain `bin\FreeCADCmd.exe`.
2. Run
   `scripts\prepare_usb.bat <llama-server build folder> <model .gguf path>`
   to copy the server and model into `llm\`.
3. Create a virtual environment and install the Python dependencies:
   ```bat
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```

Because CADView uses portable FreeCAD, **FreeCAD does not need to be
installed on the target PC**; copy the folder as-is.

## Run

1. Start the local model server with `scripts\start_llm_server.bat`.
2. Launch the GUI with `python main.py`.
3. Enter a natural-language description of the shape you want, for example:
   "Create a plate 120 mm long and 10 mm thick."
4. The generated FreeCAD document (`.FCStd`) is saved in `output\`.

## Transfer to Another PC (USB Distribution)

Copy the entire `CADView` folder. Since the server and model are already in
`llm\` and portable FreeCAD is in the project root, the target PC only needs
Python and a virtual environment.

## Credits

The vision and chat workbench uses
[ghbalf/freecad-ai](https://github.com/ghbalf/freecad-ai) (LGPL-2.1).
CADView itself is a lightweight wrapper and GUI that connects this add-on,
portable FreeCAD, and a local llama.cpp server.

## Coding Conventions

- Keep each file at or below 300 lines and each line at or below 80 characters.
- Split modules by feature.
- Add a dated entry to `work_log\` when work is completed.
- Use PyQt6 for the GUI.
