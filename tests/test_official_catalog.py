from tax_engine.forms.official_catalog import catalog


def test_catalog_marks_only_existing_template_as_downloaded(tmp_path):
    path = tmp_path / "data" / "official_forms" / "2024"
    path.mkdir(parents=True)
    (path / "f1040.pdf").write_bytes(b"template")
    (path / "f1040.fields.json").write_text('{"field_count": 12}')
    entries = catalog(tmp_path)
    form1040 = next(item for item in entries if item["year"] == 2024 and item["code"] == "f1040")
    schedule_a = next(item for item in entries if item["year"] == 2024 and item["code"] == "f1040sa")
    assert form1040["template_status"] == "inventory_ready"
    assert form1040["official_format"] == "XFA"
    assert schedule_a["template_status"] == "missing"
    assert not form1040["production_ready"]
