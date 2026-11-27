"""Exports a Word file to PDF with the Microsoft Word app on this computer."""

import os
import platform
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from resume_pipeline.constants import WORD_EXPORT_TIMEOUT_SECONDS

MAC_WORD_FOLDER = Path.home() / "Library/Containers/com.microsoft.Word/Data/Documents"
POLL_SECONDS = 1

WINDOWS_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($env:RESUME_DOCX, $false, $true)
    $doc.ExportAsFixedFormat($env:RESUME_PDF, 17)
    $doc.Close($false)
} finally {
    $word.Quit()
}
"""


class WordExportError(RuntimeError):
    """Word could not export the PDF."""


def export_pdf(docx: Path, pdf: Path) -> None:
    """Write a PDF of the Word file, exported by Word itself.

    Raises:
        WordExportError: Word is missing or the export failed.
    """
    system = platform.system()
    if system == "Darwin":
        _export_mac(docx, pdf)
    elif system == "Windows":
        _export_windows(docx, pdf)
    else:
        raise WordExportError(f"Exporting needs Microsoft Word on macOS or Windows, not {system}")


def _export_mac(docx: Path, pdf: Path) -> None:
    if not MAC_WORD_FOLDER.exists():
        raise WordExportError("Microsoft Word is not installed")
    work = MAC_WORD_FOLDER / f"resume-export-{uuid.uuid4().hex[:8]}"
    work.mkdir()
    name = f"{work.name}.docx"
    try:
        shutil.copyfile(docx, work / name)
        subprocess.run(["open", "-a", "Microsoft Word", str(work / name)], check=True)
        _wait_for_mac_document(name)
        _run_applescript(
            'tell application "Microsoft Word"\n'
            f'  save as document "{name}" file name "{work / "export.pdf"}" file format format PDF\n'
            f'  close document "{name}"\n'
            "end tell"
        )
        shutil.copyfile(work / "export.pdf", pdf)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _wait_for_mac_document(name: str) -> None:
    deadline = time.monotonic() + WORD_EXPORT_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if name in _run_applescript('tell application "Microsoft Word" to get name of every document'):
            return
        time.sleep(POLL_SECONDS)
    raise WordExportError("Word did not open the file in time")


def _run_applescript(script: str) -> str:
    result = subprocess.run(
        ["osascript", "-e", script], capture_output=True, text=True, timeout=WORD_EXPORT_TIMEOUT_SECONDS
    )
    if result.returncode != 0:
        raise WordExportError(f"Word automation failed: {result.stderr.strip()}")
    return result.stdout


def _export_windows(docx: Path, pdf: Path) -> None:
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", WINDOWS_SCRIPT],
        capture_output=True,
        text=True,
        timeout=WORD_EXPORT_TIMEOUT_SECONDS,
        env={**os.environ, "RESUME_DOCX": str(docx.resolve()), "RESUME_PDF": str(pdf.resolve())},
    )
    if result.returncode != 0 or not pdf.exists():
        raise WordExportError(f"Word automation failed: {result.stderr.strip()}")
