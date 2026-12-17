"""Small local web app: pick a letter template, fill in the blanks, get a PDF."""
from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import tempfile
import threading
import webbrowser
from datetime import date
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory

from . import filler

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"

DEFAULT_CONFIG = {
    "templates_folder": "templates",
    "output_folder": "output",
    "filename_pattern": "{Name} {Number} {Letter} {Subject}",
    "keep_word_copy": False,
    "date_format": "%d %B %Y",
    "port": 5000,
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_PATH.exists():
        cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    return cfg


def folder(cfg: dict, key: str) -> Path:
    p = Path(cfg[key]).expanduser()
    if not p.is_absolute():
        p = ROOT / p
    p.mkdir(parents=True, exist_ok=True)
    return p


def pattern_fields(pattern: str) -> list[str]:
    """Fields used in the file name pattern, e.g. Name, Number, Subject.

    {Letter} is special: it is the template's name, so it is not asked for.
    """
    return [f for f in re.findall(r"\{([^{}]+)\}", pattern) if f.strip().lower() != "letter"]


def list_templates(tdir: Path) -> list[str]:
    return sorted(
        p.name for p in tdir.iterdir()
        if p.suffix.lower() == ".docx" and not p.name.startswith("~$")
    )


def resolve_template(tdir: Path, name: str) -> Path:
    p = (tdir / name).resolve()
    if p.parent != tdir.resolve() or not p.exists():
        abort(404, "Template not found")
    return p


app = Flask(__name__, static_folder=str(Path(__file__).parent / "static"))


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/templates")
def api_templates():
    cfg = load_config()
    return jsonify(list_templates(folder(cfg, "templates_folder")))


@app.get("/api/fields")
def api_fields():
    cfg = load_config()
    tdir = folder(cfg, "templates_folder")
    tpl = resolve_template(tdir, request.args.get("template", ""))
    in_doc = filler.find_fields(tpl)
    lower_in_doc = {f.lower() for f in in_doc}

    # Fields the file name needs but the letter itself doesn't contain.
    extra = [f for f in pattern_fields(cfg["filename_pattern"]) if f.lower() not in lower_in_doc]
    naming = {f.lower() for f in pattern_fields(cfg["filename_pattern"])}

    today = date.today().strftime(cfg["date_format"]).lstrip("0")
    fields = []
    for f in extra + in_doc:
        low = f.lower()
        fields.append({
            "name": f,
            "in_letter": f in in_doc,
            "for_filename": low in naming,
            "multiline": any(w in low for w in ("address", "body", "details", "notes", "paragraph", "text")),
            "default": today if low in ("date", "today", "todays date", "today's date", "letter date") else "",
        })
    return jsonify({
        "template": tpl.name,
        "letter": tpl.stem,
        "pattern": cfg["filename_pattern"],
        "fields": fields,
    })


def build_filename(pattern: str, letter: str, values: dict[str, str]) -> str:
    lookup = {k.lower(): v for k, v in values.items()}

    def sub(m):
        key = m.group(1).strip()
        if key.lower() == "letter":
            return letter
        return lookup.get(key.lower(), "")

    return filler.safe_filename(re.sub(r"\{([^{}]+)\}", sub, pattern))


@app.post("/api/generate")
def api_generate():
    cfg = load_config()
    tdir = folder(cfg, "templates_folder")
    odir = folder(cfg, "output_folder")
    data = request.get_json(force=True)
    tpl = resolve_template(tdir, data.get("template", ""))
    values = {k: str(v) for k, v in (data.get("values") or {}).items()}

    # Match template blanks case-insensitively to what was typed.
    lookup = {k.lower(): v for k, v in values.items()}
    fill_values = {f: lookup.get(f.lower(), "") for f in filler.find_fields(tpl)}

    stem = build_filename(cfg["filename_pattern"], tpl.stem, values)
    pdf_path = filler.unique_path(odir, stem, ".pdf")

    with tempfile.TemporaryDirectory() as tmp:
        docx_tmp = Path(tmp) / f"{pdf_path.stem}.docx"
        filler.fill_template(tpl, fill_values, docx_tmp)
        try:
            filler.to_pdf(docx_tmp, pdf_path)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
        if cfg.get("keep_word_copy"):
            docx_out = pdf_path.with_suffix(".docx")
            docx_out.write_bytes(docx_tmp.read_bytes())

    return jsonify({"file": pdf_path.name, "folder": str(odir)})


@app.post("/api/upload")
def api_upload():
    cfg = load_config()
    tdir = folder(cfg, "templates_folder")
    saved = []
    for f in request.files.getlist("files"):
        name = filler.safe_filename(Path(f.filename or "").name)
        if not name.lower().endswith(".docx"):
            continue
        f.save(tdir / name)
        saved.append(name)
    if not saved:
        return jsonify({"error": "Only Word .docx files can be added as templates."}), 400
    return jsonify({"saved": saved})


@app.get("/output/<path:name>")
def get_output(name):
    cfg = load_config()
    return send_from_directory(folder(cfg, "output_folder"), name)


@app.post("/api/open-folder")
def open_folder():
    cfg = load_config()
    which = request.args.get("which", "output_folder")
    if which not in ("output_folder", "templates_folder"):
        abort(400)
    p = folder(cfg, which)
    system = platform.system()
    if system == "Windows":
        os.startfile(p)  # type: ignore[attr-defined]
    elif system == "Darwin":
        subprocess.Popen(["open", str(p)])
    else:
        subprocess.Popen(["xdg-open", str(p)])
    return jsonify({"ok": True})


def main():
    cfg = load_config()
    port = int(cfg.get("port", 5000))
    url = f"http://127.0.0.1:{port}"
    print(f"\n  Letter Filler is running at {url}\n  Close this window to stop it.\n")
    if not os.environ.get("LETTERFILLER_NO_BROWSER"):
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=port, debug=False)
