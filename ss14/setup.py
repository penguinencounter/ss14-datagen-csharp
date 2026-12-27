import json
import os
from pathlib import Path
import subprocess
import sys

import rich_click as click

from .src.util import inject_env, query_deployment
from .src.output import rp


@click.command(help="Set up a Space Station 14 repository for data generation")
@click.argument(
    "cfg_file", type=click.Path(exists=True, dir_okay=False, path_type=Path)
)
@click.option("--configure", type=bool, is_flag=True, default=False)
def main(cfg_file: Path, configure: bool = False):
    repo_root = Path(__file__).parent.parent
    target_dir = Path(os.environ["REPO_LOCATION"]).absolute()

    if not (repo_root / ".git").exists():
        rp("[bold red]couldn't find git repository")
        exit(1)
    rp("Detected DatagenV2 repository", repo_root)

    with open(cfg_file, "r", encoding="utf-8") as f:
        our_manifest = json.load(f)

    # First, follow the clone steps.
    if "gh_deployment" in our_manifest:
        rp("GitHub deployment hash:", query_deployment(our_manifest, set_environ=True))

    clone_cmd = ["git", "clone"] + [inject_env(x) for x in our_manifest["clone"]]
    rp(clone_cmd)
    # this is allowed to fail (ex. recloning)
    subprocess.call(clone_cmd)

    # Next, enable using loose files for submodules, if allowed
    if configure:
        rp("Configuring Git")
        subprocess.call(["git", "config", "--global", "protocol.file.allow", "always"])

    # Then attach ourselves...
    target_hash = str(
        subprocess.check_output(["git", "-C", str(repo_root), "rev-parse", "HEAD"]),
        encoding="utf-8",
    ).strip()
    rp(target_hash)
    submodule_dir = target_dir / "DatagenV2"
    if not submodule_dir.exists():
        submodule_add_cmd = [
            "git",
            "-C",
            str(target_dir),
            "submodule",
            "add",
            str(repo_root),
            "DatagenV2",
        ]
        subprocess.check_call(submodule_add_cmd)
    else:
        rp("[yellow]submodule already exists?")
    submodule_checkout_cmd = [
        "git",
        "-C",
        str(submodule_dir),
        "switch",
        "--detach",
        target_hash,
    ]
    subprocess.check_call(submodule_checkout_cmd)

    # And pass execution to the binding script in that context.
    rp("[blue]running patcher")
    delegate = [sys.executable, "-m", "ss14", "patch"]
    subprocess.check_call(delegate, cwd=submodule_dir)
    rp("[bold green]setup complete")


if __name__ == "__main__":
    main()
