import os
from pathlib import Path
from rich.console import Console

force_color = "FORCE_COLOR" in os.environ or "CI" in os.environ
console = Console(color_system="256" if force_color else "auto")
rp = console.print


def main():
    # We're expecting to see something called RobustToolbox if we're in the right directory.
    # Either this is the right directory, or it's the parent directory.
    target = Path(".").absolute()
    if not (target / "RobustToolbox").exists():
        target = target.parent
        if not (target / "RobustToolbox").exists():
            rp("[bold red]Could not locate the correct injection point.[/]\n[red]Did you clone submodules yet, and are you running this in context?[/]")
            exit(1)
    rp(target)

if __name__ == "__main__":
    main()