import subprocess
import sys
from pathlib import Path

import pytest

from clausebook import pdf_process
from clausebook.pdf import UnreadablePdfError
from clausebook.pdf_process import read_pdf_in_process

CONTRACT = Path(__file__).parents[2] / "data/contracts/cyberian-outpost-cnet.pdf"

# Like the start-up file of a host: it has no `if __name__ == "__main__"`.
HOST = """
import sys, anyio
from pathlib import Path
from clausebook.pdf_process import read_pdf_in_process

print("host started")
document = anyio.run(read_pdf_in_process, Path(sys.argv[1]).read_bytes(), 60)
print(len(document.pages), "pages")
"""


async def test_reads_a_contract() -> None:
    document = await read_pdf_in_process(CONTRACT.read_bytes(), 60)
    assert len(document.pages) == 5


async def test_passes_on_why_a_file_was_refused() -> None:
    with pytest.raises(UnreadablePdfError, match="The limit is 2 pages"):
        await read_pdf_in_process(CONTRACT.read_bytes(), 2)


async def test_a_reader_that_hangs_is_stopped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pdf_process, "_TIMEOUT_SECONDS", 0.01)
    with pytest.raises(UnreadablePdfError, match="too long"):
        await read_pdf_in_process(CONTRACT.read_bytes(), 60)


def test_does_not_start_the_host_program_again(tmp_path: Path) -> None:
    host = tmp_path / "host.py"
    host.write_text(HOST)
    result = subprocess.run(
        [sys.executable, host, CONTRACT], capture_output=True, text=True, timeout=30, check=True
    )
    assert result.stdout == "host started\n5 pages\n"
