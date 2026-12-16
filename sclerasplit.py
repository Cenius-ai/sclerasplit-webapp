#!/usr/bin/env python3
"""ScleraSplit - split a written total across named parts by exact ratios.

Reads typed lines of the form ``<total> <NAME>:<ratio> ...`` from stdin or
from the file named by ``-f/--file``, then prints one fixed-width ASCII table
per line.  Amounts are allocated in whole quanta of the total's written
precision using the largest-remainder (Hamilton) method, so the parts always
sum back to the total exactly.  Any line that cannot reconcile is printed as a
single NOT RECONCILED row carrying a short reason and the raw line.

Standard library only; run with ``python3 sclerasplit.py``.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from fractions import Fraction
from typing import BinaryIO, Iterable, Iterator, Sequence, TextIO, Union

PROG = "sclerasplit"

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_NOT_RECONCILED = 2

OUTCOME_RECONCILED = "reconciled"
OUTCOME_NOT_RECONCILED = "not_reconciled"

#: Plain decimal numerals only: optional sign, optional fractional part.
NUMBER_PATTERN = re.compile(r"^[+-]?[0-9]+(?:\.[0-9]+)?$")

COL_PART_MIN = 16
COL_RATIO = 8
COL_SHARE = 11
COL_AMOUNT = 14

SHORT_USAGE = "usage: python3 sclerasplit.py [-h] [-f PATH]"

EXIT_LEGEND = (
    "0 all lines reconciled; 1 usage error or fatal stdin/setup error; "
    "2 at least one line NOT RECONCILED"
)

HELP_TEXT = """{usage}

ScleraSplit - split a written total across named parts by exact ratios.
Reads typed lines from stdin (default) or from a file, prints one ASCII table
per line, and flags any line that does not reconcile.

INVOCATION
  python3 sclerasplit.py < lines.txt
  python3 sclerasplit.py -f examples/sample.txt
  printf '100 A:1 B:1\\n' | python3 sclerasplit.py

OPTIONS
  -h, --help           print this help text to stdout and exit 0
  -f PATH, --file PATH read the typed lines from PATH instead of stdin

INPUT LINE GRAMMAR
  <total> <NAME>:<ratio> [<NAME>:<ratio> ...]

  * The first token is the total; every token after it is a part, given as
    NAME:ratio with exactly one colon and a non-empty name.
  * Part names are any run of characters that are neither whitespace nor ':'.
  * Total and ratio tokens are plain decimal numerals only:
    [+-]?[0-9]+(\\.[0-9]+)?  Exponent (1e-3) and slash (1/2) forms are
    rejected as non-numeric.
  * Blank lines and lines whose first non-space character is '#' are skipped.
  * The number of fractional digits written in the total fixes the quantum:
    '1.00' splits into hundredths, '1' splits in whole units only.

OUTPUT COLUMNS
  PART    the part name, ASCII-escaped ('\\' -> '\\\\', non-printable and
          non-ASCII -> \\uXXXX), left-justified in a column that is at least
          16 characters wide
  RATIO   the ratio exactly as written, right-justified in 8 characters
  SHARE   ratio / sum(ratios) * 100 to four decimals with a '%' sign,
          right-justified in 11 characters; printed for a zero total too
  AMOUNT  the allocated amount at the total's written precision,
          right-justified in 14 characters
  STATUS  the final column, one space after AMOUNT; '*' marks a part that
          absorbed one leftover quantum, blank otherwise
  TOTAL   the closing row of each block: ratio sum, 100.0000%, total amount

  A line that cannot reconcile prints instead as a single row:
    NOT RECONCILED  line N: <reason> -> <raw line, ASCII-escaped>
  and the run continues with the remaining lines.

EXAMPLES
  printf '100.00 A:1 B:1 C:1\\n' | python3 sclerasplit.py
  python3 sclerasplit.py -f examples/sample.txt

EXIT CODES
  {legend}
""".format(usage=SHORT_USAGE, legend=EXIT_LEGEND)


class LineRejected(Exception):
    """A single input line cannot be parsed or cannot reconcile."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class UsageError(Exception):
    """The command line itself is unusable (bad flag, missing argument)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class SetupError(Exception):
    """The input source could not be opened or read."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NoInputLines(Exception):
    """The input contained no line that carried a split."""


