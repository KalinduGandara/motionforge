"""Scene discovery and loading from files, modules, examples, and extensions.

Security Note:
    Loading a Python scene file executes Python code in that file.
    Only load trusted scene files.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import inspect
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from motionforge.core.exceptions import SceneLoadError
from motionforge.extensions.registry import ExtensionRegistry
from motionforge.extensions.registry import registry as default_registry
from motionforge.scene.scene import Scene


@dataclass(frozen=True)
class LoadedScene:
    """Metadata and class reference for a resolved scene target."""

    scene_cls: type[Scene]
    identifier: str
    source_path: Path | None
    default_config_path: Path | None
    source_hash: str


def _hash_file(path: Path | None) -> str:
    if path is None or not path.exists():
        return "builtin"
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _find_scene_subclasses(module: Any) -> list[type[Scene]]:
    classes: list[type[Scene]] = []
    for _, obj in inspect.getmembers(module, inspect.isclass):
        if (
            issubclass(obj, Scene)
            and obj is not Scene
            and obj.__module__ == getattr(module, "__name__", None)
        ):
            classes.append(obj)
    return classes


def _select_scene_class(
    classes: list[type[Scene]],
    source_label: str,
    class_name: str | None = None,
) -> type[Scene]:
    if not classes:
        raise SceneLoadError(f"No Scene subclass found in {source_label}.")
    if class_name is not None:
        for cls in classes:
            if cls.__name__ == class_name:
                return cls
        available = ", ".join(c.__name__ for c in classes)
        raise SceneLoadError(
            f"Scene class {class_name!r} not found in {source_label}. Available: {available}."
        )
    if len(classes) == 1:
        return classes[0]
    # Prefer a class explicitly defining ``name`` or the last defined class.
    named = [c for c in classes if c.name]
    if len(named) == 1:
        return named[0]
    available = ", ".join(c.__name__ for c in classes)
    raise SceneLoadError(
        f"Multiple Scene subclasses found in {source_label} ({available}). "
        "Specify one with 'path/to/scene.py:ClassName'."
    )


def discover_example_scenes(examples_dir: Path | None = None) -> dict[str, Path]:
    """Return mapping of example scene name -> ``scene.py`` path."""
    roots: list[Path] = []
    if examples_dir is not None:
        roots.append(examples_dir)
    else:
        roots.append(Path.cwd() / "examples")
        roots.append(Path(__file__).resolve().parents[3] / "examples")

    found: dict[str, Path] = {}
    for root in roots:
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            scene_file = child / "scene.py"
            if child.is_dir() and scene_file.is_file() and child.name not in found:
                found[child.name] = scene_file.resolve()
    return found


def load_scene(
    target: str | Path,
    *,
    reg: ExtensionRegistry | None = None,
) -> LoadedScene:
    """Load a Scene subclass from:
    1. Python file path (optionally ``file.py:ClassName``)
    2. Built-in example name (e.g. ``growing_ball``)
    3. Registered extension name in ``ExtensionRegistry``
    4. Importable Python module path (e.g. ``pkg.mod`` or ``pkg.mod:ClassName``)
    """
    active_registry = reg or default_registry
    raw = str(target)

    # Split optional ":ClassName" while preserving Windows drive letters like "D:\...".
    class_name: str | None = None
    if ":" in raw:
        idx = raw.rfind(":")
        # Ignore drive letter colon at index 1 (e.g. "C:\foo").
        if idx > 1:
            candidate_cls = raw[idx + 1 :]
            if candidate_cls.isidentifier():
                class_name = candidate_cls
                raw = raw[:idx]

    # 1. File path (or directory containing scene.py)
    path = Path(raw)
    if path.is_dir() and (path / "scene.py").is_file():
        path = path / "scene.py"
    if path.is_file() and path.suffix == ".py":
        return _load_from_file(path.resolve(), class_name)

    # 2. Registered extension scene
    if active_registry.has_scene(raw):
        cls = active_registry.get_scene(raw)
        src_file = inspect.getsourcefile(cls)
        src_path = Path(src_file).resolve() if src_file else None
        return LoadedScene(
            scene_cls=cls,
            identifier=raw,
            source_path=src_path,
            default_config_path=None,
            source_hash=_hash_file(src_path),
        )

    # 3. Built-in example by name
    examples = discover_example_scenes()
    if raw in examples:
        return _load_from_file(examples[raw], class_name, identifier=raw)

    # 4. Importable Python module
    try:
        module = importlib.import_module(raw)
    except Exception as exc:
        raise SceneLoadError(
            f"Could not resolve scene {target!r} as a .py file, built-in example "
            f"({', '.join(sorted(examples))}), registered scene, or Python module: {exc}"
        ) from exc

    classes = _find_scene_subclasses(module)
    cls = _select_scene_class(classes, raw, class_name)
    mod_file = getattr(module, "__file__", None)
    src_path = Path(mod_file).resolve() if mod_file else None
    default_cfg = src_path.parent / "config.yaml" if src_path else None
    if default_cfg and not default_cfg.is_file():
        default_cfg = None
    return LoadedScene(
        scene_cls=cls,
        identifier=f"{raw}:{cls.__name__}",
        source_path=src_path,
        default_config_path=default_cfg,
        source_hash=_hash_file(src_path),
    )


def _load_from_file(
    path: Path,
    class_name: str | None = None,
    *,
    identifier: str | None = None,
) -> LoadedScene:
    mod_hash = hashlib.md5(str(path).encode("utf-8")).hexdigest()[:10]
    mod_name = f"motionforge_user_scene_{path.stem}_{mod_hash}"

    spec = importlib.util.spec_from_file_location(mod_name, path)
    if spec is None or spec.loader is None:
        raise SceneLoadError(f"Failed to create module spec for {path}.")

    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        sys.modules.pop(mod_name, None)
        raise SceneLoadError(f"Error executing scene file {path}: {exc}") from exc

    classes = _find_scene_subclasses(module)
    cls = _select_scene_class(classes, str(path), class_name)

    sibling_cfg = path.parent / "config.yaml"
    default_cfg = sibling_cfg if sibling_cfg.is_file() else None
    ident = identifier or f"{path.stem}:{cls.__name__}"
    return LoadedScene(
        scene_cls=cls,
        identifier=ident,
        source_path=path,
        default_config_path=default_cfg,
        source_hash=_hash_file(path),
    )
