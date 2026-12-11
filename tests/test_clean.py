from src.wrangle.clean import clean_name, normalize_role, split_roles

def test_strips_number_suffix():
    assert clean_name("Héctor Lavoe (2)") == "Héctor Lavoe"

def test_leaves_normal_names_alone():
    assert clean_name("Tito Puente") == "Tito Puente"
    
def test_strips_double_digit_number_suffix():
    assert clean_name("Tito Puente (234)") == "Tito Puente"
    
def test_role_strips_brackets():
    assert normalize_role("Engineer [Recording Engineer]") == "Engineer"

def test_role_merges_variants():
    assert normalize_role("Written-By") == normalize_role("Written By")
    
def test_role_coro():
    assert normalize_role("Backing Vocals") == "Coro"
    
def test_split_roles_multiple():
    assert split_roles("Vibraphone, Timbales") == ["Vibraphone", "Timbales"]

def test_split_roles_with_brackets():
    assert split_roles("Photography By [Cover], Design") == ["Artwork", "Artwork"]
    
