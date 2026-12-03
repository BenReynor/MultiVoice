"""Discover downloaded Piper models and the local Piper executable."""
import os
import shutil
from pathlib import Path

import platform_utils


def data_dir():
    home = Path.home()
    if platform_utils.IS_WIN:
        base = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    return base / "MultiVoice" / "piper"


def is_model(model):
    return (model.suffix == ".onnx" and model.is_file()
            and model.with_suffix(".onnx.json").is_file())


def installed_models():
    voices = data_dir() / "voices"
    models = (*voices.glob("*.onnx"), *voices.glob("*/*.onnx"))
    return sorted((model for model in models if is_model(model)),
                  key=lambda model: (model.stem.casefold(), str(model)))


def executable():
    name = "piper.exe" if platform_utils.IS_WIN else "piper"
    bundled = data_dir() / "runtime" / "piper" / name
    return str(bundled) if bundled.is_file() else shutil.which(name)
