import argparse, csv, os, sys, datetime, subprocess
from lxml import etree

NS = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
}

def pick(root, xp):  return root.find(xp, namespaces=NS)
def picks(root, xp): return root.findall(xp, namespaces=NS)

def date102(s):
    for f in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try: return datetime.datetime.strptime(s, f).strftime("%Y%m%d")
        except: pass
    raise ValueError("Date invalide: " + s)

def set_text(node, value):
    if node is not None and value is not None:
        node.text = str(value)

def set_amt(node, value, currency="EUR"):
    if node is not None and value is not None:
        node.text = f"{float(value):.2f}"
        node.attrib["currencyID"] = currency

def parse_lines(row):
    """Lit line1_*, line2_* et un éventuel shipping_* (ajouté comme ligne). Taux TVA unique imposé."""
    lines = []
    for i in (1, 2):
        desc = (row.get(f"line{i}_desc") or "").strip()
        if desc:
            qty  = float(row.get(f"line{i}_qty")      or 0)
            unit = float(row.get(f"line{i}_unit_ht")  or 0)
            tva  = float(row.get(f"line{i}_tva")      or 0)
            lines.append({"desc": desc, "qty": qty, "unit": unit, "tva": tva})
    # Shipping comme ligne dédiée si présent
    ship_ht  = float(row.get("shipping_ht")  or 0)
    ship_tva = float(row.get("shipping_tva") or 0)
    if ship_ht > 0:
        lines.append({"desc": "Frais de port", "qty": 1.0, "unit": ship_ht, "tva": ship_tva})
    if not lines:
        raise ValueError("Aucune ligne article détectée dans le CSV.")

    # Sécurité : taux unique (version v1). Sinon, STOP.
    tvas = {round(l["tva"], 4) for l in lines}
    if len(tvas) != 1:
        raise ValueError(f"Taux TVA multiples détectés {tvas}. Utilise un taux unique par facture (v1).")

    return lines

def update_parties(root, row):
    # SELLER
    set_text(pick(root, ".//ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty/ram:Name"),
             row.get("seller_name"))
    set_text(pick(root, ".//ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty/ram:SpecifiedLegalOrganization/ram:ID"),
             row.get("seller_siren"))
    # premier ID de TVA si présent
    vat_node = pick(root, ".//ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty//ram:SpecifiedTaxRegistration/ram:ID")
    set_text(vat_node, row.get("seller_vat"))

    # BUYER
    set_text(pick(root, ".//ram:ApplicableHeaderTradeAgreement/ram:BuyerTradeParty/ram:Name"),
             row.get("buyer_name"))
    set_text(pick(root, ".//ram:ApplicableHeaderTradeAgreement/ram:BuyerTradeParty/ram:SpecifiedLegalOrganization/ram:ID"),
             row.get("buyer_siren"))
    vat_node_b = pick(root, ".//ram:ApplicableHeaderTradeAgreement/ram:BuyerTradeParty//ram:SpecifiedTaxRegistration/ram:ID")
    set_text(vat_node_b, row.get("buyer_vat"))

def update_header(root, row, lines, currency="EUR"):
    # ID + Date + Due date si présent
    set_text(pick(root, ".//rsm:ExchangedDocument/ram:ID"), row["invoice_id"])
    set_text(pick(root, ".//rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString"), date102(row["invoice_date"]))
    dd = (row.get("due_date") or "").strip()
    if dd:
        set_text(pick(root, ".//ram:ApplicableHeaderTradeSettlement//ram:SpecifiedTradePaymentTerms//ram:DueDateDateTime//udt:DateTimeString"),
                 date102(dd))

    # Totaux
    ht   = round(sum(l["qty"] * l["unit"] for l in lines), 2)
    tva  = round(lines[0]["tva"], 2)
    tax  = round(ht * (tva / 100.0), 2)
    ttc  = round(ht + tax, 2)
    sums = pick(root, ".//ram:SpecifiedTradeSettlementHeaderMonetarySummation")
    set_amt(pick(sums, "ram:LineTotalAmount"),         ht,  currency)
    set_amt(pick(sums, "ram:TaxBasisTotalAmount"),     ht,  currency)
    set_amt(pick(sums, "ram:TaxTotalAmount"),          tax, currency)
    set_amt(pick(sums, "ram:GrandTotalAmount"),        ttc, currency)
    set_amt(pick(sums, "ram:DuePayableAmount"),        ttc, currency)

    # Taux TVA d'en-tête (sans ajouter/supprimer de nœuds)
    set_text(pick(root, ".//ram:ApplicableHeaderTradeSettlement//ram:ApplicableTradeTax//ram:RateApplicablePercent"),
             f"{tva:.2f}".rstrip("0").rstrip("."))

