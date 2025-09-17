from __future__ import annotations
import csv
from pathlib import Path
import typer
from rich import print, box
from rich.table import Table
from .utils import ensure_dir, dump_json
from .validators import facturx_embed, verapdf_validate, schematron_validate
from .bundler import make_manifest, bundle_evidence

app = typer.Typer(add_completion=False, no_args_is_help=True)

@app.command()
def generate(
    pdf_in: Path = typer.Argument(..., exists=True, readable=True),
    xml_in: Path = typer.Argument(..., exists=True, readable=True),
    out_pdf: Path = typer.Argument(...),
    reports_dir: Path = typer.Option(Path("reports")),
    schematron_xsl: Path = typer.Option(Path("fx_cli/schematron/en16931/cii/EN16931-CII-validation.xsl")),
    bundle_zip: Path | None = typer.Option(None)
):
    ensure_dir(reports_dir)
    r1 = facturx_embed(pdf_in, xml_in, out_pdf)
    r2 = verapdf_validate(out_pdf, reports_dir / (out_pdf.stem + "_verapdf.txt"))
    r3 = schematron_validate(xml_in, schematron_xsl, reports_dir / (out_pdf.stem + "_schematron.svrl.xml"))
    results = {"embed": r1, "pdfa": r2, "en16931": r3}
    manifest = make_manifest(out_pdf, xml_in, results)
    dump_json(reports_dir / (out_pdf.stem + "_manifest.json"), manifest)

    table = Table(title="Validation Summary", box=box.MINIMAL_DOUBLE_HEAD)
    table.add_column("Check"); table.add_column("Pass")
    table.add_row("Embed Factur-X", "OK" if r1["pass"] else "FAIL")
    table.add_row("PDF/A-3 (VeraPDF)", "OK" if r2["pass"] else "FAIL")
    table.add_row("EN-16931 (Schematron)", "OK" if r3["pass"] else "FAIL")
    print(table)

    if bundle_zip:
        ensure_dir(bundle_zip.parent)
        bundle_evidence(bundle_zip, {
            "invoice.pdf": out_pdf,
            "invoice.xml": xml_in,
            "reports/verapdf.txt": reports_dir / (out_pdf.stem + "_verapdf.txt"),
            "reports/schematron.svrl.xml": reports_dir / (out_pdf.stem + "_schematron.svrl.xml"),
        }, manifest)
        print(f"[bold]Evidence pack:[/bold] {bundle_zip}")

    if not (r1["pass"] and r2["pass"] and r3["pass"]):
        raise SystemExit(2)

@app.command()
def bulk(
    csv_path: Path = typer.Argument(..., exists=True),
    out_dir: Path = typer.Option(Path("deliver")),
    pdf_col: str = typer.Option("pdf"),
    xml_col: str = typer.Option("xml"),
    id_col: str = typer.Option("invoice_id"),
    schematron_xsl: Path = typer.Option(Path("fx_cli/schematron/en16931/cii/EN16931-CII-validation.xsl")),
):
    ensure_dir(out_dir / "reports")
    rows = list(csv.DictReader(open(csv_path, newline="", encoding="utf-8")))
    ok, fail = 0, 0
    for row in rows:
        pdf_in = Path(row[pdf_col]); xml_in = Path(row[xml_col])
        out_pdf = out_dir / f"{row[id_col]}_facturx.pdf"
        try:
            generate.callback(pdf_in, xml_in, out_pdf, reports_dir=out_dir/"reports", schematron_xsl=schematron_xsl,
                              bundle_zip=out_dir/f"{row[id_col]}_evidence.zip")
            ok += 1
        except SystemExit:
            fail += 1
    print(f"[bold]Bulk done[/bold] - OK: {ok} / FAIL: {fail}")
    if fail:
        raise SystemExit(3)
