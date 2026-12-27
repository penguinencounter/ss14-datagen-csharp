import json
import subprocess
from pathlib import Path
import time

import rich_click as click

from .src.output import rp
from .src.util import inject_env


@click.group(help="Miscellaneous tasks")
def root(): ...


def _query(conf_file: Path, quiet: bool = True) -> str:
    with open(conf_file, "r", encoding="utf-8") as f:
        ci_options = json.load(f)

    short_name: str = ci_options["branch"]
    full_name: str = (
        short_name if short_name.startswith("refs/") else ("refs/heads/" + short_name)
    )
    cmdline: list[str] = ["git", "ls-remote", ci_options["repo"], full_name]

    result = str(subprocess.check_output(cmdline), encoding="utf-8")
    commit_hash = result.split("\t")[0]
    if not quiet:
        print(commit_hash)
    return commit_hash


@root.command(
    "query",
    help="get the latest hash from the configured remote",
)
@click.argument(
    "conf_file",
    type=click.Path(
        exists=True, readable=True, file_okay=True, dir_okay=False, path_type=Path
    ),
)
def query(conf_file: Path):
    _query(conf_file, quiet=False)


def _check(conf_file: Path, bundle_manifest: Path, quiet: bool = True):

    def result(value: str) -> str:
        if not quiet:
            print(value)
        return value

    if not bundle_manifest.exists():
        return result("false")

    with open(bundle_manifest, "r", encoding="utf-8") as f:
        manifest_data = json.load(f)

    if "commit" not in manifest_data:
        return result("false")

    latest = _query(conf_file)
    if latest != manifest_data["commit"]:
        return result("false")
    return result("true")


@root.command("check", help="check if a bundle is up-to-date with its remote")
@click.argument(
    "conf_file",
    type=click.Path(
        exists=True, readable=True, file_okay=True, dir_okay=False, path_type=Path
    ),
)
@click.argument(
    "bundle_manifest",
    type=click.Path(
        exists=False, file_okay=True, dir_okay=False, readable=True, path_type=Path
    ),
)
def check(conf_file: Path, bundle_manifest: Path):
    _check(conf_file, bundle_manifest, quiet=False)


@root.command(
    "clone", help="clone the configured remote (you may want 'ss14 setup' instead?)"
)
@click.argument(
    "conf_file",
    type=click.Path(
        exists=True, readable=True, file_okay=True, dir_okay=False, path_type=Path
    ),
)
def clone(conf_file: Path):
    with open(conf_file, "r", encoding="utf-8") as f:
        ci_options = json.load(f)

    cmdline = ["git", "clone"] + [inject_env(x) for x in ci_options["clone"]]
    rp(cmdline)
    subprocess.call(cmdline)
    rp("[green][bold]done cloning")


@root.command("package", help="make a bundle file", deprecated=True)
@click.argument(
    "source_repo",
    type=click.Path(
        exists=True, readable=True, file_okay=False, dir_okay=True, path_type=Path
    ),
)
@click.argument(
    "output_file",
    type=click.Path(path_type=Path),
)
@click.option(
    "--name",
    required=True,
    type=str,
)
@click.option(
    "--client",
    required=True,
    type=click.Path(
        exists=True, readable=True, file_okay=True, dir_okay=False, path_type=Path
    ),
)
@click.option(
    "--server",
    required=True,
    type=click.Path(
        exists=True, readable=True, file_okay=True, dir_okay=False, path_type=Path
    ),
)
def package(
    source_repo: Path, output_file: Path, name: str, client: Path, server: Path
):
    if not (source_repo / ".git").exists():
        raise ValueError("Not a git repository")

    built_from = str(
        subprocess.check_output(["git", "-C", str(source_repo), "rev-parse", "HEAD"]),
        encoding="utf-8",
    ).strip()

    context = output_file.parent
    bundle_content = {
        "schema": 1,
        "name": name,
        "date": round(time.time(), 2),
        "commit": built_from,
        "client": str(client.relative_to(context)),
        "server": str(server.relative_to(context)),
    }
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(bundle_content, f, indent=4)


if __name__ == "__main__":
    root()
