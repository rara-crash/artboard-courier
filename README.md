# Artboard Courier

Artboard Courier is an unofficial bridge for Adobe Illustrator software. It lets a
command-line agent on another machine work with a document that is already
open in a Windows desktop session, using an SSH connection you already
control.

It adds no cloud relay, HTTP server, network listener, polling service, or
telemetry. Each job is uploaded over SSH, an on-demand interactive Windows
task runs it through COM, and the result returns over the same SSH call.

> **Pre-release candidate.** The project name **Artboard Courier** and the
> **MIT License** were selected on 2026-12-18. This is not yet a finished
> public release: the name has not had a formal trademark clearance, and
> this candidate has not had a clean-user Windows installation test.

Not affiliated with, sponsored by, or endorsed by Adobe.

## Requirements

Client machine:

- Python 3.11 or newer
- OpenSSH `ssh` and `scp`
- Pillow only for the local `contact-sheet` and `preview-diff` commands
- Node.js only if you run the offline JSX syntax checks

Windows machine:

- Your own licensed copy of Adobe Illustrator software, already running in
  the interactive desktop session
- Windows OpenSSH Server and PowerShell
- Permission to register a limited, interactive scheduled task for your own
  user. Administrator rights are not intended to be required.

Artboard Courier never launches Illustrator. If it is not running in the desktop
session, the job returns an error.

## SSH and configuration

Put the address, Windows user, key, jump host, or proxy in your own SSH
configuration. Artboard Courier accepts only the resulting host alias:

```sshconfig
Host design-pc
    HostName design-pc.example
    User your-windows-user
```

Confirm that ordinary `ssh design-pc` and `scp` work before installing.
Then copy `config.example.toml` to
`~/.config/artboard-courier/config.toml` and set `host = "design-pc"`, or pass
`--host design-pc` before the subcommand. `ARTBOARD_COURIER_CONFIG` and `--config`
can select another file.

`remote_dir` is a simple relative directory below the Windows user profile;
the default is `.artboard-courier`. A dedicated SSH key is recommended. A forced-
command restriction is **not** supported yet because installation, file
transfer, and job execution use more than one SSH operation.

## Install and remove

```bash
python3 artboard_courier.py install
python3 artboard_courier.py status
```

Installation is explicit; ordinary commands never install anything. It
copies the small `windows/` runner, creates a `jobs` directory, and registers
one triggerless interactive task named `ArtboardCourierBridge`.

```bash
python3 artboard_courier.py uninstall
```

Uninstall removes the task only. It deliberately leaves the install and
`jobs` directories so you can inspect them and delete them yourself. Job JSX
and results can contain document names and text, so review that directory
before sharing or keeping it indefinitely. The client creates no persistent
JSX/result log by default.

## Minimal example

Global options go before the subcommand. Document names below are fictional.

```bash
python3 artboard_courier.py documents
python3 artboard_courier.py preflight --doc "Fictional plan.ai"
python3 artboard_courier.py scalebar-north --doc "Fictional plan.ai" \
  --scale-denominator 500 --x 60 --y 55
# Review the dry-run. Only then repeat the same arguments with --apply.
python3 artboard_courier.py preview --doc "Fictional plan.ai" \
  --artboard 0 --out fictional-preview.png
```

## Commands and verification status

The predecessor bridge was exercised on one Windows 11 machine with
Illustrator 31.0.1. That is not a general compatibility promise. The
pre-rename candidate had an isolated same-user installation test on one
fictional fixture. After the rename to Artboard Courier, this package was
rechecked in a separate isolated same-user installation for installation,
`status`/`documents`/`inspect`/`preview`, and uninstall. A cleanup dry-run
against an inactive fixture correctly stopped because typed recipes never
switch documents, so the renamed package did not complete a new cleanup
dry-run or repeat any change-command apply. It has not had a clean-user
installation test.

