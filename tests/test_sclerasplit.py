"""Regression suite for ScleraSplit. Standard library only.

Run with:  python3 -m unittest discover -s tests
"""

from __future__ import annotations

import io
import os
import pathlib
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import sclerasplit  # noqa: E402  (import after the sys.path fix)

SCRIPT = str(ROOT / "sclerasplit.py")


def run_cli(args: list[str], stdin_bytes: bytes = b"") -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, SCRIPT] + args,
        input=stdin_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def run_process(lines: list[str]) -> tuple[str, int]:
    out = io.StringIO()
    code = sclerasplit.process_lines(lines, out)
    return out.getvalue(), code


def blocks_of(output: str) -> list[list[str]]:
    return [
        chunk.splitlines()
        for chunk in output.rstrip("\n").split("\n\n")
        if chunk.strip()
    ]


def parse_block(lines: list[str]) -> list[dict[str, str]]:
    """Split a rendered table block into column dictionaries."""
    header = lines[0]
    part_width = header.index("RATIO") - (sclerasplit.COL_RATIO - len("RATIO"))
    rows: list[dict[str, str]] = []
    for line in lines[1:]:
        padded = line.ljust(part_width + 35)
        rows.append(
            {
                "part": padded[:part_width].rstrip(),
                "ratio": padded[part_width : part_width + 8].strip(),
                "share": padded[part_width + 8 : part_width + 19].strip(),
                "amount": padded[part_width + 19 : part_width + 33].strip(),
                "status": padded[part_width + 34].strip(),
            }
        )
    return rows


def only_block(raw: str) -> list[dict[str, str]]:
    record = sclerasplit.evaluate_line(raw, 1)
    return parse_block(sclerasplit.render_table(record))


def is_printable_ascii(data: bytes) -> bool:
    return all(byte == 0x0A or 0x20 <= byte <= 0x7E for byte in data)


