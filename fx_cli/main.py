from __future__ import annotations
import csv
from pathlib import Path
import typer
from rich import print, box
from rich.table import Table
from .utils import ensure_dir, dump_json
from .validators import facturx_embed, verapdf_validate, schematron_validate
from .blunder import make_manifest, bundle_evidence

app = typer.Typer(add_completion=False, no_args_is_help=True)


def _process_invoice(
    pdf_in: Path,
    xml_in: Path,
    out_pdf: Path,
    reports_dir: Path,
    schematron_xsl: Path,
    saxon_jar: Path | None,
    bundle_zip: Path | None = None,
    *,
    show_summary: bool = True,
) -> dict[str, dict]:
    ensure_dir(reports_dir)
    r1 = facturx_embed(pdf_in, xml_in, out_pdf)
    r2 = verapdf_validate(out_pdf, reports_dir / (out_pdf.stem + "_verapdf.txt"))
    r3 = schematron_validate(
        xml_in,
        schematron_xsl,
        reports_dir / (out_pdf.stem + "_schematron.svrl.xml"),
        saxon_jar=saxon_jar,
    )
    results = {"embed": r1, "pdfa": r2, "en16931": r3}
    manifest = make_manifest(out_pdf, xml_in, results)
    dump_json(reports_dir / (out_pdf.stem + "_manifest.json"), manifest)

    if show_summary:
        table = Table(title="Validation Summary", box=box.MINIMAL_DOUBLE_HEAD)
        table.add_column("Check")
        table.add_column("Pass")
        table.add_row("Embed Factur-X", "OK" if r1["pass"] else "FAIL")
        table.add_row("PDF/A-3 (VeraPDF)", "OK" if r2["pass"] else "FAIL")
        table.add_row("EN-16931 (Schematron)", "OK" if r3["pass"] else "FAIL")
        print(table)

    if bundle_zip:
        ensure_dir(bundle_zip.parent)
        bundle_evidence(
            bundle_zip,
            {
                "invoice.pdf": out_pdf,
                "invoice.xml": xml_in,
                "reports/verapdf.txt": reports_dir / (out_pdf.stem + "_verapdf.txt"),
                "reports/schematron.svrl.xml": reports_dir
                / (out_pdf.stem + "_schematron.svrl.xml"),
            },
            manifest,
        )
        print(f"[bold]Evidence pack:[/bold] {bundle_zip}")

    return results


@app.command()
def generate(
    pdf_in: Path = typer.Argument(..., exists=True, readable=True),
    xml_in: Path = typer.Argument(..., exists=True, readable=True),
    out_pdf: Path = typer.Argument(...),
    reports_dir: Path = typer.Option(Path("reports")),
    schematron_xsl: Path = typer.Option(
        Path("fx_cli/schematron/en16931/cii/EN16931-CII-validation.xsl")
    ),
    saxon_jar: Path | None = typer.Option(
        None,
        exists=True,
        file_okay=True,
        dir_okay=False,
        help="Custom Saxon-HE jar path (overrides SAXON_JAR).",
    ),
    bundle_zip: Path | None = typer.Option(None),
):
    results = _process_invoice(
        pdf_in,
        xml_in,
        out_pdf,
        reports_dir,
        schematron_xsl,
        saxon_jar,
        bundle_zip,
        show_summary=True,
    )
    if not all(r["pass"] for r in results.values()):
        raise SystemExit(2)


@app.command()
def bulk(
    csv_path: Path = typer.Argument(..., exists=True),
    out_dir: Path = typer.Option(Path("deliver")),
    pdf_col: str = typer.Option("pdf"),
    xml_col: str = typer.Option("xml"),
    id_col: str = typer.Option("invoice_id"),
    schematron_xsl: Path = typer.Option(
        Path("fx_cli/schematron/en16931/cii/EN16931-CII-validation.xsl")
    ),
    saxon_jar: Path | None = typer.Option(
        None,
        exists=True,
        file_okay=True,
        dir_okay=False,
        help="Custom Saxon-HE jar path (overrides SAXON_JAR).",
    ),
):
    ensure_dir(out_dir)
    ensure_dir(out_dir / "reports")
    rows = list(csv.DictReader(open(csv_path, newline="", encoding="utf-8")))
    ok, fail = 0, 0
    for row in rows:
        if id_col not in row:
            raise KeyError(f"Column '{id_col}' missing from CSV row: {row}")
        if pdf_col not in row or xml_col not in row:
            raise KeyError(
                f"CSV must contain columns '{pdf_col}' and '{xml_col}' (row: {row})"
            )
        pdf_in = Path(row[pdf_col])
        xml_in = Path(row[xml_col])
        out_pdf = out_dir / f"{row[id_col]}_facturx.pdf"
        evidence_zip = out_dir / f"{row[id_col]}_evidence.zip"
        try:
            results = _process_invoice(
                pdf_in,
                xml_in,
                out_pdf,
                out_dir / "reports",
                schematron_xsl,
                saxon_jar,
                evidence_zip,
                show_summary=False,
            )
            if all(r["pass"] for r in results.values()):
                print(f"[bold green]{row[id_col]} OK[/bold green]")
                ok += 1
            else:
                print(f"[bold red]{row[id_col]} FAIL[/bold red]")
                fail += 1
        except Exception as exc:
            print(f"[bold red]{row[id_col]} ERROR:[/bold red] {exc}")
            fail += 1
    print(f"[bold]Bulk done[/bold] - OK: {ok} / FAIL: {fail}")
    if fail:
        raise SystemExit(3)