"""Every error of the files of Screen 3, New claim. Only rules here: nothing is read or saved."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from app.core.dates import Month, months_between, write_date
from app.core.file_kind import REGISTERS, FileKind
from app.core.finding import Finding
from app.setup.claim_period import check_time_limit

# From the portal, one for each month. With what the client calls each
MONTHLY = {FileKind.TWO_B: "2B", FileKind.GSTR_1: "GSTR-1", FileKind.GSTR_3B: "3B"}
NEEDED = (FileKind.TWO_B, FileKind.GSTR_1)
FINAL_2B_FROM = Month(2024, 10)  # when IMS began
WhyClosed = Callable[[Month], Finding | None]  # why a month can't be in this claim


@dataclass(frozen=True)
class UploadedFile:
    """What the rules need to know of a file."""

    id: int
    kind: FileKind | None  # None if it's neither
    error: Finding | None = None  # why it couldn't be read
    month: Month | None = None
    gstin: str = ""
    latest_date: date | None = None
    documents: frozenset[tuple] = frozenset()  # type, GSTIN, number and year of each
    fingerprint: str = ""


@dataclass(frozen=True)
class UploadCheck:
    files: dict[int, Finding] = field(default_factory=dict)  # by file
    missing: dict[tuple[FileKind, Month], Finding] = field(default_factory=dict)
    due_dates: dict[Month, Finding] = field(default_factory=dict)
    ticks: dict[FileKind, Finding] = field(default_factory=dict)
    has_months: bool = True

    @property
    def findings(self) -> list[Finding]:
        parts = (self.files, self.missing, self.due_dates, self.ticks)
        return [finding for part in parts for finding in part.values()]

    @property
    def ready(self) -> bool:
        return self.has_months and not self.findings


def needs_final_tick(months: Sequence[Month]) -> bool:
    return any(month >= FINAL_2B_FROM for month in months)


def months_of(
    files: Sequence[UploadedFile],
    client_gstin: str,
    before: Sequence[Month],
    why_closed: WhyClosed,
) -> list[Month]:
    """The claim's months: from its first 2B or GSTR-1 to its last, with any in between.

    A month that can't be claimed isn't in it, and nothing can be claimed across one. If that
    parts the files, the claim stays with the months it had before. A 3B gives a month only if
    there's no 2B or GSTR-1 yet.
    """
    own = [file for file in files if file.month and file.gstin == client_gstin]
    found = {file.month for file in own if file.kind in NEEDED} or {file.month for file in own}
    groups: list[list[Month]] = []
    for month in sorted(month for month in found if not why_closed(month)):
        between = months_between(groups[-1][-1].next, month) if groups else []
        if between and not any(map(why_closed, between)):
            groups[-1] += between
        else:
            groups.append([month])
    return max(groups, key=lambda group: len({*group} & {*before}), default=[])


def check_upload(
    files: Sequence[UploadedFile],
    due_dates: Mapping[Month, date | None],
    client_gstin: str,
    why_closed: WhyClosed,
    today: date,
    *,
    months_picked: bool,
    final_2b_ticked: bool,
    register_ticked: bool,
) -> UploadCheck:
    """The files are in the order they were uploaded. Each error is for its own file.

    The due dates are of the claim's months, in order.
    """
    months = list(due_dates)
    two_bs = [file for file in files if file.kind is FileKind.TWO_B]
    monthly = [file for file in files if file.kind in MONTHLY]
    registers = [file for file in files if file.kind in REGISTERS]

    def outside(file: UploadedFile) -> Finding:
        this = f"this {MONTHLY[file.kind]}"
        if months_picked:
            return Finding("Not in these months", f"Change From or To, or remove {this}")
        return Finding("Months not together", f"Remove {this}, and claim {file.month} separately")

    found: dict[int, Finding] = {file.id: file.error for file in files if file.error}
    for file in monthly:
        if file.id not in found and (finding := _check_monthly(file, client_gstin, why_closed)):
            found[file.id] = finding
        elif file.id not in found and file.month not in months:
            found[file.id] = outside(file)
    _find_repeats(monthly, registers, found)

    ticks = {}
    if needs_final_tick([f.month for f in two_bs if f.id not in found]) and not final_2b_ticked:
        line = "Tick it, or upload the final 2B"
        ticks[FileKind.TWO_B] = Finding("Final 2B not ticked", line)
    if registers and not register_ticked:
        line = "Tick it, or remove the registers"
        ticks[FileKind.REGISTER] = Finding("Client not ticked", line)
    there = {(file.kind, file.month) for file in monthly}
    missing = {
        (kind, month): Finding(f"{MONTHLY[kind]} missing", f"Upload the {MONTHLY[kind]} of {month}")
        for month in months
        for kind in NEEDED
        if (kind, month) not in there
    }
    late = {
        month: finding
        for month, due_date in due_dates.items()
        if (finding := check_time_limit(month, due_date, today))
    }
    return UploadCheck(found, missing, late, ticks, has_months=bool(months))


def _check_monthly(file: UploadedFile, client_gstin: str, why_closed: WhyClosed) -> Finding | None:
    name = MONTHLY[file.kind]
    if file.gstin != client_gstin:
        line = f"Upload this client's {name}. This one is for {file.gstin}"
        return Finding("Another GSTIN", line)
    if finding := why_closed(file.month):
        return finding
    if file.latest_date and file.latest_date > file.month.last_day:
        line = f"Upload the right {name}. This one has a bill of {write_date(file.latest_date)}"
        return Finding("Wrong month", line)
    return None


def _find_repeats(
    monthly: Sequence[UploadedFile], registers: Sequence[UploadedFile], found: dict[int, Finding]
) -> None:
    """Shown beside the later file, and only if the file has no error of its own."""
    earlier: dict[tuple, set[tuple]] = {}
    for file in monthly:
        if file.id in found:
            continue
        seen = earlier.setdefault((file.kind, file.month), set())
        if seen & file.documents:
            found[file.id] = Finding("Uploaded twice", f"Remove one of the {file.month} files")
        else:
            seen.update(file.documents)

    fingerprints = set()
    for file in registers:
        if file.id in found:
            continue
        if (file.kind, file.fingerprint) in fingerprints:
            line = "Remove one, so its items don't double"
            found[file.id] = Finding("Uploaded twice", line)
        fingerprints.add((file.kind, file.fingerprint))