class NumericGrammarTests(unittest.TestCase):
    def test_plain_decimal_forms_are_accepted(self) -> None:
        record = sclerasplit.evaluate_line("+100.50 A:1", 1)
        self.assertTrue(record.reconciled)
        self.assertEqual(record.total, Fraction("100.50"))
        self.assertEqual(record.decimal_places, 2)
        self.assertEqual(record.parts[0].amount_display, "100.50")

    def test_exponent_total_is_not_numeric(self) -> None:
        record = sclerasplit.evaluate_line("1e2 A:1 B:1", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "non-numeric total")
        self.assertEqual(
            sclerasplit.render_block(record),
            ["NOT RECONCILED  line 1: non-numeric total -> 1e2 A:1 B:1"],
        )

    def test_slash_total_is_not_numeric(self) -> None:
        record = sclerasplit.evaluate_line("1/2 A:1 B:1", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "non-numeric total")

    def test_exponent_ratio_is_not_numeric(self) -> None:
        record = sclerasplit.evaluate_line("100 A:1e-3 B:1", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "non-numeric ratio")

    def test_slash_ratio_is_not_numeric(self) -> None:
        record = sclerasplit.evaluate_line("100 A:1/2 B:1", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "non-numeric ratio")

    def test_single_part_takes_the_whole_total(self) -> None:
        rows = only_block("100 A:1")
        self.assertEqual(rows[0]["part"], "A")
        self.assertEqual(rows[0]["share"], "100.0000%")
        self.assertEqual(rows[0]["amount"], "100")
        self.assertEqual(rows[1]["part"], "TOTAL")
        self.assertEqual(rows[1]["amount"], "100")

    def test_empty_part_name_is_rejected(self) -> None:
        record = sclerasplit.evaluate_line("100 :1 B:2", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "empty part name")

    def test_part_token_without_colon_is_rejected(self) -> None:
        record = sclerasplit.evaluate_line("100 A B:1", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "malformed part token")

    def test_part_token_with_two_colons_is_rejected(self) -> None:
        record = sclerasplit.evaluate_line("100 A:1:2 B:1", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "malformed part token")

    def test_missing_total_is_rejected(self) -> None:
        record = sclerasplit.evaluate_line("A:1 B:2", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "missing total")

    def test_line_without_parts_is_rejected(self) -> None:
        record = sclerasplit.evaluate_line("100", 1)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "no parts")

    def test_non_ascii_part_name_is_accepted(self) -> None:
        record = sclerasplit.evaluate_line("100 café:1 B:1", 1)
        self.assertTrue(record.reconciled)
        rows = parse_block(sclerasplit.render_table(record))
        self.assertEqual(rows[0]["part"], "caf\\u00e9")
        self.assertEqual([rows[0]["amount"], rows[1]["amount"]], ["50", "50"])

    def test_blank_and_comment_lines_are_skipped(self) -> None:
        output, code = run_process(
            ["\n", "   \n", "# lunch\n", "  # indented comment\n", "100 A:1\n"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(len(blocks_of(output)), 1)
        self.assertEqual(blocks_of(output)[0][0].split()[0], "PART")

    def test_comments_alone_leave_no_output_and_no_lines(self) -> None:
        out = io.StringIO()
        with self.assertRaises(sclerasplit.NoInputLines):
            sclerasplit.process_lines(["# lunch\n", "\n"], out)
        self.assertEqual(out.getvalue(), "")


class SplitEngineTests(unittest.TestCase):
    def test_even_split_marks_nothing(self) -> None:
        rows = only_block("120.00 A:1 B:1 C:1")
        self.assertEqual([row["amount"] for row in rows[:3]], ["40.00"] * 3)
        self.assertEqual([row["status"] for row in rows[:3]], ["", "", ""])
        self.assertEqual(rows[3]["amount"], "120.00")

    def test_one_leftover_quantum_goes_to_the_first_part(self) -> None:
        rows = only_block("100.00 A:1 B:1 C:1")
        self.assertEqual([row["amount"] for row in rows[:3]], ["33.34", "33.33", "33.33"])
        self.assertEqual([row["status"] for row in rows[:3]], ["*", "", ""])

    def test_quantum_follows_the_written_precision(self) -> None:
        whole = only_block("1 A:1 B:1")
        self.assertEqual([row["amount"] for row in whole[:2]], ["1", "0"])
        self.assertEqual([row["status"] for row in whole[:2]], ["*", ""])

        cents = only_block("1.00 A:1 B:1")
        self.assertEqual([row["amount"] for row in cents[:2]], ["0.50", "0.50"])
        self.assertEqual([row["status"] for row in cents[:2]], ["", ""])

    def test_five_cents_splits_three_and_two(self) -> None:
        rows = only_block("0.05 A:1 B:1")
        self.assertEqual([row["amount"] for row in rows[:2]], ["0.03", "0.02"])
        self.assertEqual([row["status"] for row in rows[:2]], ["*", ""])

    def test_weighted_split_sums_to_the_total(self) -> None:
        rows = only_block("100.00 A:1 B:2 C:3")
        self.assertEqual(
            [row["amount"] for row in rows[:3]], ["16.67", "33.33", "50.00"]
        )
        self.assertEqual([row["status"] for row in rows[:3]], ["*", "", ""])
        allocated = sum(Fraction(row["amount"]) for row in rows[:3])
        self.assertEqual(allocated, Fraction("100.00"))

    def test_tie_break_prefers_the_earliest_part(self) -> None:
        rows = only_block("87.35 Groceries:5 Delivery:3 Tip:2")
        self.assertEqual(
            [row["amount"] for row in rows[:3]], ["43.68", "26.20", "17.47"]
        )
        self.assertEqual([row["status"] for row in rows[:3]], ["*", "", ""])

    def test_zero_total_reconciles_with_hundred_percent_shares(self) -> None:
        record = sclerasplit.evaluate_line("0 A:1 B:1", 1)
        self.assertTrue(record.reconciled)
        rows = parse_block(sclerasplit.render_table(record))
        self.assertEqual([row["share"] for row in rows[:2]], ["50.0000%", "50.0000%"])
        self.assertEqual([row["amount"] for row in rows[:2]], ["0", "0"])
        self.assertEqual([row["status"] for row in rows[:2]], ["", ""])
        self.assertEqual(rows[2]["part"], "TOTAL")
        self.assertEqual(rows[2]["share"], "100.0000%")
        self.assertEqual(rows[2]["amount"], "0")


class ReconciliationTests(unittest.TestCase):
    def test_zero_ratio_sum_is_flagged(self) -> None:
        record = sclerasplit.evaluate_line("100 A:0 B:0", 2)
        self.assertFalse(record.reconciled)
        self.assertEqual(record.reason, "zero ratio sum")
        self.assertEqual(
            sclerasplit.render_block(record),
            ["NOT RECONCILED  line 2: zero ratio sum -> 100 A:0 B:0"],
        )

    def test_negative_ratio_is_flagged(self) -> None:
        record = sclerasplit.evaluate_line("100 A:1 B:-1", 1)
        self.assertEqual(record.reason, "negative ratio")
        self.assertIn("100 A:1 B:-1", sclerasplit.render_block(record)[0])

    def test_negative_total_is_flagged(self) -> None:
        record = sclerasplit.evaluate_line("-100.00 A:1 B:1", 1)
        self.assertEqual(record.reason, "negative total")
        self.assertIn("-100.00 A:1 B:1", sclerasplit.render_block(record)[0])

    def test_bad_ratio_is_flagged_with_the_raw_line(self) -> None:
        record = sclerasplit.evaluate_line("100 A:1 B:x", 4)
        self.assertEqual(record.reason, "non-numeric ratio")
        self.assertEqual(
            sclerasplit.render_block(record),
            ["NOT RECONCILED  line 4: non-numeric ratio -> 100 A:1 B:x"],
        )

    def test_bad_line_does_not_stop_the_good_ones(self) -> None:
        output, code = run_process(["120.00 A:1 B:1\n", "100 A:0 B:0\n"])
        self.assertEqual(code, 2)
        blocks = blocks_of(output)
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0][0].split()[0], "PART")
        self.assertTrue(blocks[1][0].startswith("NOT RECONCILED  line 2:"))
        self.assertIn("100 A:0 B:0", blocks[1][0])

    def test_line_index_counts_only_content_lines(self) -> None:
        output, code = run_process(["# note\n", "\n", "100 A:0 B:0\n"])
        self.assertEqual(code, 2)
        self.assertIn("line 1:", output)

    def test_allocation_sum_check_is_the_last_line_of_defence(self) -> None:
        record = sclerasplit.evaluate_line("100.00 A:1 B:1 C:1", 1)
        allocated = sum(part.amount_quanta for part in record.parts)
        self.assertEqual(allocated, 10000)
        self.assertEqual(sum(1 for part in record.parts if part.absorbed_remainder), 1)


