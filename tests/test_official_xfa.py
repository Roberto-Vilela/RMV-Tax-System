import pikepdf

from tax_engine.forms.official_xfa import fill_form1040


def test_form1040_xfa_dataset_can_be_filled(tmp_path):
    output = tmp_path / "filled-1040.pdf"
    fill_form1040(2024, {"1a_wages": 40000}, output)
    with pikepdf.Pdf.open(output) as pdf:
        xfa = pdf.Root["/AcroForm"]["/XFA"]
        datasets = next(xfa[i + 1] for i in range(0, len(xfa), 2) if str(xfa[i]) == "datasets")
        assert b"<f1_32>40000</f1_32>" in datasets.read_bytes()
