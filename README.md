# ScleraSplit — complete Full-stack app command-line tool example app

**ScleraSplit** is Apache-2.0-licensed and fully open-source: a command-line tool written in Full-stack app that you can run, modify, and ship commercially without restrictions. ScleraSplit is a single-file, standard-library-only Python command-line tool that reads one split per line from stdin (`total name:ratio name:ratio ...`), splits the total exactly using rational arithmetic plus larges…. Grab ScleraSplit from this repo and self-host it, or [remix it on cenius.ai](https://cenius.ai/marketplace/p/sclerasplit?ref=gh&utm_campaign=sclerasplit-webapp) — the platform grants full rebrand rights on every change.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/sclerasplit?ref=gh&utm_campaign=sclerasplit-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/sclerasplit?ref=gh&utm_campaign=sclerasplit-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![ScleraSplit demo — command-line tool built with Full-stack app](.github/media/hero.gif)

📽 **[Watch the walkthrough](https://cenius.ai/marketplace/p/sclerasplit?ref=gh&utm_campaign=sclerasplit-webapp)** — plays on cenius.ai · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="ScleraSplit command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="ScleraSplit command-line tool screenshot 2"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Architecture

Open the repo and you'll find a complete Full-stack app application (23 files). Top-level layout: `examples/`, `tests/`. Starting up is just `./install.sh`: it installs what is needed and pre-fills the database so you have data to work with straight away. For environment-specific setup, see [`INSTALL.md`](INSTALL.md).

## Features

- Read one split per line from stdin
- Exact remainder-preserving split
- Reconcile each line or flag it
- Human-readable aligned table output
- Plain-English validation messages and help text
- Run summary and version flag

## Usage guide

### Overview

Split a written total across named parts by exact ratios, with reconciliation flags.

### Quickstart

```bash
sclerasplit --help
## or, if installed from source without symlink:
python -m sclerasplit --help
```

### Commands

_No subcommands were auto-extracted. Run `sclerasplit --help` to see the available commands._

### Worked example

1. Verify the CLI is on your PATH: `which sclerasplit` (or run via `cargo run --`/`python -m`).
2. Show all subcommands: `sclerasplit --help`.

### Reference

#### Entry points

| Kind | Name | Source |
|------|------|--------|
| Console script | `sclerasplit` | `sclerasplit:main` (pyproject.toml) |

### Next steps

- Read [INSTALL.md](./INSTALL.md) if anything in the Quickstart didn't work.
- Inspect `.env.example` for the full list of environment variables this project understands.
- See [README.md](./README.md) for the architecture diagram + feature list.

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### Can I deploy ScleraSplit on my own infrastructure?

Grab the repo and run `./install.sh` — it handles packages and seed data in one go. After that, [`INSTALL.md`](INSTALL.md) walks you through starting the server. No external accounts required.

### Is it OK to ship ScleraSplit as part of a product?

Confirmed free for commercial use — MIT terms let you incorporate, resell, or ship it in any product. [LICENSE](LICENSE).

### Can I remove the ScleraSplit name and use my own?

Absolutely. [Open it on cenius.ai](https://cenius.ai/marketplace/p/sclerasplit?ref=gh&utm_campaign=sclerasplit-webapp) and remix it there — platform modifications come with full rebrand and relicense rights over your derivative, so the result is entirely yours.

### Can non-developers customise ScleraSplit?

The easiest route: [visit the project on cenius.ai](https://cenius.ai/marketplace/p/sclerasplit?ref=gh&utm_campaign=sclerasplit-webapp), tell the platform what to change, and collect the updated build. No source-editing needed.

### What technologies are in ScleraSplit's stack?

The app is built with Full-stack app. What you see in this repo is the full production source, demo data included. Highlights include plain-English validation messages and help text.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/sclerasplit?ref=gh&utm_campaign=sclerasplit-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix ScleraSplit on the marketplace](https://cenius.ai/marketplace/p/sclerasplit?ref=gh&utm_campaign=sclerasplit-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