class EscapingTests(unittest.TestCase):
    def test_part_names_are_ascii_escaped(self) -> None:
        rows = only_block("100 café:1 B:1")
        self.assertEqual(rows[0]["part"], "caf\\u00e9")

    def test_backslash_and_control_characters_are_escaped(self) -> None:
        rows = only_block("100 A\\B:1 C\x07:1")
        self.assertEqual(rows[0]["part"], "A\\\\B")
        self.assertEqual(rows[1]["part"], "C\\u0007")

    def test_flagged_raw_line_is_escaped(self) -> None:
        record = sclerasplit.evaluate_line("100\tcaf\u00e9:0 B:0", 1)
        row = sclerasplit.render_block(record)[0]
        self.assertIn("100\\u0009caf\\u00e9:0 B:0", row)
        self.assertEqual(record.reason, "zero ratio sum")

    def test_escape_helper_keeps_printable_ascii(self) -> None:
        self.assertEqual(sclerasplit.escape_ascii("plain-ASCII 42!"), "plain-ASCII 42!")
        self.assertEqual(sclerasplit.escape_ascii("\\"), "\\\\")
        self.assertEqual(sclerasplit.escape_ascii("\u00e9"), "\\u00e9")
        self.assertEqual(sclerasplit.escape_ascii("\x1b"), "\\u001b")

    def test_stdout_and_stderr_are_printable_ascii(self) -> None:
        payload = "100 café:1 B:1\n100 A:0 B:0\n100\tA\\B:1 C:2\n".encode("utf-8")
        result = run_cli([], payload)
        self.assertEqual(result.returncode, 2)
        self.assertTrue(is_printable_ascii(result.stdout), result.stdout)
        self.assertTrue(is_printable_ascii(result.stderr), result.stderr)

        failure = run_cli(["-f", "caf\u00e9-missing.txt"])
        self.assertEqual(failure.returncode, 1)
        self.assertTrue(is_printable_ascii(failure.stdout + failure.stderr))

    def test_invalid_utf8_bytes_become_replacement_characters(self) -> None:
        payload = b"100 caf\xff:1 B:1\n"
        result = run_cli([], payload)
        self.assertEqual(result.returncode, 0)
        self.assertIn(b"caf\\ufffd", result.stdout)


