"""Asset path resolution and caching helper for scenes."""

from __future__ import annotations

from pathlib import Path

from motionforge.core.exceptions import AssetNotFoundError


class AssetLoader:
    """Resolves asset paths across scene-local directories and shared ``assets/``."""

    def __init__(self, search_paths: list[Path] | None = None) -> None:
        self._search_paths: list[Path] = []
        if search_paths:
            self._search_paths.extend(search_paths)
        default_assets = Path.cwd() / "assets"
        if default_assets not in self._search_paths:
            self._search_paths.append(default_assets)

    def add_search_path(self, path: str | Path) -> None:
        resolved = Path(path).resolve()
        if resolved not in self._search_paths:
            self._search_paths.insert(0, resolved)

    def resolve(self, relative_or_absolute: str | Path, subdir: str | None = None) -> Path:
        """Resolve an asset file path or raise ``AssetNotFoundError``."""
        raw = Path(relative_or_absolute)
        if raw.is_absolute() and raw.exists():
            return raw

        candidates: list[Path] = []
        if raw.exists():
            return raw.resolve()

        for base in self._search_paths:
            if subdir:
                candidates.append(base / subdir / raw)
            candidates.append(base / raw)

        for candidate in candidates:
            if candidate.exists():
                return candidate.resolve()

        searched = ", ".join(str(p) for p in self._search_paths)
        raise AssetNotFoundError(
            f"Asset {relative_or_absolute!r} not found (searched: {searched})."
        )

    def sound(self, name: str | Path) -> Path:
        return self.resolve(name, subdir="sounds")

    def font(self, name: str | Path) -> Path:
        return self.resolve(name, subdir="fonts")

    def texture(self, name: str | Path) -> Path:
        return self.resolve(name, subdir="textures")
