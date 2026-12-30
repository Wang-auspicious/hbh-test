"""Read-only preflight for the chronicle and strict pipeline text I/O."""

from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import BinaryIO


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path("raw_data/黄賓虹年譜黄賓虹年譜1.doc")
REQUIRED = (
    "win32com.client", "zhconv", "olefile", "fastapi", "uvicorn",
    "playwright", "PIL", "networkx", "scipy",
)


@dataclass
class Environment:
    document: Path
    size_bytes: int | None
    dependencies: dict[str, bool]
    issues: dict[str, str]


class EnvironmentBlocked(RuntimeError):
    def __init__(self, report: Environment):
        self.report = report
        super().__init__("; ".join(f"{key}: {error}" for key, error in report.issues.items()))


def probe_environment() -> Environment:
    """Collect all S1.307 results before blocking, including broken imports."""
    report = Environment(SOURCE, None, {}, {})
    olefile = None
    for name in REQUIRED:
        try:
            module = import_module(name)
        except Exception as exc:
            report.dependencies[name] = False
            report.issues[name] = f"{type(exc).__name__}: {exc}"
        else:
            report.dependencies[name] = True
            if name == "olefile":
                olefile = module

    try:
        path = ROOT / SOURCE
        with path.open("rb") as stream:
            report.size_bytes = path.stat().st_size
            if stream.read(8) != bytes.fromhex("D0 CF 11 E0 A1 B1 1A E1"):
                raise ValueError("Invalid OLE header")
            if olefile is not None:
                stream.seek(0)
                with olefile.OleFileIO(stream) as doc:
                    if doc.openstream("WordDocument").read(2) != b"\xec\xa5":
                        raise ValueError("Invalid Word document signature")
    except Exception as exc:
        report.issues[SOURCE.as_posix()] = f"{type(exc).__name__}: {exc}"

    if report.issues:
        raise EnvironmentBlocked(report)
    return report


def _validate(text: str) -> None:
    for marker in ("??", "\ufffd", "\ufeff"):
        if marker in text:
            raise ValueError(f"Invalid text marker {ascii(marker)} at offset {text.index(marker)}")


def read_text(path: str | Path | BinaryIO) -> str:
    """Accept a single optional BOM on external UTF-8 input."""
    data = Path(path).read_bytes() if isinstance(path, (str, Path)) else path.read()
    text = data.decode("utf-8-sig")
    _validate(text)
    return text


def write_text(path: str | Path | BinaryIO, text: str) -> None:
    """Validate and encode before opening the destination for replacement."""
    _validate(text)
    data = text.encode("utf-8")
    if isinstance(path, (str, Path)):
        target = Path(path)
        source = ROOT / SOURCE
        if target.suffix.lower() == ".doc" or (
            target.exists() and source.exists() and target.samefile(source)
        ):
            raise ValueError("Cannot overwrite the original DOC")
        target.write_bytes(data)
    else:
        path.write(data)
