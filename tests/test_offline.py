#!/usr/bin/env python3
"""Offline candidate checks. Contacts no PC and no Illustrator."""
import json, os, pathlib, re, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "artboard_courier.py")]
EVIL = 'x"; app.activeDocument.close(); // \\ \n 日本語'
ENV = dict(os.environ)
ENV.pop("ARTBOARD_COURIER_CONFIG", None)
ENV["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="artboard-courier-no-config-")

def run(args, ok=True):
    r = subprocess.run(CLI + args, capture_output=True, text=True, env=ENV)
    if ok and r.returncode:
        raise AssertionError(f"{args}\n{r.stdout}\n{r.stderr}")
    if not ok and not r.returncode:
        raise AssertionError(f"should have failed: {args}\n{r.stdout}")
    return r

def check_jsx(code, label):
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "x.js"
        p.write_text("(function(){\n" + code + "\n});\n", encoding="utf-8")
        r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(f"JS syntax {label}: {r.stderr}")
    first = code.splitlines()[0]
    assert first.startswith("var CFG = ") and first.endswith(";")
    return json.loads(first[len("var CFG = "):-1])

def main():
    commands = ["status", "install", "uninstall", "documents", "inspect",
                "preview", "run", "horizontalize", "inventory", "preflight",
                "cleanup", "normalize-line-widths", "replace-color-grid-snap",
                "bulk-layer-move", "scalebar-north", "csv-table",
                "page-numbers", "text-style-unify", "export-artboards",
                "contact-sheet", "preview-diff"]
    run(["--help"])
    for c in commands:
        run([c, "--help"])

    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        csv_path = td / "table.csv"
        csv_path.write_text('項目,値\n"' + EVIL.replace('"', '""').replace("\n", " ") + '",42\n',
                            encoding="utf-8")
        cases = {
            "inventory": ["inventory", "--doc", EVIL],
            "preflight": ["preflight", "--doc", EVIL],
            "cleanup": ["cleanup", "--doc", EVIL],
            "normalize-line-widths": ["normalize-line-widths", "--doc", EVIL,
                                      "--layer", EVIL, "--experimental"],
            "replace-color-grid-snap": ["replace-color-grid-snap", "--doc", EVIL,
                "--layer", EVIL, "--from-rgb", "220,30,30",
                "--to-rgb", "60,60,60", "--snap-name", EVIL, "--experimental"],
            "bulk-layer-move": ["bulk-layer-move", "--doc", EVIL,
                "--source-layer", EVIL, "--to-layer", "dest",
                "--text-contains", EVIL],
            "scalebar-north": ["scalebar-north", "--doc", EVIL,
                               "--scale-denominator", "500", "--layer", EVIL],
            "csv-table": ["csv-table", "--doc", EVIL, "--csv", str(csv_path),
                          "--layer", EVIL],
            "page-numbers": ["page-numbers", "--doc", EVIL, "--header", EVIL,
                             "--experimental"],
            "text-style-unify": ["text-style-unify", "--doc", EVIL, "--experimental"],
            "export-artboards": ["export-artboards", "--doc", EVIL,
                                 "--out", str(td / "export")],
        }
        for label, args in cases.items():
            cfg = check_jsx(run(args + ["--print-jsx"]).stdout, label)
            assert cfg["doc"] == EVIL, label
            if label not in ("inventory", "preflight"):
                assert cfg["apply"] is False, f"{label} is not dry-run by default"
        cfg = check_jsx(run(cases["cleanup"] + ["--apply", "--experimental",
                                                "--print-jsx"]).stdout,
                        "cleanup apply")
        assert cfg["apply"] is True

        # Configuration and safety gates fail before any network contact.
        assert "no SSH host alias" in run(["status"], ok=False).stderr
        assert "arbitrary JSX is disabled" in run(["run", "-"], ok=False).stderr
        run(["normalize-line-widths", "--doc", "d", "--layer", "l",
             "--print-jsx"], ok=False)
        run(["cleanup", "--doc", "d", "--apply", "--print-jsx"], ok=False)
        run(["--host", "user@example", "status"], ok=False)
        run(["--host", "-oBadOption", "status"], ok=False)
        run(["--remote-dir", "../outside", "status"], ok=False)
        bad = td / "bad.toml"; bad.write_text('host = "x"\nunknown = 1\n')
        run(["--config", str(bad), "status"], ok=False)
        bad.write_text('allow_arbitrary_jsx = "yes"\n')
        run(["--config", str(bad), "status"], ok=False)
        run(["--config", str(td / "missing.toml"), "status"], ok=False)

        from PIL import Image, ImageDraw
        a, b = td / "01_a.png", td / "02_b.png"
        Image.new("RGB", (120, 80), "white").save(a)
        im = Image.new("RGB", (120, 80), "white")
        ImageDraw.Draw(im).rectangle([10, 10, 50, 40], fill="red")
        im.save(b)
        sheet, diff = td / "sheet.png", td / "diff.png"
        assert "CONTACT 2" in run(["contact-sheet", "--out", str(sheet),
                                   str(a), str(b)]).stdout
        assert "regions=1" in run(["preview-diff", str(a), str(b),
                                   "--out", str(diff)]).stdout
        run(["contact-sheet", "--out", str(sheet), str(a)], ok=False)
        run(["preview-diff", str(a), str(b), "--out", str(diff)], ok=False)

    invalid = [
        ["cleanup"],
        ["cleanup", "--doc", "d", "--tiny-pt", "0"],
        ["cleanup", "--doc", "d", "--tiny-pt", "nan"],
        ["cleanup", "--doc", "d", "--tiny-pt", "inf"],
        ["normalize-line-widths", "--doc", "d", "--layer", "l",
         "--widths", "1,1", "--experimental"],
        ["replace-color-grid-snap", "--doc", "d", "--layer", "l",
         "--from-rgb", "256,0,0", "--to-rgb", "0,0,0", "--experimental"],
        ["bulk-layer-move", "--doc", "d", "--source-layer", "l", "--to-layer", "l"],
        ["bulk-layer-move", "--doc", "d", "--source-layer", "l",
         "--to-layer", "x", "--kind", "path", "--text-contains", "t"],
        ["scalebar-north", "--doc", "d"],
        ["scalebar-north", "--doc", "d", "--scale-denominator", "500",
         "--pt-per-m", "5"],
        ["export-artboards", "--doc", "d", "--out", "x", "--resolution", "9999"],
        ["csv-table", "--doc", "d", "--csv", "/no/such.csv"],
        ["contact-sheet", "--out", "/tmp/nope-sheet.png", "--cols", "0", "x"],
        ["preview-diff", "a", "b", "--out", "x", "--thresh", "256"],
        ["inspect", "--doc", "d"],
        ["preview", "--doc", "d"],
    ]
    for args in invalid:
        run(args, ok=False)

    for p in (ROOT / "recipes").glob("*.jsx"):
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"\b(let|const)\b|=>|`|\bJSON\.", text), p
        assert "pageItems[" not in text, f"pageItems index scan in {p}"
    cli = (ROOT / "artboard_courier.py").read_text(encoding="utf-8")
    assert "pageItems[" not in cli
    assert "cmd_pdf" not in cli
    assert "partial=[]" not in cli  # document names are exact, never substrings

    windows = {p.name: p.read_text(encoding="utf-8")
               for p in (ROOT / "windows").iterdir()}
    assert "New-ScheduledTaskTrigger" not in windows["install.ps1"]
    assert "RunLevel Limited" in windows["install.ps1"]
    assert "LogonType Interactive" in windows["install.ps1"]
    assert "Get-Process Illustrator" in windows["run-job.ps1"]
    assert "Unregister-ScheduledTask" in windows["uninstall.ps1"]
    joined = "\n".join(windows.values()).lower()
    for forbidden in ("httplistener", "tcp listener", "start-sleep -seconds 60",
                      "register-scheduledtask -trigger"):
        assert forbidden not in joined
    print(f"OFFLINE PASS commands={len(commands)} jsx={len(cases)} "
          f"invalid={len(invalid)} configGates=9 localImages=2 windowsStatic=1")

if __name__ == "__main__":
    main()
