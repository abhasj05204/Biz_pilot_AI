from audit_dataset import audit


def test_audit_detects_leakage_and_missing(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("description,industry,group_id\nBread shop,food,a\nBread shop,food,a\n bread SHOP ,retail,b\n,food,c\n", encoding="utf-8")
    result = audit(path)
    assert result["rows"] == 4
    assert result["missing_rows"] == 1
    assert result["duplicate_rows"] == 1
    assert result["conflicting_labels"] == 1
    assert result["cross_group_duplicates"] == 1
    assert result["groups_per_class"] == {"food": 1, "retail": 1}
