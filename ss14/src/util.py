import os
import re
from pathlib import Path
import subprocess
from typing import NamedTuple

import requests

variables = dict(os.environ)
session = requests.Session()
session.headers["User-Agent"] = "penguinencounter/ss14-datagen-csharp/v0"


def resolve_env(match: re.Match) -> str:
    return variables[match.group(1)]


def inject_env(content: str) -> str:
    return re.sub(r"\$\{(\w+)}", resolve_env, content)


class DatagenEnvironment(NamedTuple):
    base_path: Path
    prototype_roots: list[Path]
    partial_decl: Path | None
    partial_roots: list[Path]
    locale_roots: list[Path]


def rm_bom(content: str) -> str:
    # remove byte order mark
    return re.sub(r"^\ufeff", "", content)


def query_deployment(options: dict, set_environ: bool = False) -> str:
    deployment_options = options["gh_deployment"]
    api_url = deployment_options["api"]
    response = session.get(api_url).json()
    deployment_ref = response[0]["sha"]
    if set_environ:
        variables[deployment_options["into"]] = deployment_ref
    return deployment_ref


def query_git(options: dict) -> str:
    short_name: str = options["branch"]
    full_name: str = (
        short_name if short_name.startswith("refs/") else ("refs/heads/" + short_name)
    )
    cmdline: list[str] = ["git", "ls-remote", options["repo"], full_name]

    result = str(subprocess.check_output(cmdline), encoding="utf-8")
    commit_hash = result.split("\t")[0]
    return commit_hash
