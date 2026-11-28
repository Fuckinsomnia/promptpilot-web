from __future__ import annotations

import subprocess
import sys


def copy_to_clipboard(text: str) -> None:
    if sys.platform == "win32":
        candidates = (("clip.exe", []),)
    elif sys.platform == "darwin":
        candidates = (("pbcopy", []),)
    else:
        candidates = (
            ("wl-copy", []),
            ("xclip", ["-selection", "clipboard"]),
            ("xsel", ["--clipboard", "--input"]),
        )

    last_error = "No supported clipboard command was found."
    for command, args in candidates:
        try:
            result = subprocess.run(
                [command, *args],
                input=text,
                text=True,
                capture_output=True,
                check=False,
            )
        except FileNotFoundError:
            continue
        except OSError as error:
            last_error = str(error)
            continue
        if result.returncode == 0:
            return
        last_error = result.stderr.strip() or f"{command} exited with status {result.returncode}"
    raise RuntimeError(f"Clipboard copy failed: {last_error}")
