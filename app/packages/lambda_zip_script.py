import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

SOURCE_FILES = (
    "lambda_function.py",
    "app/__init__.py",
    "app/constants.py",
    "app/db/__init__.py",
    "app/db/config.py",
    "app/db/manager.py",
    "app/db/models.py",
    "app/event_data_processor.py",
    "app/inventory_models.py",
    "app/models.py",
    "app/utils.py",
)
RUNTIME_DEPENDENCIES = (
    "aurora-dsql-python-connector",
    "capo-sqs",
    "psycopg[binary,pool]",
    "pydantic[email]",
    "python-dotenv",
    "pytz",
    "sqlalchemy",
)
EXCLUDED_DIRECTORIES = {
    "__pycache__",
    ".pytest_cache",
    "test",
    "tests",
    "testing",
}


def should_package(path: Path, package_dir: Path) -> bool:
    relative_path = path.relative_to(package_dir)
    if path.is_symlink() or not path.is_file():
        return False
    if relative_path.parts[0] == "bin" or relative_path.as_posix() == ".lock":
        return False
    if any(part.lower() in EXCLUDED_DIRECTORIES for part in relative_path.parts[:-1]):
        return False
    if path.name.lower() == ".env" or path.name.lower().startswith(".env."):
        return False
    if path.suffix.lower() in {".pyc", ".pyo", ".pyi"}:
        return False
    return not (
        path.name.lower().startswith("test_") or path.name.lower().endswith("_test.py")
    )


def build_lambda_package() -> Path:
    repo_dir = Path(__file__).resolve().parents[2]
    archive_path = repo_dir / "my_deployment_package.zip"

    with tempfile.TemporaryDirectory(prefix="lambda-package-") as temp_dir:
        package_dir = Path(temp_dir)
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--target",
                str(package_dir),
                "--python-platform",
                "x86_64-manylinux2014",
                "--python-version",
                "3.13",
                "--only-binary",
                ":all:",
                *RUNTIME_DEPENDENCIES,
            ],
            cwd=repo_dir,
            check=True,
        )

        for relative_path in SOURCE_FILES:
            source = repo_dir / relative_path
            if not source.is_file():
                raise FileNotFoundError(
                    f"Required Lambda source file is missing: {source}"
                )
            destination = package_dir / relative_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

        with tempfile.NamedTemporaryFile(
            prefix=".my_deployment_package-",
            suffix=".zip",
            dir=repo_dir,
            delete=False,
        ) as temporary_file:
            temporary_archive = Path(temporary_file.name)

        try:
            with ZipFile(temporary_archive, "w", compression=ZIP_DEFLATED) as archive:
                for path in sorted(package_dir.rglob("*")):
                    if should_package(path, package_dir):
                        archive.write(path, path.relative_to(package_dir).as_posix())
            os.replace(temporary_archive, archive_path)
        finally:
            temporary_archive.unlink(missing_ok=True)

    return archive_path


if __name__ == "__main__":
    print(f"Created Lambda deployment package: {build_lambda_package()}")
