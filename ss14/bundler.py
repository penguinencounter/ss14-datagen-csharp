from collections import defaultdict
import gzip
import functools
import itertools
import json
import os
import subprocess
import time
import re
from pathlib import Path
from typing import Callable

import rich_click as click
import yaml
from rich.progress import (
    DownloadColumn,
    Progress,
    TimeElapsedColumn,
    MofNCompleteColumn,
)


from .src import layering, yaml2json
from .src.util import rm_bom
from .src.output import rp, console, supports_live_output, track

# Since the C# part of the codebase is doing most of the work resolving partials and
# inheritance
# we just have to convert everything to JSON. It's literally just !type.


def read_yaml(file: Path) -> list[dict]:
    if file.name.endswith(".gz"):
        context = gzip.open(file, "rt", encoding="utf-8")
    else:
        context = open(file, "r", encoding="utf-8")
    with context:
        origin = context.tell()
        context.seek(0, os.SEEK_END)
        eof = context.tell()
        context.seek(origin)

        scan = yaml.Loader(context)

        def assertNext(*choices: type):
            assert scan.check_event(choices)
            scan.get_event()

        assertNext(yaml.StreamStartEvent)
        assertNext(yaml.DocumentStartEvent)
        assertNext(yaml.SequenceStartEvent)

        seq_content: list[yaml.Node] = []
        seq = yaml.SequenceNode(tag="tag:yaml.org,2002:seq", value=seq_content)
        index = 0

        last_upd_time = time.time()

        with Progress(
            *Progress.get_default_columns(),
            TimeElapsedColumn(),
            DownloadColumn(),
            console=console,
        ) as progress:
            if not supports_live_output:
                progress.stop()
            tracker = progress.add_task(f"[green]Parse [cyan]{file.name}", total=eof)
            while not scan.check_event(yaml.SequenceEndEvent):
                progress.update(tracker, completed=context.tell())
                now = time.time()
                if not supports_live_output and now - last_upd_time > 0.5:
                    last_upd_time = now
                    rp(
                        f"[green]Parse[/] [cyan]{file.name}[/]: {context.tell()} / "
                        f"{eof} ({context.tell() / eof * 100:.2f}%)",
                    )

                resulting_node = scan.compose_node(seq, index)
                if resulting_node is None:
                    rp("[bold red]node is None[/]")
                    raise ValueError("oops")
                seq_content.append(resulting_node)
                index += 1

        if not supports_live_output:
            rp(f"[green]Parse[/] [cyan]{file.name}[/]: [bold green]done[/]")

        assertNext(yaml.SequenceEndEvent)
        assertNext(yaml.DocumentEndEvent)
        assertNext(yaml.StreamEndEvent)

        converted = []

        with Progress(
            *Progress.get_default_columns(),
            TimeElapsedColumn(),
            MofNCompleteColumn(),
            console=console,
        ) as progress:
            if not supports_live_output:
                progress.stop()
            tracker = progress.add_task(
                f"[green]Convert [cyan]{file.name}",
                total=len(seq_content),
            )
            for i, itm in enumerate(seq_content):
                progress.update(tracker, advance=1)
                now = time.time()
                if not supports_live_output and now - last_upd_time > 0.5:
                    last_upd_time = now
                    rp(
                        f"[green]Convert[/] [cyan]{file.name}[/]: {i} / "
                        f"{len(seq_content)} ({i / len(seq_content) * 100:.2f}%)",
                    )
                converted.append(yaml2json.auto(itm))

        if not supports_live_output:
            rp(f"[green]Convert[/] [cyan]{file.name}[/]: [bold green]done[/]")

        return converted


def read_json(file: Path) -> list[dict]:
    if file.name.endswith(".gz"):
        context = gzip.open(file, "rt", encoding="utf-8")
    else:
        context = open(file, "r", encoding="utf-8")
    with context:
        rp(f"[green]Parse[/] [cyan]{file.name}[/]")
        return json.load(context)


def route_file(file: Path) -> Callable[[Path], list[dict]]:
    if re.search(r"\.ya?ml(?:\.gz)?$", file.name) is not None:
        return read_yaml
    elif re.search(r"\.json(?:\.gz)?$", file.name) is not None:
        return read_json
    else:
        raise TypeError(f"Unsupported file type for {file}")


@click.group()
def root():
    """
    Convert and package content into bundles.
    """
    ...


