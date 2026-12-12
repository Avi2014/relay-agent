"""Generate a private offline identity chooser and start the local workspace."""
from pathlib import Path
import os
import runpy
from store import Store
from agent import ROLES


def portal():
    db = Store(os.getenv("RELAY_DATA", ".data"))
    port = int(os.getenv("RELAY_PORT", "18875"))
    links = "".join(
        f'<a target="_blank" rel="noreferrer" href="http://127.0.0.1:{port}/#access={token}">'
        f'<strong>{name}</strong> &nbsp; {ROLES[name]}</a>' for name, token in db.keys.items())
    page = db.root / "open.html"
    page.write_text("""<!doctype html><html lang="en"><meta charset="utf-8"><title>Relay roles</title>
    <style>body{background:#f5f7f5;color:#143832;font:18px system-ui;max-width:480px;margin:10vh auto}
    a{display:block;padding:20px;margin:10px 0;background:white;color:#006b56;text-decoration:none;
    border:1px solid #ccded5;border-radius:12px}a:hover{background:#def4eb}small{color:#556866}</style>
    <h1>Relay / Local workspace</h1><p>Open a role in its own tab. Start with Alex.</p>""" + links +
    "<small>Private access links. Never share this file or commit the data directory.</small></html>",
                    encoding="utf-8")
    print("Open", page, flush=True)


if __name__ == "__main__":
    portal()
    runpy.run_module("server", run_name="__main__")
