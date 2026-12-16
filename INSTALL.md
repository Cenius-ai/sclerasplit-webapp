# Installing ScleraSplit

ScleraSplit is a command-line tool: one Python file, standard library only.
There is no database, no server, no port, no service and no configuration file.
"Installing" it means checking that Python is new enough and, optionally,
putting a `sclerasplit` command on your `PATH`.

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| Python 3.9 or newer | The only prerequisite. `python3 --version` should print 3.9 or higher. |
| A POSIX shell | Only for `install.sh` and `demo.sh`; the tool itself runs anywhere Python runs. |

Nothing else is needed: no compiler, no system libraries, no database engine and
no network access. **ScleraSplit installs no system packages** — `install.sh`
never uses `sudo`, `apt-get`, `apk`, `yum` or `brew`. The Python toolchain comes
from your machine (on Debian/Ubuntu that is the `python3` package; on macOS it is
the Xcode command-line tools or python.org installer; on Windows it is
python.org). Install that yourself before running step 1.

## 1. Install

```bash
bash install.sh
```

`install.sh` runs as an ordinary user, is safe to re-run, and exits when it is
done (it never starts anything in the foreground). It:

1. checks that the interpreter is Python 3.9 or newer;
2. reads `requirements.txt`, which is intentionally empty — ScleraSplit has **no**
   third-party runtime or test dependencies;
3. upgrades `pip`, `setuptools` and `wheel` and installs the optional
   `sclerasplit` console script (this step is skipped with a note when no package
   index is reachable — the tool still runs as `python3 sclerasplit.py`);
4. runs `python3 -c 'import sclerasplit'` so a broken checkout fails at install
   time instead of at first run.

There is no migrate step and no seed step: ScleraSplit keeps no state. The
shipped sample input lives in `examples/sample.txt`.

Running the tool without installing anything is also fully supported:

```bash
python3 sclerasplit.py --help
```

## 2. Run

```bash
# read typed lines from stdin
printf '100.00 A:1 B:1 C:1\n' | python3 sclerasplit.py

# read typed lines from a file
python3 sclerasplit.py -f examples/sample.txt

# the same, using the optional console script installed by step 1
sclerasplit -f examples/sample.txt

# full help: grammar, column meanings, the '*' marker, the exit-code legend
python3 sclerasplit.py --help
```

Exit status is the machine-readable verdict: `0` all lines reconciled, `1` usage
error or fatal stdin/setup error, `2` at least one line NOT RECONCILED.

To see every documented behaviour in one unattended run:

```bash
bash demo.sh
```

## 3. Test

```bash
python3 -m unittest discover -s tests
```

The suite is standard-library `unittest` only (no pytest, no network) and covers
the numeric grammar, the exact split engine, reconciliation flagging, ASCII
escaping, table layout, exit codes 0/1/2, the `--help` legend, the README
transcript reproduced byte-for-byte, and a seeded property test over 500
generated lines.

## Uninstalling

Delete the files, and if you installed the console script:

```bash
python3 -m pip uninstall sclerasplit
```