def update_lines(root, lines, currency="EUR"):
    # Conteneur des lignes : rsm (CII 100). Fallback ram si template exotique.
    trx = pick(root, ".//rsm:SupplyChainTradeTransaction")
    if trx is None:
        trx = pick(root, ".//ram:SupplyChainTradeTransaction")
    if trx is None:
        raise RuntimeError("Template XML: nœud SupplyChainTradeTransaction introuvable.")

    # Lignes existantes (enfants directs)
    items_direct = trx.findall("./ram:IncludedSupplyChainTradeLineItem", namespaces=NS)
    if not items_direct:
        # fallback: descendants, puis filtre sur le parent
        for it in trx.findall(".//ram:IncludedSupplyChainTradeLineItem", namespaces=NS):
            if it.getparent() is trx:
                items_direct.append(it)
    if not items_direct:
        raise RuntimeError("Template XML: aucun IncludedSupplyChainTradeLineItem trouvé.")

    # On conserve un modèle, puis on supprime les lignes actuelles
    model = items_direct[0]
    for it in items_direct:
        trx.remove(it)

    # Où insérer ? juste AVANT le premier nœud d'entête
    header_names = {
        f"{{{NS['ram']}}}ApplicableHeaderTradeAgreement",
        f"{{{NS['ram']}}}ApplicableHeaderTradeDelivery",
        f"{{{NS['ram']}}}ApplicableHeaderTradeSettlement",
    }
    children = list(trx)
    header_idx = None
    for idx, ch in enumerate(children):
        if ch.tag in header_names:
            header_idx = idx
            break
    if header_idx is None:
        header_idx = len(children)  # pas d'entête trouvé : on append en fin

    # (Ré)création des lignes en respectant la structure du modèle
    for i, l in enumerate(lines):
        new = etree.fromstring(etree.tostring(model))
        # Libellé
        set_text(new.find(".//ram:SpecifiedTradeProduct/ram:Name", namespaces=NS), l["desc"])
        # Prix unitaires (gross/net)
        for xp in (".//ram:GrossPriceProductTradePrice/ram:ChargeAmount",
                   ".//ram:NetPriceProductTradePrice/ram:ChargeAmount"):
            set_amt(new.find(xp, namespaces=NS), l["unit"], currency)
        # Quantité
        qn = new.find(".//ram:SpecifiedLineTradeDelivery/ram:BilledQuantity", namespaces=NS)
        if qn is not None:
            q = l["qty"]
            qn.text = f"{int(q)}" if float(q).is_integer() else f"{q}"
            if "unitCode" not in qn.attrib:
                qn.attrib["unitCode"] = "C62"
        # Total de ligne
        set_amt(new.find(".//ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount", namespaces=NS),
                round(l["qty"] * l["unit"], 2), currency)
        # Taux TVA ligne
        set_text(new.find(".//ram:ApplicableTradeTax/ram:RateApplicablePercent", namespaces=NS),
                 f"{l['tva']:.2f}".rstrip("0").rstrip("."))
        # Insertion à l'emplacement correct
        trx.insert(header_idx + i, new)


def generate(pdf_src, xml_root, out_pdf, tmp_xml):
    import os, sys, subprocess
    from lxml import etree

    os.makedirs(os.path.dirname(out_pdf), exist_ok=True)
    with open(tmp_xml, "wb") as f:
        f.write(etree.tostring(xml_root, encoding="UTF-8", xml_declaration=True))

    if os.path.exists(out_pdf):
        os.remove(out_pdf)

    exe = os.path.join(os.path.dirname(sys.executable), "facturx-pdfgen.exe")
    cmd = [exe, pdf_src, tmp_xml, out_pdf] if os.path.exists(exe) else ["facturx-pdfgen", pdf_src, tmp_xml, out_pdf]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout); print(r.stderr, file=sys.stderr); sys.exit(r.returncode)
    print(r.stdout.strip())



def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv",       default="data/orders_demo.csv")
    ap.add_argument("--template",  default="xml/factur-x.xml")            # XML modèle valide
    ap.add_argument("--pdf",       default="pdf/invoice_template_pdfa.pdf")# SUPPORT PDF/A-3b
    ap.add_argument("--outdir",    default="pdf/out")
    ap.add_argument("--row",       type=int, default=1)
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.csv, newline="", encoding="utf-8")))
    if not rows: sys.exit("CSV vide.")
    if args.row < 1 or args.row > len(rows): sys.exit(f"--row hors bornes (1..{len(rows)})")
    row = rows[args.row - 1]

    currency = (row.get("currency") or "EUR").strip() or "EUR"
    xml_root = etree.parse(args.template).getroot()

    # Remplissage
    lines = parse_lines(row)
    update_parties(xml_root, row)
    update_lines(xml_root, lines, currency=currency)
    update_header(xml_root, row, lines, currency=currency)

    inv = row["invoice_id"]
    out_pdf = os.path.join(args.outdir, f"{inv}.pdf")
    tmp_xml = os.path.join(args.outdir, f"{inv}.xml")
    generate(args.pdf, xml_root, out_pdf, tmp_xml)
    print(f"OK -> {out_pdf}")

if __name__ == "__main__":
    main()
