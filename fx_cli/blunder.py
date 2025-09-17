from __future__ import annotations
import zipfile, time
from pathlib import Path
from .utils import sha256, dump_json

def make_manifest(pdf_path: str|Path, xml_path: str|Path, results: dict) -> dict:
    return {
        "invoice_pdf": str(pdf_path),
        "invoice_xml": str(xml_path),
        "hashes": {"pdf_sha256": sha256(pdf_path), "xml_sha256": sha256(xml_path)},
        "results": results,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "version": "fx-cli:0.1.0"
    }

def bundle_evidence(zip_path: str|Path, files: dict[str, str|Path], manifest: dict) -> str:
    mpath = Path(str(zip_path)).with_suffix(".manifest.json")
    dump_json(mpath, manifest)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, p in files.items():
            z.write(p, arcname=name)
        z.write(mpath, arcname="MANIFEST.json")
    return str(zip_path)
