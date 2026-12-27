"""Read .xlsx files in a local folder. Used in place of Drive in the demo and tests."""

import datetime as dt
import zipfile
from pathlib import Path

from openpyxl import load_workbook

from ..parse import SheetError
from . import Book, FileRef


class XlsxFolderSource:
    def __init__(self, root: Path) -> None:
        self.root = root

    def list(self) -> list[FileRef]:
        refs = []
        for p in sorted(self.root.rglob("*.xlsx")):
            # Lock file Excel creates while saving
            if p.name.startswith("~$"):
                continue
            rel = p.relative_to(self.root).with_suffix("").as_posix()
            modified = dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc).isoformat()
            refs.append(FileRef(id=str(p), path=rel, modified=modified))
        return refs

    def read(self, ref: FileRef) -> Book:
        try:
            wb = load_workbook(ref.id, read_only=True, data_only=True)
        except (zipfile.BadZipFile, KeyError) as e:
            raise SheetError("Excel のファイルとして開けない") from e
        try:
            return {ws.title: [list(row) for row in ws.iter_rows(values_only=True)] for ws in wb.worksheets}
        finally:
            wb.close()
