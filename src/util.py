import os
import re
from pathlib import Path
from typing import NamedTuple


def resolve_env(match: re.Match) -> str:
    return os.environ[match.group(1)]


def inject_env(content: str) -> str:
    return re.sub(r"\$\{(\w+)\}", resolve_env, content)
