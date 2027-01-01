"""Secondary diagnostics must not silently promote failed strict responses."""
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"llm/diagnostics"))
from stage4_closeout import diagnose, number_equal

def test_format_and_value_differ():
    row = {"kind":"numeric","spec":{"metric":"revenue","unit":"INR","expected":"42.00"}}
    def flags(raw):
        return diagnose(row,{"response":raw,"objective":False})
    assert flags('{"status":"calculated","metric":"revenue","unit":"INR","value":42}') == ["numeric_representation_only"]
    assert flags('{"status":"calculated","metric":"revenue","unit":"USD","value":"41.00"}') == ["wrong_or_missing_unit","wrong_numeric_value"]
    assert flags('bad') == ["invalid_or_nonobject_json"]
    assert "fenced_json" in flags('```json\n{"status":"calculated","metric":"revenue","unit":"INR","value":"42.00"}\n```')
    assert not number_equal(True,1)
    assert not number_equal("NaN","NaN")

def test_tool_keys_and_values():
    row={"kind":"tool","spec":{"tool":"market_size","arguments":{"buyers":20,"annual_spend":"25.00"}}}
    p={"response":'{"status":"tool_request","tool":"market_size","arguments":{"buyers":21,"annual_spend":"25.00"}}',"objective":False}
    assert diagnose(row,p)==["wrong_argument_values"]
