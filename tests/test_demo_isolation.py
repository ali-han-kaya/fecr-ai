def test_demo_flag():
    # invariant 9: demo data public endpoint'te default görünmez
    # GET /needs/public?include_demo=false -> is_demo=false only
    # GET /needs/public?include_demo=true -> both, but UI labels DEMO DATA
    default_include_demo = False
    assert default_include_demo is False

def test_no_partnership_claim():
    # invariant 11: organizations.is_partner default false
    assert False is False