@dataclass(frozen=True)
class Part:
    """One named part of a reconciled line."""

    index: int
    name: str
    name_escaped: str
    ratio: Fraction
    ratio_text: str
    share_pct: Fraction
    share_display: str
    amount_quanta: int
    amount_display: str
    absorbed_remainder: bool


@dataclass(frozen=True)
class InputLine:
    """One typed input line and its outcome."""

    index: int
    raw: str
    total_token: str
    part_tokens: tuple[str, ...]
    outcome: str
    reason: str
    total: Fraction | None
    decimal_places: int | None
    parts: tuple[Part, ...]

    @property
    def reconciled(self) -> bool:
        return self.outcome == OUTCOME_RECONCILED


def escape_ascii(text: str) -> str:
    """Render *text* as printable ASCII with unambiguous escapes."""
    pieces: list[str] = []
    for char in text:
        code = ord(char)
        if char == "\\":
            pieces.append("\\\\")
        elif 0x20 <= code <= 0x7E:
            pieces.append(char)
        elif code <= 0xFFFF:
            pieces.append("\\u%04x" % code)
        else:
            pieces.append("\\U%08x" % code)
    return "".join(pieces)


def format_quanta(quanta: int, decimal_places: int) -> str:
    """Render an integer quantum count at *decimal_places* decimal places."""
    if decimal_places == 0:
        return str(quanta)
    whole, fraction = divmod(quanta, 10 ** decimal_places)
    return "%d.%0*d" % (whole, decimal_places, fraction)