class TableLayoutTests(unittest.TestCase):
    def test_header_labels_and_total_row(self) -> None:
        record = sclerasplit.evaluate_line("120.00 A:1 B:1", 1)
        lines = sclerasplit.render_table(record)
        header = lines[0]
        self.assertTrue(header.startswith("PART"))
        for label in ("PART", "RATIO", "SHARE", "AMOUNT", "STATUS"):
            self.assertIn(label, header)
        # The STATUS label starts where the one-character '*' column starts:
        # part column + 8 (RATIO) + 11 (SHARE) + 14 (AMOUNT) + 1 space.
        self.assertEqual(
            header.index("STATUS"),
            header.index("RATIO") - (sclerasplit.COL_RATIO - len("RATIO"))
            + sclerasplit.COL_RATIO
            + sclerasplit.COL_SHARE
            + sclerasplit.COL_AMOUNT
            + 1,
        )
        amount_column_start = header.index("RATIO") - 3 + 8 + 11
        self.assertEqual(header.index("STATUS"), amount_column_start + 14 + 1)

        rows = parse_block(lines)
        self.assertEqual([row["share"] for row in rows[:2]], ["50.0000%", "50.0000%"])
        self.assertEqual([row["amount"] for row in rows[:2]], ["60.00", "60.00"])
        self.assertEqual([row["status"] for row in rows[:2]], ["", ""])
        self.assertEqual(rows[2]["part"], "TOTAL")
        self.assertEqual(rows[2]["ratio"], "2")
        self.assertEqual(rows[2]["share"], "100.0000%")
        self.assertEqual(rows[2]["amount"], "120.00")

    def test_star_sits_in_the_first_status_character(self) -> None:
        record = sclerasplit.evaluate_line("100.00 A:1 B:1 C:1", 1)
        lines = sclerasplit.render_table(record)
        header = lines[0]
        part_width = header.index("RATIO") - (sclerasplit.COL_RATIO - len("RATIO"))
        status_column = (
            part_width
            + sclerasplit.COL_RATIO
            + sclerasplit.COL_SHARE
            + sclerasplit.COL_AMOUNT
            + 1
        )
        self.assertEqual(header.index("STATUS"), status_column)

        self.assertEqual(lines[1][status_column], "*")
        self.assertEqual(len(lines[1]), status_column + 1)
        # B and C have a blank STATUS cell, so the padded row has nothing there.
        for line in lines[2:4]:
            self.assertLessEqual(len(line), status_column)
            self.assertNotIn("*", line)
        rows = parse_block(lines)
        self.assertEqual(
            [row["amount"] for row in rows[:3]], ["33.34", "33.33", "33.33"]
        )
        self.assertEqual([row["status"] for row in rows[:3]], ["*", "", ""])

    def test_part_column_widens_and_keeps_other_columns_aligned(self) -> None:
        name = "abcdefghijklmnopqrst"  # 20 characters, escaped form is identical
        record = sclerasplit.evaluate_line("100.00 %s:1 B:1" % name, 1)
        lines = sclerasplit.render_table(record)
        self.assertTrue(lines[1].startswith(name))
        self.assertEqual(lines[1][:20], name)
        self.assertEqual(lines[0].index("RATIO"), 20 + (8 - 5))
        self.assertEqual(lines[0].index("SHARE"), 20 + 8 + (11 - 5))
        self.assertEqual(lines[0].index("AMOUNT"), 20 + 8 + 11 + (14 - 6))
        self.assertEqual(lines[0].index("STATUS"), 20 + 8 + 11 + 14 + 1)
        self.assertEqual(len(lines[0]), 20 + 8 + 11 + 14 + 1 + len("STATUS"))
        for part_line in lines[1:]:
            padded = part_line.ljust(20 + 35)
            self.assertEqual(padded[20 + 8 : 20 + 19].strip()[-1], "%")
        rows = parse_block(lines)
        self.assertEqual(rows[0]["amount"], "50.00")
        self.assertEqual(rows[1]["amount"], "50.00")
        self.assertEqual(rows[2]["part"], "TOTAL")

    def test_ratio_column_echoes_the_ratios_as_written(self) -> None:
        rows = only_block("100.00 A:1 B:2 C:3")
        self.assertEqual([row["ratio"] for row in rows[:3]], ["1", "2", "3"])
        self.assertEqual(
            [row["share"] for row in rows[:3]],
            ["16.6667%", "33.3333%", "50.0000%"],
        )
        self.assertEqual([row["amount"] for row in rows[:3]], ["16.67", "33.33", "50.00"])
        self.assertEqual(rows[3]["ratio"], "6")

    def test_blocks_are_separated_by_a_blank_line(self) -> None:
        output, code = run_process(["100 A:1 B:1\n", "150.00 X:1 Y:2\n"])
        self.assertEqual(code, 0)
        self.assertEqual(output.count("\n\n"), 1)
        self.assertFalse(output.endswith("\n\n"))
        blocks = blocks_of(output)
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0][1].split()[0], "A")
        self.assertEqual(blocks[1][1].split()[0], "X")


