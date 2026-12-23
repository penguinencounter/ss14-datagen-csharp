import os
from pathlib import Path
import re
from rich.console import Console

force_color = "FORCE_COLOR" in os.environ or "CI" in os.environ
console = Console(color_system="256" if force_color else "auto")
rp = console.print


SLNX_INJECT_CONTENT = '<Project Path="DatagenV2/Ext.Datagen/Ext.Datagen.csproj" />'
SLNX_INJECT_PATTERN = (r'(</Solution>)', f'  {SLNX_INJECT_CONTENT}\n\\1')

RT_ASINFO_CONTENT = '[assembly: InternalsVisibleTo("Ext.Datagen")]\n'
RT_ASINFO_PATTERN = (r'$', f'\n{RT_ASINFO_CONTENT}')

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

    # .slnx
    slnx = list(target.glob("*.slnx"))
    if len(slnx) > 1:
        rp("[bold red]More than one solution file[/]", slnx)
        exit(1)
    if len(slnx) == 0:
        rp("[bold red]No solution file (.slnx) found[/]")
        exit(1)
    solution = slnx[0]
    rp(solution)

    # RobustToolbox/Robust.UnitTesting/AssemblyInfo.cs
    rt_asinfo = target / "RobustToolbox" / "Robust.UnitTesting" / "AssemblyInfo.cs"
    if not rt_asinfo.exists():
        rp("[bold red]could not find Robust.UnitTesting assembly info")
        exit(1)
    rp(rt_asinfo)

    rp("[bold blue]full steam ahead")

    with open(solution, 'r', encoding='utf-8') as f:
        solution_content = f.read()
    if SLNX_INJECT_CONTENT in solution_content:
        rp("[blue]Solution already patched")
    else:
        rp("[magenta]Patching Solution")
        modified_content = re.sub(*SLNX_INJECT_PATTERN, solution_content)
        with open(solution, 'w', encoding='utf-8') as f:
            f.write(modified_content)

    with open(rt_asinfo, 'r', encoding='utf-8') as f:
        assembly_content = f.read()
    if RT_ASINFO_CONTENT in assembly_content:
        rp("[blue]Robust.UnitTesting.AssemblyInfo already patched")
    else:
        rp("[magenta]Patching Robust.UnitTesting.AssemblyInfo")
        modified_content = re.sub(*RT_ASINFO_PATTERN, assembly_content)
        with open(rt_asinfo, 'w', encoding='utf-8') as f:
            f.write(modified_content)

    rp("[bold green]complete")


if __name__ == "__main__":
    main()