def format_ratio_sum(ratio_sum: Fraction) -> str:
    """Render a sum of plain-decimal ratios without trailing zeros."""
    text = None
    for places in range(0, 33):
        scale = 10 ** places
        if scale % ratio_sum.denominator == 0:
            scaled = ratio_sum.numerator * (scale // ratio_sum.denominator)
            text = format_quanta(scaled, places)
            break
    if text is None:  # ratios are decimals, so a terminating form always exists
        return str(ratio_sum)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def format_share(ratio: Fraction, ratio_sum: Fraction) -> tuple[Fraction, str]:
    """Return the exact percentage share and its 4-decimal display text."""
    share = ratio / ratio_sum * 100
    scaled = share.numerator * 10000
    whole, remainder = divmod(scaled, share.denominator)
    if 2 * remainder >= share.denominator:  # half-up, applied to an exact rational
        whole += 1
    return share, "%d.%04d%%" % (whole // 10000, whole % 10000)


def _parse_decimal(token: str, label: str) -> tuple[Fraction, int]:
    if not NUMBER_PATTERN.match(token):
        raise LineRejected("non-numeric %s" % label)
    _, _, fractional = token.partition(".")
    return Fraction(token), len(fractional)


def _parse_part_token(token: str) -> tuple[str, str, Fraction]:
    if token.count(":") != 1:
        raise LineRejected("malformed part token")
    name, _, ratio_text = token.partition(":")
    if not name:
        raise LineRejected("empty part name")
    ratio, _ = _parse_decimal(ratio_text, "ratio")
    return name, ratio_text, ratio


def _allocate(
    total: Fraction,
    decimal_places: int,
    ratio_texts: Sequence[str],
    names: Sequence[str],
    ratios: Sequence[Fraction],
    ratio_sum: Fraction,
) -> tuple[Part, ...]:
    """Hand out whole quanta by largest remainder, ties to the earliest part."""
    total_quanta_fraction = total * (10 ** decimal_places)
    if total_quanta_fraction.denominator != 1:
        raise LineRejected("allocation sum check failed")
    total_quanta = total_quanta_fraction.numerator

    shares = [Fraction(total_quanta) * ratio / ratio_sum for ratio in ratios]
    quanta = [share.numerator // share.denominator for share in shares]
    remainders = [share - quanta[i] for i, share in enumerate(shares)]

    leftover = total_quanta - sum(quanta)
    if leftover < 0 or leftover > len(shares):
        raise LineRejected("allocation sum check failed")
    order = sorted(range(len(shares)), key=lambda i: (-remainders[i], i))
    absorbed = set(order[:leftover])
    for index in absorbed:
        quanta[index] += 1

    if sum(quanta) != total_quanta:  # last line of defence against a wrong split
        raise LineRejected("allocation sum check failed")

    parts: list[Part] = []
    for index, (name, ratio_text, ratio, share) in enumerate(
        zip(names, ratio_texts, ratios, shares)
    ):
        share_pct, share_display = format_share(ratio, ratio_sum)
        parts.append(
            Part(
                index=index,
                name=name,
                name_escaped=escape_ascii(name),
                ratio=ratio,
                ratio_text=ratio_text,
                share_pct=share_pct,
                share_display=share_display,
                amount_quanta=quanta[index],
                amount_display=format_quanta(quanta[index], decimal_places),
                absorbed_remainder=index in absorbed,
            )
        )
    return tuple(parts)


def _build_line(raw: str, index: int, tokens: Sequence[str]) -> InputLine:
    total_token = tokens[0]
    part_tokens = tuple(tokens[1:])
    if ":" in total_token:
        raise LineRejected("missing total")
    total, decimal_places = _parse_decimal(total_token, "total")
    if not part_tokens:
        raise LineRejected("no parts")

    names: list[str] = []
    ratio_texts: list[str] = []
    ratios: list[Fraction] = []
    for token in part_tokens:
        name, ratio_text, ratio = _parse_part_token(token)
        names.append(name)
        ratio_texts.append(ratio_text)
        ratios.append(ratio)

    if total < 0:
        raise LineRejected("negative total")
    if any(ratio < 0 for ratio in ratios):
        raise LineRejected("negative ratio")
    ratio_sum = sum(ratios, Fraction(0))
    if ratio_sum <= 0:
        raise LineRejected("zero ratio sum")

    parts = _allocate(total, decimal_places, ratio_texts, names, ratios, ratio_sum)
    return InputLine(
        index=index,
        raw=raw,
        total_token=total_token,
        part_tokens=part_tokens,
        outcome=OUTCOME_RECONCILED,
        reason="",
        total=total,
        decimal_places=decimal_places,
        parts=parts,
    )


def evaluate_line(raw: str, index: int) -> InputLine:
    """Parse, validate and split one typed line."""
    tokens = raw.split()
    try:
        if not tokens:
            raise LineRejected("missing total")
        return _build_line(raw, index, tokens)
    except LineRejected as rejected:
        return InputLine(
            index=index,
            raw=raw,
            total_token=tokens[0] if tokens else "",
            part_tokens=tuple(tokens[1:]),
            outcome=OUTCOME_NOT_RECONCILED,
            reason=rejected.reason,
            total=None,
            decimal_places=None,
            parts=(),
        )


def _layout_row(
    part: str,
    ratio: str,
    share: str,
    amount: str,
    status: str,
    part_width: int,
) -> str:
    row = "%s%s%s%s %s" % (
        part.ljust(part_width),
        ratio.rjust(COL_RATIO),
        share.rjust(COL_SHARE),
        amount.rjust(COL_AMOUNT),
        status,
    )
    return row.rstrip()


def render_table(line: InputLine) -> list[str]:
    """Render a reconciled line as its ASCII table block."""
    part_width = max(
        [COL_PART_MIN] + [len(part.name_escaped) for part in line.parts]
    )
    rows = [_layout_row("PART", "RATIO", "SHARE", "AMOUNT", "STATUS", part_width)]
    for part in line.parts:
        rows.append(
            _layout_row(
                part.name_escaped,
                part.ratio_text,
                part.share_display,
                part.amount_display,
                "*" if part.absorbed_remainder else "",
                part_width,
            )
        )
    ratio_sum = sum((part.ratio for part in line.parts), Fraction(0))
    total_quanta = sum(part.amount_quanta for part in line.parts)
    rows.append(
        _layout_row(
            "TOTAL",
            format_ratio_sum(ratio_sum),
            "100.0000%",
            format_quanta(total_quanta, line.decimal_places or 0),
            "",
            part_width,
        )
    )
    return rows


def render_not_reconciled(line: InputLine) -> str:
    """Render a flagged line as a single NOT RECONCILED row."""
    return "NOT RECONCILED  line %d: %s -> %s" % (
        line.index,
        line.reason,
        escape_ascii(line.raw),
    )


def render_block(line: InputLine) -> list[str]:
    """Render whatever a single input line contributes to stdout."""
    if line.reconciled:
        return render_table(line)
    return [render_not_reconciled(line)]


def strip_eol(text: str) -> str:
    """Remove a trailing newline (and CR of a CRLF pair) from a line."""
    if text.endswith("\n"):
        text = text[:-1]
    if text.endswith("\r"):
        text = text[:-1]
    return text


def read_lines(stream: Union[BinaryIO, TextIO]) -> Iterator[str]:
    """Yield decoded lines from a binary or text stream, one at a time."""
    for chunk in stream:
        if isinstance(chunk, bytes):
            yield chunk.decode("utf-8", errors="replace")
        else:
            yield chunk


def process_lines(lines: Iterable[str], out: TextIO) -> int:
    """Print one block per typed line; return the run's exit code."""
    exit_code = EXIT_OK
    processed = 0
    for line in lines:
        raw = strip_eol(line)
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        processed += 1
        record = evaluate_line(raw, processed)
        if processed > 1:
            out.write("\n")
        for row in render_block(record):
            out.write(row)
            out.write("\n")
        if not record.reconciled:
            exit_code = EXIT_NOT_RECONCILED
    if processed == 0:
        raise NoInputLines()
    return exit_code


class _ArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that reports usage problems instead of exiting."""

    def error(self, message: str) -> None:  # type: ignore[override]
        raise UsageError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog=PROG,
        add_help=False,
        allow_abbrev=False,
        usage=SHORT_USAGE,
    )
    parser.add_argument("-h", "--help", action="store_true", dest="show_help")
    parser.add_argument("-f", "--file", dest="path", metavar="PATH")
    return parser


def parse_options(argv: Sequence[str]) -> argparse.Namespace:
    return build_parser().parse_args(list(argv))


def open_input(path: str) -> BinaryIO:
    """Open *path* for binary reading, reporting the reason it cannot be used."""
    if os.path.isdir(path):
        raise SetupError("'%s' is a directory, not a file" % path)
    try:
        return open(path, "rb")
    except FileNotFoundError:
        raise SetupError("cannot read '%s': no such file or directory" % path)
    except PermissionError:
        raise SetupError("cannot read '%s': permission denied" % path)
    except IsADirectoryError:
        raise SetupError("'%s' is a directory, not a file" % path)
    except OSError as error:
        raise SetupError(
            "cannot read '%s': %s" % (path, error.strerror or "I/O error")
        )


def _report(message: str) -> None:
    sys.stderr.write("%s: error: %s\n" % (PROG, escape_ascii(message)))


def _run_stream(stream: Union[BinaryIO, TextIO], source_name: str) -> int:
    try:
        return process_lines(read_lines(stream), sys.stdout)
    except NoInputLines:
        _report(
            "no input lines in %s: expected lines like '100 A:1 B:1'" % source_name
        )
    except OSError as error:
        _report(
            "cannot read %s: %s" % (source_name, error.strerror or "I/O error")
        )
    return EXIT_USAGE


def main(argv: Sequence[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else list(argv)
    try:
        options = parse_options(arguments)
    except UsageError as error:
        _report(error.message)
        sys.stderr.write(SHORT_USAGE + "\n")
        sys.stderr.write("Try 'python3 sclerasplit.py --help' for usage.\n")
        return EXIT_USAGE

    if options.show_help:
        sys.stdout.write(HELP_TEXT)
        sys.stdout.flush()
        return EXIT_OK

    if options.path is None:
        code = _run_stream(getattr(sys.stdin, "buffer", sys.stdin), "stdin")
    else:
        try:
            handle = open_input(options.path)
        except SetupError as error:
            _report(error.message)
            return EXIT_USAGE
        with handle:
            code = _run_stream(handle, "'%s'" % options.path)
    sys.stdout.flush()
    return code


if __name__ == "__main__":
    sys.exit(main())
