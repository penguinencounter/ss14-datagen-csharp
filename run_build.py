from pathlib import Path

import rich_click as click


@click.command()
@click.argument("cfg_file", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.argument("cfg_name", type=str)
def main(cfg_file: Path, cfg_name: str):
    ...

if __name__ == "__main__":
    main()