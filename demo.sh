#!/usr/bin/env bash
# ScleraSplit - non-interactive end-to-end demo.
# Exercises every documented behaviour and prints the exit code of each run.
# Never blocks on input and always finishes with exit code 0.
set -u
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
SCRIPT="sclerasplit.py"

banner() {
    printf '\n================================================================\n'
    printf '%s\n' "$1"
    printf '================================================================\n'
}

banner '1. Help: invocation forms, line grammar, columns and exit codes'
"$PY" "$SCRIPT" --help
printf '[exit code: %d]\n' "$?"

banner '2. Typed lines on stdin (three blocks, one flagged line)'
"$PY" "$SCRIPT" <<'INPUT'
87.35 Groceries:5 Delivery:3 Tip:2
100.00 Ana:1 Ben:1 Cara:1
# a comment line and a blank line are skipped

100 A:0 B:0
INPUT
printf '[exit code: %d - one line was NOT RECONCILED]\n' "$?"

banner '3. The same input from a file: python3 sclerasplit.py -f examples/sample.txt'
"$PY" "$SCRIPT" -f examples/sample.txt
printf '[exit code: %d]\n' "$?"

banner '4. A zero total still reconciles and still prints shares'
printf '0 A:1 B:1\n' | "$PY" "$SCRIPT"
printf '[exit code: %d]\n' "$?"

banner '5. Quantum comes from the written precision of the total'
printf '1 A:1 B:1\n1.00 A:1 B:1\n' | "$PY" "$SCRIPT"
printf '[exit code: %d]\n' "$?"

banner '6. Malformed numbers, negative values and bad tokens are flagged in place'
printf '1e2 A:1 B:1\n1/2 A:1 B:1\n100 A:1e-3 B:1\n100 :1 B:2\n-100.00 A:1 B:1\n' | "$PY" "$SCRIPT"
printf '[exit code: %d]\n' "$?"

banner '7. Non-ASCII and control characters are escaped, never written raw'
printf '100 caf\xc3\xa9:1 B:1\n' | "$PY" "$SCRIPT"
printf '[exit code: %d]\n' "$?"

banner '8. Fatal setup error: a path that does not exist (exit code 1, nothing on stdout)'
"$PY" "$SCRIPT" -f no-such-file.txt
printf '[exit code: %d]\n' "$?"

banner '9. Fatal usage error: an unknown flag (exit code 1, usage on stderr)'
"$PY" "$SCRIPT" --nope
printf '[exit code: %d]\n' "$?"

banner '10. Fatal setup error: input with no non-blank, non-comment lines'
printf '# nothing to split\n\n' | "$PY" "$SCRIPT"
printf '[exit code: %d]\n' "$?"

printf '\nDemo complete: 0 = all lines reconciled, 1 = usage/setup error, 2 = a line did NOT reconcile.\n'
exit 0