class ExitCodeTests(unittest.TestCase):
    def test_two_stdin_lines_print_two_blocks_and_exit_zero(self) -> None:
        result = run_cli([], b"100 A:1 B:1 C:1\n150.00 X:1 Y:2\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")
        blocks = blocks_of(result.stdout.decode("ascii"))
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0][1].split()[0], "A")
        self.assertEqual(blocks[1][1].split()[0], "X")

    def test_file_input_matches_stdin_byte_for_byte(self) -> None:
        lines = "100 A:1 B:1 C:1\n150.00 X:1 Y:2\n"
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "lines.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(lines)
            from_file = run_cli(["-f", path])
            from_stdin = run_cli([], lines.encode("utf-8"))
            long_flag = run_cli(["--file", path])
        self.assertEqual(from_file.returncode, 0)
        self.assertEqual(from_file.stdout, from_stdin.stdout)
        self.assertEqual(long_flag.stdout, from_stdin.stdout)

    def test_directory_path_is_a_fatal_setup_error(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            result = run_cli(["-f", folder])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        stderr = result.stderr.decode("ascii").splitlines()
        self.assertEqual(len(stderr), 1)
        self.assertTrue(stderr[0].startswith("sclerasplit: error:"))
        self.assertIn(folder, stderr[0])

    def test_missing_path_names_the_path(self) -> None:
        result = run_cli(["-f", "missing.txt"])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        stderr = result.stderr.decode("ascii")
        self.assertEqual(len(stderr.splitlines()), 1)
        self.assertTrue(stderr.startswith("sclerasplit: error:"))
        self.assertIn("missing.txt", stderr)

    def test_path_below_a_file_is_a_fatal_setup_error(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "lines.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("100 A:1 B:1\n")
            result = run_cli(["-f", os.path.join(path, "child")])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        stderr = result.stderr.decode("ascii")
        self.assertTrue(stderr.startswith("sclerasplit: error:"))
        self.assertEqual(len(stderr.splitlines()), 1)

    def test_unknown_flag_prints_usage_to_stderr_and_exits_one(self) -> None:
        result = run_cli(["--nope"])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        stderr = result.stderr.decode("ascii")
        self.assertTrue(stderr.startswith("sclerasplit: error:"))
        self.assertIn("usage:", stderr)

    def test_missing_file_argument_exits_one(self) -> None:
        result = run_cli(["-f"])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertTrue(result.stderr.decode("ascii").startswith("sclerasplit: error:"))

    def test_unexpected_positional_argument_exits_one(self) -> None:
        result = run_cli(["lines.txt"])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertIn("usage:", result.stderr.decode("ascii"))

    def test_empty_stdin_is_fatal_with_no_output(self) -> None:
        result = run_cli([])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertIn("no input lines", result.stderr.decode("ascii"))
        self.assertTrue(result.stderr.decode("ascii").startswith("sclerasplit: error:"))

    def test_comments_only_file_is_fatal_with_no_output(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "empty.txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("# nothing here\n\n   \n")
            result = run_cli(["-f", path])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertIn("no input lines", result.stderr.decode("ascii"))

    def test_one_flagged_line_sets_exit_two(self) -> None:
        result = run_cli([], b"100 A:1 B:1\n100 A:0 B:0\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"NOT RECONCILED", result.stdout)

    def test_help_exits_zero_and_carries_the_legend(self) -> None:
        for flag in ("--help", "-h"):
            result = run_cli([flag])
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, b"")
            text = result.stdout.decode("ascii")
            self.assertIn("usage: python3 sclerasplit.py [-h] [-f PATH]", text)
            self.assertIn("<total> <NAME>:<ratio>", text)
            self.assertIn("NOT RECONCILED", text)
            self.assertIn(
                "0 all lines reconciled; 1 usage error or fatal stdin/setup "
                "error; 2 at least one line NOT RECONCILED",
                text,
            )

    def test_errors_only_emit_one_error_line(self) -> None:
        result = run_cli(["-f", "missing.txt"])
        error_lines = [
            line
            for line in result.stderr.decode("ascii").splitlines()
            if line.startswith("sclerasplit: error:")
        ]
        self.assertEqual(len(error_lines), 1)

    def test_ten_thousand_lines_stream_without_error(self) -> None:
        def lines():
            for index in range(10000):
                yield "%d.00 A:1 B:1 C:1\n" % (index + 1)

        out = io.StringIO()
        code = sclerasplit.process_lines(lines(), out)
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertEqual(text.count("PART "), 10000)
        self.assertEqual(text.count("NOT RECONCILED"), 0)

    def test_identical_input_produces_identical_output(self) -> None:
        payload = b"100.00 A:1 B:1 C:1\n0 A:1 B:1\n100 A:0 B:0\n"
        first = run_cli([], payload)
        second = run_cli([], payload)
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(first.returncode, second.returncode)


class DocumentationTests(unittest.TestCase):
    def test_readme_transcript_matches_a_real_run_byte_for_byte(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        marker = "<!-- sclerasplit transcript -->\n```text\n"
        self.assertIn(marker, readme)
        start = readme.index(marker) + len(marker)
        end = readme.index("```", start)
        documented = readme[start:end]

        result = run_cli(["-f", "examples/sample.txt"])
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout.decode("ascii"), documented)

    def test_sample_file_matches_the_documented_shape(self) -> None:
        path = ROOT / "examples" / "sample.txt"
        content = path.read_text(encoding="utf-8")
        content_lines = [
            line.strip()
            for line in content.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        reconciled = 0
        flagged = 0
        for index, line in enumerate(content_lines, start=1):
            record = sclerasplit.evaluate_line(line, index)
            if record.reconciled:
                reconciled += 1
            else:
                flagged += 1
        self.assertEqual(reconciled, 2)
        self.assertEqual(flagged, 1)
        self.assertIn("100 A:0 B:0", content)

    def test_readme_documents_grammar_marker_and_exit_codes(self) -> None:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("<total> <NAME>:<ratio> [<NAME>:<ratio> ...]", readme)
        self.assertIn("`#`", readme)
        self.assertIn("absorbed a leftover quantum", readme)
        for line in (
            "| `0` | all lines reconciled |",
            "| `1` | usage error or fatal stdin/setup error |",
            "| `2` | at least one line NOT RECONCILED |",
        ):
            self.assertIn(line, readme)
        help_text = run_cli(["--help"]).stdout.decode("ascii")
        self.assertIn(
            "0 all lines reconciled; 1 usage error or fatal stdin/setup error; "
            "2 at least one line NOT RECONCILED",
            help_text,
        )


class PropertyTests(unittest.TestCase):
    """Seeded property test over the exactness invariant."""

    def _random_total(self, rng: random.Random) -> str:
        places = rng.randint(0, 6)
        whole = rng.randint(0, 5000)
        if places == 0:
            return str(whole)
        fraction = rng.randint(0, 10 ** places - 1)
        return "%d.%0*d" % (whole, places, fraction)

    def _random_ratios(self, rng: random.Random) -> list[str]:
        parts = rng.randint(1, 8)
        ratios: list[str] = []
        for _ in range(parts):
            if rng.random() < 0.7:
                ratios.append(str(rng.randint(1, 20)))
            else:
                places = rng.randint(1, 3)
                ratios.append(
                    "%d.%0*d" % (rng.randint(0, 9), places, rng.randint(0, 10 ** places - 1))
                )
        if all(Fraction(ratio) == 0 for ratio in ratios):
            ratios[0] = "1"
        return ratios

    def test_five_hundred_generated_lines_allocate_exactly(self) -> None:
        rng = random.Random(20240101)
        cases = 0
        for case in range(500):
            total_text = self._random_total(rng)
            ratios = self._random_ratios(rng)
            parts = ["P%d:%s" % (index, ratio) for index, ratio in enumerate(ratios)]
            raw = " ".join([total_text] + parts)

            record = sclerasplit.evaluate_line(raw, case + 1)
            self.assertTrue(record.reconciled, "%s rejected: %s" % (raw, record.reason))

            decimal_places = len(total_text.partition(".")[2])
            total_quanta = int(Fraction(total_text) * 10 ** decimal_places)
            ratio_values = [Fraction(ratio) for ratio in ratios]
            ratio_sum = sum(ratio_values, Fraction(0))

            shares = [
                Fraction(total_quanta) * ratio / ratio_sum for ratio in ratio_values
            ]
            floors = [share.numerator // share.denominator for share in shares]
            leftover = total_quanta - sum(floors)

            allocated = sum(part.amount_quanta for part in record.parts)
            self.assertEqual(allocated, total_quanta, raw)
            self.assertEqual(
                sum(1 for part in record.parts if part.absorbed_remainder),
                leftover,
                raw,
            )
            for part, floor in zip(record.parts, floors):
                self.assertIn(part.amount_quanta, (floor, floor + 1), raw)
            cases += 1
        self.assertEqual(cases, 500)

    def test_generated_lines_sum_to_the_total_in_rendered_amounts(self) -> None:
        rng = random.Random(20240101)
        for case in range(100):
            total_text = self._random_total(rng)
            ratios = self._random_ratios(rng)
            raw = " ".join(
                [total_text]
                + ["P%d:%s" % (index, ratio) for index, ratio in enumerate(ratios)]
            )
            record = sclerasplit.evaluate_line(raw, case + 1)
            rendered = sclerasplit.render_table(record)
            rows = parse_block(rendered)
            amounts = sum(Fraction(row["amount"]) for row in rows[:-1])
            self.assertEqual(amounts, Fraction(total_text), raw)
            self.assertEqual(rows[-1]["share"], "100.0000%")


if __name__ == "__main__":
    unittest.main()
