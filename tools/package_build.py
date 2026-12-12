"""Create an allowlisted archive for the private AWS CodeBuild test."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "buildspec.yml", "Dockerfile", ".dockerignore", "agent.py", "planner.py",
    "product.py", "server.py", "store.py", "investigate.py", "evaluate.py",
    "evaluation/challenge.json", "sandbox/__init__.py", "sandbox/checks.py",
    "sandbox/collections_app.py", "web/index.html", "web/app.js", "web/style.css",
    "tests/__init__.py", "tests/test_cases.py", "tests/test_live.py", "tools/check_container.py",
)


def package():
    dest = ROOT.parent / "relay-submission" / "relay-codebuild.zip"
    dest.parent.mkdir(exist_ok=True)
    with ZipFile(dest, "w", compression=ZIP_DEFLATED) as archive:
        for name in FILES:
            path = ROOT / name
            if not path.resolve().is_relative_to(ROOT) or path.is_symlink():
                raise ValueError(f"Unexpected file path: {name}")
            archive.writestr(name, path.read_bytes())
    with ZipFile(dest) as archive:
        assert archive.testzip() is None and tuple(archive.namelist()) == FILES
    print(f"Verified {len(FILES)} source files in {dest}")


if __name__ == "__main__":
    package()
