from __future__ import annotations
import sys, os
from pathlib import Path
from .utils import sh, write_text

def verapdf_validate(pdf_path: str|Path, out_report: str|Path) -> dict:
    cp = sh(["verapdf", "--format", "text", "--flavour", "pdfa-3b", str(pdf_path)])
    write_text(out_report, cp.stdout + "\n" + cp.stderr)
    ok = ("PASS" in cp.stdout.upper()) or ("PASSED" in cp.stdout.upper())
    return {"tool": "verapdf", "pass": bool(ok), "report": str(out_report)}

def schematron_validate(xml_path: str|Path, xsl_path: str|Path, out_svrl: str|Path) -> dict:
    saxon = os.environ.get("SAXON_JAR", "/opt/saxon/saxon-he.jar")
    cp = sh(["java", "-jar", saxon, f"-s:{xml_path}", f"-xsl:{xsl_path}", "-o:/dev/stdout"])
    write_text(out_svrl, cp.stdout)
    failed = ("failed-assert" in cp.stdout) or ("@role='error'" in cp.stdout)
    return {"tool": "schematron", "pass": (not failed), "report": str(out_svrl)}

def facturx_embed(pdf_in: str|Path, xml_in: str|Path, pdf_out: str|Path) -> dict:
    cp = sh([sys.executable, "-m", "facturx.scripts.facturx_pdfgen", str(pdf_in), str(xml_in), str(pdf_out)])
    return {"tool": "facturx_pdfgen", "pass": (cp.returncode == 0), "stdout": cp.stdout, "stderr": cp.stderr}
