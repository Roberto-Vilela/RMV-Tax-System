from tax_engine.forms.official_field_maps import form1040_field_map


def test_form1040_map_resolves_every_supported_year():
    for year in range(2021, 2026):
        mapping = form1040_field_map(year)
        assert mapping["1a_wages"].startswith("f")
        assert mapping["33_total_payments"].startswith("f") or mapping["33_total_payments"] == "R10"


def test_form1040_year_specific_field_names():
    assert form1040_field_map(2021)["27_eitc"] == "f2_16"
    assert form1040_field_map(2024)["2b_interest"] == "f1_43"
    assert form1040_field_map(2025)["2b_interest"] == "f1_59"