| Scope | Commands | Evidence |
|---|---|---|
| Core read-only | `status`, `documents`, `inspect`, `preview` | Pre-rename candidate live test, plus Artboard Courier isolated-install recheck on a fictional fixture |
| Other read-only recipes | `inventory`, `preflight` | Pre-rename candidate isolated-install live test; not repeated after the rename |
| Core export | `export-artboards` | Pre-rename candidate isolated-install live test on a fictional fixture, including PNG export |
| Core change | `scalebar-north` | Pre-rename candidate CLI dry-run, apply, and count read-back on a fictional fixture; not repeated after the rename |
| Local images | `contact-sheet`, `preview-diff` | Offline checks in this package, plus pre-rename candidate checks with real exported PNGs and a visual check |
| Apply live on fixture, still experimental | `cleanup`, `bulk-layer-move`, `csv-table` | Pre-rename candidate CLI dry-run, apply, and read-back on one fictional fixture; `--apply` also requires `--experimental` pending broader cases. In the renamed package, a cleanup dry-run against an inactive fixture correctly stopped at the active-document guard |
| Experimental | `horizontalize`, `normalize-line-widths`, `replace-color-grid-snap`, `page-numbers`, `text-style-unify` | Pre-rename candidate CLI dry-run, apply, and read-back on one fictional fixture; broader cases are unverified and `--experimental` is still required |
| Operations | `install`, `uninstall` | Artboard Courier package installed into a separate isolated folder/task and uninstalled, leaving files and jobs in place |

Editable PDF import is not in this initial package. Its current extractor
depends on a dual-licensed library and needs a separate dependency and
licensing decision.

Use `python3 artboard_courier.py COMMAND --help` for exact arguments.
`--print-jsx` on typed recipes prints generated JSX and contacts nothing.

## Safety boundaries

- Typed changes default to dry-run. `--apply` is always explicit.
- Typed recipes and `horizontalize` require the exact name of one open
  document, and it must already be active. Artboard Courier does not switch
  documents. `inspect` and `preview` also require an exact unique name.
- Locked or hidden objects and layers are skipped by change recipes.
  Grouped and clipped contents are not pulled apart by cleanup or layer
  moves. Generated layers stop if the destination layer already exists.
- Local outputs and export directories are not overwritten.
- Recipes use typed Illustrator collections, not indexed scans of the whole
  `pageItems` collection.
- Arguments are validated before contact and passed as JSON data, not
  spliced into JSX code.
- There is no save, close, or document-delete command.
- A timeout does **not** prove that Illustrator stopped. Jobs have unique
  IDs and are never retried automatically; inspect the desktop and result
  file before doing anything else.
- Dry-run and apply are separate calls and there is no plan ID yet. The
  document can change between them, so review a fresh dry-run immediately
  before applying.
- COM behavior can vary by Illustrator version, modal dialogs, and parallel
  release/Beta installations. Those cases are not yet clean-room verified.

### Arbitrary JSX

`run` is disabled by default. Arbitrary JSX is equivalent to arbitrary code
execution in the Windows desktop session. It is not sandboxed and cannot be
made safe by string inspection. It can read, change, save, or delete whatever
the desktop user and Illustrator scripting can reach.

Only if you deliberately need it, set `allow_arbitrary_jsx = true` in your
config file. There is no command-line switch that silently enables it.

## Offline tests

```bash
python3 tests/test_offline.py
```

The tests contact no PC. They check help, configuration rejection, dry-run
defaults, experimental gates, arbitrary JSX being off, generated JSX syntax,
argument rejection, local image commands, and static runner properties.

## License

Artboard Courier is released under the MIT License. See `LICENSE` for the
full text. Copyright (c) 2026 rara-crash.

Pillow is not bundled with Artboard Courier. It is a separate dependency
used only by the local `contact-sheet` and `preview-diff` commands, and it
remains under its own license.

## Trademarks

Adobe and Illustrator are trademarks of Adobe. This project name does not
include an Adobe trademark, and no Adobe logo, icon, application, or SDK is
included. Artboard Courier is not affiliated with, sponsored by, or endorsed
by Adobe.
