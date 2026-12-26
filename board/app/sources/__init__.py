"""Sheet sources. Drive and a local folder both return the listing and contents in the same shape."""

from dataclasses import dataclass
from typing import Any, Protocol

# Sheet name → list of rows. Cell values keep each source's types; parse interprets them
Book = dict[str, list[list[Any]]]


@dataclass(frozen=True)
class FileRef:
    id: str
    # Path relative to the root folder, without extension (Drive spreadsheets have none)
    path: str
    modified: str
    # Name of the last editor. Unknown for a local folder
    modified_by: str = ""


class Source(Protocol):
    def list(self) -> list[FileRef]: ...

    def read(self, ref: FileRef) -> Book: ...