@root.command()
@click.argument(
    "output_file",
    type=click.Path(exists=False, dir_okay=False, path_type=Path),
    help=".json",
)
@click.argument(
    "source_files",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    nargs=-1,
    required=True,
    help="one or more json/yaml or gzipped (later files are prioritized in conflicts)",
)
def merge(output_file: Path, source_files: tuple[Path, ...]):
    """
    Merge multiple prototype dumps together.
    """
    if not source_files:
        rp("[red][bold]Error[/] not enough input files")
        exit(2)
    rp(f"[green]Output[/] [cyan]{output_file}")
    rp(f"[green]Sources[/] [cyan]{" ".join(map(str, source_files))}")

    for file in source_files:
        route_file(file)

    sources: list[list[dict]] = []
    for file in source_files:
        rp(f"[bold blue]Loading[/] [magenta]{file}")
        parser = route_file(file)
        sources.append(parser(file))

    rp("[bold blue]Merging...")
    result = functools.reduce(layering.merge_all, sources)

    rp("[bold blue]Exporting...")
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(result, f)

    rp("[bold green]Complete!")


@root.command("json")
@click.argument(
    "output",
    type=click.Path(exists=False, dir_okay=False, path_type=Path),
    help=".json",
)
@click.argument(
    "input",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help=".yml or .yml.gz",
)
def to_json(output: Path, input: Path):
    """
    Convert yaml prototype dumps to .json.
    """
    with open(output, "w", encoding="utf-8") as f:
        json.dump(read_yaml(input), f)


LOCALE_LOCATIONS = ["Resources/Locale", "RobustToolbox/Resources/Locale"]


def discover_locales(root: Path) -> dict[str, list[Path]]:
    locale_roots: list[Path] = [root / subpath for subpath in LOCALE_LOCATIONS]

    # Unlike the rest of the resources, the immediate children of the roots are special.
    per_lang_roots: defaultdict[str, list[Path]] = defaultdict(list)
    for child in itertools.chain(*[p.iterdir() for p in locale_roots]):
        per_lang_roots[child.stem].append(child)

    language_files: defaultdict[str, list[Path]] = defaultdict(list)
    for lang, roots in per_lang_roots.items():
        rp(f"[blue]Discovering locale for {lang} ({len(roots)} roots)")
        for dirpath, _, filenames in itertools.chain(*[p.walk() for p in roots]):
            language_files[lang] += [
                dirpath / file for file in filenames if file.endswith(".ftl")
            ]
        rp(f"[green]  {len(language_files[lang])} locale files")

    return language_files


def load_locales(locale: dict[str, list[Path]]) -> dict[str, list[str]]:
    expanded: dict[str, list[str]] = {}
    for k, paths in locale.items():
        expanded[k] = []
        for path in track(paths, description=f"Reading locale ({k})."):
            with open(path, "r", encoding="utf-8") as f:
                expanded[k].append(rm_bom(f.read()))

    return expanded


@root.command()
@click.argument(
    "output",
    type=click.Path(exists=False, dir_okay=False, path_type=Path),
    help=".json",
)
@click.argument(
    "sources",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="Space Station 14 repository",
)
def locale(output: Path, sources: Path):
    """
    Discover and merge localization sources.
    """
    locale_sources = discover_locales(sources)
    locales = load_locales(locale_sources)

    with open(output, "w", encoding="utf-8") as f:
        json.dump(locales, f)


@root.command()
@click.option(
    "--source-repo",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    required=True,
)
@click.option(
    "--output-file",
    type=click.Path(exists=False, dir_okay=False, path_type=Path),
    required=True,
)
@click.option("--name", type=str, required=True)
@click.option(
    "--client",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
)
@click.option(
    "--client-yaml",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
)
@click.option(
    "--server",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
)
@click.option(
    "--server-yaml",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
)
@click.option(
    "--merged",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
)
@click.option(
    "--locales",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    required=True,
)
def package(
    *,
    source_repo: Path,
    output_file: Path,
    name: str,
    client: Path,
    client_yaml: Path,
    server: Path,
    server_yaml: Path,
    merged: Path,
    locales: Path,
):
    """
    Make a bundle file.
    """
    if not (source_repo / ".git").exists():
        raise ValueError("Not a git repository")

    built_from = str(
        subprocess.check_output(["git", "-C", str(source_repo), "rev-parse", "HEAD"]),
        encoding="utf-8",
    ).strip()

    context = output_file.parent
    bundle_content = {
        "schema": 2,
        "name": name,
        "date": round(time.time(), 2),
        "commit": built_from,
        "client": str(client.relative_to(context)),
        "server": str(server.relative_to(context)),
        "merged": str(merged.relative_to(context)),
        "locales": str(locales.relative_to(context)),
        "client_yaml": str(client_yaml.relative_to(context)),
        "server_yaml": str(server_yaml.relative_to(context)),
    }
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(bundle_content, f, indent=4)


if __name__ == "__main__":
    root()
