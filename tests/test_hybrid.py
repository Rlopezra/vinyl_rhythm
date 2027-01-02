from src.recommend.hybrid import minmax, blend

def test_minmax_range():
    result = minmax({"a": 2.0, "b": 4.0, "c": 3.0})
    assert result == {"a": 0.0, "b": 1.0, "c": 0.5}

def test_minmax_empty():
    assert minmax({}) == {}

def test_minmax_all_equal():
    result = minmax({"a": 0.374, "b": 0.374})
    assert result == {"a": 1.0, "b": 1.0}
    
def test_blend_union_and_weights():
    scores = {
        "graph":  {"a": 2.0, "b": 4.0},         # normalizes to a=0.0, b=1.0
        "vector": {"b": 0.9, "c": 0.8},         # normalizes to b=1.0, c=0.0
    }
    fused, norm = blend(scores, {"graph": 0.5, "vector": 0.5})
    assert fused == {"a": 0.0, "b": 1.0, "c": 0.0}
    
def test_blend_union_and_weights_second():
    scores = {
        "graph":  {"a": 2.0, "b": 4.0},         # normalizes to a=0.0, b=1.0
        "vector": {"b": 0.9, "c": 0.8},         # normalizes to b=1.0, c=0.0
    }
    fused, norm = blend(scores, {"graph": 1, "vector": 0})
    assert fused == {"a": 0.0, "b": 1.0, "c": 0.0}