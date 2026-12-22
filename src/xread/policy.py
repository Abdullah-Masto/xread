"""Configuration, route allowlist and conservative client limits."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

REVIEWED_PROVIDERS = ("fx", "vx", "jina", "defuddle", "publish")
KNOWN_PROVIDERS = set(REVIEWED_PROVIDERS) | {"syndication"}
FORMATS = ("text", "md", "json")


class PolicyError(ValueError):
    pass


@dataclass
class Policy:
    enabled: list[str] = field(default_factory=lambda: list(REVIEWED_PROVIDERS))
    numeric_syndication: bool = False
    connect_s: float = 3.0
    read_s: float = 8.0
    deadline_s: float = 30.0
    max_gets: int = 8
    max_bytes: int = 4 * 1024 * 1024
    per_host_rpm: int = 10
    global_rpm: int = 20
    page_limit: int = 10
    article_max_pages: int = 3
    output_format: str = "text"
    state_dir: Path = field(default_factory=lambda: default_state_dir())

    def has(self, provider: str) -> bool:
        if provider == "syndication":
            return bool(self.numeric_syndication)
        return provider in self.enabled


def default_state_dir() -> Path:
    if os.environ.get("XREAD_STATE_DIR"):
        return Path(os.environ["XREAD_STATE_DIR"])
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return Path(base) / "xread"


def default_config_path() -> Path:
    if os.environ.get("XREAD_CONFIG"):
        return Path(os.environ["XREAD_CONFIG"])
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return Path(base) / "xread" / "config.toml"


_ALLOWED = {
    "providers": {"enabled", "numeric_syndication"},
    "request": {"connect_s", "read_s", "deadline_s", "max_gets", "max_bytes"},
    "rate": {"per_host_rpm", "global_rpm"},
    "page": {"limit"},
    "article": {"max_pages"},
    "output": {"format"},
}


def _expect(value, types, label):
    if isinstance(value, bool) and bool not in (types if isinstance(types, tuple) else (types,)):
        raise PolicyError(f"{label} has the wrong type.")
    if not isinstance(value, types):
        raise PolicyError(f"{label} has the wrong type.")
    return value


def load_policy(path: Path | str | None = None) -> Policy:
    cfg_path = Path(path) if path is not None else default_config_path()
    policy = Policy()
    if not cfg_path.exists():
        return policy
    try:
        data = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise PolicyError(f"Could not read config {cfg_path}: {exc}") from exc
    for table, values in data.items():
        if table not in _ALLOWED:
            raise PolicyError(f"Unknown config section: {table}")
        if not isinstance(values, dict):
            raise PolicyError(f"Config section {table} must be a table.")
        for key, value in values.items():
            if key not in _ALLOWED[table]:
                raise PolicyError(f"Unknown or unsupported config key: {table}.{key}")
            label = f"{table}.{key}"
            if table == "providers" and key == "enabled":
                _expect(value, list, label)
                if any(not isinstance(v, str) or v not in KNOWN_PROVIDERS for v in value):
                    raise PolicyError(f"{label} contains an unknown provider.")
                if "syndication" in value:
                    # syndication is governed only by providers.numeric_syndication
                    raise PolicyError("Use providers.numeric_syndication to enable numeric syndication.")
                policy.enabled = list(dict.fromkeys(value))
            elif table == "providers" and key == "numeric_syndication":
                policy.numeric_syndication = _expect(value, bool, label)
            elif table == "request" and key == "max_bytes":
                policy.max_bytes = _expect(value, int, label)
                if policy.max_bytes < 1024:
                    raise PolicyError(f"{label} is too small.")
            elif table == "request":
                setattr(policy, key, _expect(value, int, label))
            elif table == "rate":
                setattr(policy, key, _expect(value, int, label))
                if getattr(policy, key) < 1:
                    raise PolicyError(f"{label} must be at least 1.")
            elif table == "page" and key == "limit":
                policy.page_limit = _expect(value, int, label)
            elif table == "article" and key == "max_pages":
                policy.article_max_pages = _expect(value, int, label)
            elif table == "output" and key == "format":
                policy.output_format = _expect(value, str, label)
                if policy.output_format not in FORMATS:
                    raise PolicyError(f"{label} must be one of {', '.join(FORMATS)}.")
    if not 1 <= policy.page_limit <= 50:
        raise PolicyError("page.limit must be between 1 and 50.")
    if not 1 <= policy.article_max_pages <= 10:
        raise PolicyError("article.max_pages must be between 1 and 10.")
    if policy.max_gets < 1:
        raise PolicyError("request.max_gets must be at least 1.")
    if policy.deadline_s < 1:
        raise PolicyError("request.deadline_s must be at least 1.")
    return policy
