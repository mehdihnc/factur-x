from __future__ import annotations
import sys, os, shutil, importlib
from pathlib import Path
from .utils import sh, write_text


_SAXON_GLOB = "saxon-he*.jar"


def _candidate_paths() -> list[str]:
    paths: list[str] = []
    env_cli = os.environ.get("VERAPDF_CLI")
    if env_cli:
        paths.append(env_cli)
    for name in ("verapdf", "verapdf.bat", "verapdf.exe"):
        found = shutil.which(name)
        if found:
            paths.append(found)
    env_home = os.environ.get("VERAPDF_HOME")
    if env_home:
        base = Path(env_home)
        paths.append(str(base / "verapdf.bat"))
        paths.append(str(base / "verapdf.exe"))
    user_profile = os.environ.get("USERPROFILE")
    if user_profile:
        base = Path(user_profile) / "verapdf"
        paths.append(str(base / "verapdf.bat"))
        paths.append(str(base / "verapdf.exe"))
    return paths


def _find_verapdf() -> str:
    for candidate in _candidate_paths():
        if candidate and Path(candidate).exists():
            return candidate
    raise FileNotFoundError(
        "veraPDF CLI not found. Install veraPDF, add it to PATH, or set VERAPDF_CLI."
    )


def _collect_saxon_candidates(
    value: str | Path | None,
    *,
    glob: bool = False,
    recursive: bool = False,
) -> list[Path]:
    if not value:
        return []
    path = Path(value).expanduser()
    if glob:
        if not path.is_dir():
            return []
        iterator = path.rglob(_SAXON_GLOB) if recursive else path.glob(_SAXON_GLOB)
        return [match for match in iterator]
    return [path]


def _candidate_saxon_jars(explicit: str | Path | None = None) -> list[Path]:
    candidates: list[Path] = []
    candidates.extend(_collect_saxon_candidates(explicit))
    candidates.extend(_collect_saxon_candidates(os.environ.get("SAXON_JAR")))

    saxon_home = os.environ.get("SAXON_HOME")
    if saxon_home:
        base = Path(saxon_home).expanduser()
        if base.is_file():
            candidates.append(base)
        else:
            candidates.extend(
                _collect_saxon_candidates(base / "saxon-he.jar")
            )
            candidates.extend(
                _collect_saxon_candidates(base / "Saxon-HE.jar")
            )
            candidates.extend(
                _collect_saxon_candidates(base / "lib", glob=True, recursive=True)
            )
            candidates.extend(
                _collect_saxon_candidates(base, glob=True, recursive=True)
            )

    for env_var in ("ProgramFiles", "ProgramFiles(x86)"):
        root = os.environ.get(env_var)
        if not root:
            continue
        for sub in ("Saxon", "SaxonHE", "Saxonica", "saxon"):
            candidates.extend(
                _collect_saxon_candidates(Path(root) / sub, glob=True, recursive=True)
            )

    home = Path.home()
    for sub in ("saxon", "Saxon", "SaxonHE"):
        candidates.extend(
            _collect_saxon_candidates(home / sub, glob=True, recursive=True)
        )

    package_dir = Path(__file__).resolve().parent
    candidates.extend(_collect_saxon_candidates(package_dir / "schematron", glob=True))
    candidates.extend(
        _collect_saxon_candidates("/opt/saxon", glob=True, recursive=True)
    )
    candidates.extend(
        _collect_saxon_candidates("/usr/local/share/saxon", glob=True, recursive=True)
    )

    seen: set[Path] = set()
    ordered: list[Path] = []
    for cand in candidates:
        try:
            norm = cand.resolve()
        except FileNotFoundError:
            norm = cand
        if norm in seen:
            continue
        seen.add(norm)
        ordered.append(cand)
    return ordered


def _find_saxon(explicit: str | Path | None = None) -> str:
    for candidate in _candidate_saxon_jars(explicit):
        try:
            if candidate.exists() and candidate.is_file():
                return str(candidate.resolve())
        except OSError:
            continue
    raise FileNotFoundError(
        "Saxon HE JAR not found. Provide --saxon-jar, set SAXON_JAR, or install Saxon HE."
    )


def _facturx_module() -> str:
    for module in ("facturx.scripts.facturx_pdfgen", "facturx.scripts.pdfgen"):
        try:
            importlib.import_module(module)
            return module
        except ModuleNotFoundError:
            continue
    raise ModuleNotFoundError(
        "facturx.scripts.facturx_pdfgen or facturx.scripts.pdfgen not available. Check factur-x installation."
    )


def verapdf_validate(pdf_path: str | Path, out_report: str | Path) -> dict:
    exe = _find_verapdf()
    cp = sh([exe, "--format", "text", "--flavour", "pdfa-3b", str(pdf_path)])
    write_text(out_report, cp.stdout + "\n" + cp.stderr)
    ok = ("PASS" in cp.stdout.upper()) or ("PASSED" in cp.stdout.upper())
    return {"tool": "verapdf", "pass": bool(ok), "report": str(out_report)}


def schematron_validate(
    xml_path: str | Path,
    xsl_path: str | Path,
    out_svrl: str | Path,
    saxon_jar: str | Path | None = None,
) -> dict:
    jar = _find_saxon(saxon_jar)
    cp = sh(
        [
            "java",
            "-jar",
            jar,
            f"-s:{xml_path}",
            f"-xsl:{xsl_path}",
            "-o:/dev/stdout",
        ]
    )
    write_text(out_svrl, cp.stdout)
    if cp.returncode != 0:
        snippet = cp.stderr.strip() or cp.stdout.strip() or "Saxon HE execution failed"
        raise RuntimeError(f"Saxon HE exited with code {cp.returncode}: {snippet}")
    failed = ("failed-assert" in cp.stdout) or ("@role='error'" in cp.stdout)
    return {"tool": "schematron", "pass": (not failed), "report": str(out_svrl)}


def facturx_embed(pdf_in: str | Path, xml_in: str | Path, pdf_out: str | Path) -> dict:
    module = _facturx_module()
    pdf_out_path = Path(pdf_out)
    if pdf_out_path.exists():
        pdf_out_path.unlink()
    cp = sh([sys.executable, "-m", module, str(pdf_in), str(xml_in), str(pdf_out)])
    return {"tool": module, "pass": (cp.returncode == 0), "stdout": cp.stdout, "stderr": cp.stderr}