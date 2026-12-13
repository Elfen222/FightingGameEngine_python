"""Shared sound preset discovery and path resolution for the game and editor."""
from pathlib import Path

SOUND_SUFFIXES = {".wav", ".ogg"}


def sound_directory(preset: str, characters_dir: Path, common_dir: Path,
                    character: str, motion: str) -> tuple[Path, str]:
    if preset.startswith("common:"):
        return common_dir, preset[len("common:"):]
    if preset.startswith("motion:"):
        if not motion:
            raise ValueError("モーション音にはモーション名が必要です")
        return characters_dir / character / "motions" / motion / "sounds", preset[len("motion:"):]
    # Keep existing PlaySound("swing.wav") assets compatible.
    return characters_dir / character / "sounds", preset


def resolve_sound(preset: str, characters_dir: Path, common_dir: Path,
                  character: str, motion: str) -> Path:
    directory, name = sound_directory(preset, characters_dir, common_dir, character, motion)
    directory = directory.resolve()
    path = (directory / name).resolve()
    if not name or not path.is_relative_to(directory) or path == directory:
        raise ValueError("音声は指定されたsoundsフォルダ内で選んでください")
    return path


def list_sound_presets(character_directory: Path, motion_directory: Path, common_dir: Path) -> dict[str, str]:
    presets = {}
    for label, prefix, directory in (("共通", "common:", common_dir),
                                     ("モーション", "motion:", motion_directory / "sounds"),
                                     ("キャラクター（従来）", "", character_directory / "sounds")):
        if directory.is_dir():
            for path in sorted(directory.rglob("*")):
                if path.is_file() and path.suffix.lower() in SOUND_SUFFIXES and path.resolve().is_relative_to(directory.resolve()):
                    name = path.relative_to(directory).as_posix()
                    presets[f"{label} / {name}"] = prefix + name
    return presets
