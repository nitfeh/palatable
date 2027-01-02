import shutil
import subprocess
from importlib.metadata import metadata

from tests.samples import ROOT


def test_licence_is_the_same_everywhere():
    licence = (ROOT / "LICENSE").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "GNU GENERAL PUBLIC LICENSE\n                       Version 3" in licence
    assert metadata("palatable")["License-Expression"] == "GPL-3.0-only"
    assert "[GPL-3.0-only](LICENSE)" in readme


def test_command_reads_the_sample_files():
    command = [shutil.which("palatable"), "-c", "courses.txt", "-d", "schedule.txt"]
    run = subprocess.run(  # noqa: S603
        command, cwd=ROOT / "files", capture_output=True, encoding="utf-8", timeout=60
    )

    assert run.returncode == 0, run.stderr
    assert "1921425" in run.stdout
