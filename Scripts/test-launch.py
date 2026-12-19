"""Check that the packaged app and its helper can start natively on Apple silicon."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def check_launch(executable, marker, home):
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise SystemExit(f"Missing or non-executable bundle component: {executable}")

    # Never let Rosetta silently stand in for a missing arm64 slice.
    if subprocess.run(["lipo", "-verify_arch", "arm64", executable]).returncode:
        raise SystemExit(f"{executable} is missing arm64")

    # Loader overrides inherited from Xcode can hide missing embedded frameworks.
    env = {k: v for k, v in os.environ.items() if not k.startswith("DYLD_")}
    env.update(HOME=home, CFFIXED_USER_HOME=home, OE_LAUNCH_TEST="1")
    # Keep the database isolated even if the early exit regresses.
    library = os.path.join(home, "Game Library")
    command = ["/usr/bin/arch", "-arm64", executable]
    if executable.name == "OpenEmu":
        command.extend(["-databasePath", library, "-defaultDatabasePath", library,
                        "-ApplePersistenceIgnoreState", "YES"])
    try:
        result = subprocess.run(
            command,
            env=env, cwd=home, stdout=subprocess.PIPE, text=True, timeout=30,
        )
    except subprocess.TimeoutExpired:
        raise SystemExit(f"{executable} timed out during launch")

    # Leave stderr attached so a dyld failure names the missing dependency.
    if result.returncode or marker not in result.stdout.splitlines():
        raise SystemExit(f"{executable} failed launch check (status {result.returncode}): {result.stdout}")
    print(marker)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path, help="path to a built OpenEmu.app")
    executables = parser.parse_args().app.resolve() / "Contents" / "MacOS"
    with tempfile.TemporaryDirectory() as home:
        check_launch(executables / "OpenEmu", "OpenEmu reached AppDelegate", home)
        check_launch(executables / "OpenEmuHelperApp", "OpenEmuHelperApp reached main", home)
