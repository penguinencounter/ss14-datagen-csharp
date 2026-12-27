# Package run entrypoint (-m)

import rich_click as click
from . import ci, bundler, setup


@click.group()
def root(): ...


root.add_command(ci.root, "ci")
root.add_command(bundler.root, "bundle")
root.add_command(setup.main, "setup")


@root.command(hidden=True)
def patch():
    from . import patcher

    patcher.main()


root()
