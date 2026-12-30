from evaluation.audit_f10_data import audit

def test_registry_and_kb_runtime_integrity():
    result = audit()
    knowledge = result['knowledge']
    assert knowledge['documents'] == knowledge['hashes_verified'] >= 20
    assert knowledge['chunks'] >= knowledge['documents']
    assert knowledge['runtime_hits_with_valid_source_ids'] >= knowledge['runtime_probe_count']
    assert knowledge['approved_for_training'] == 0
    assert result['registry']['approved_for_training'] == 0
    assert result['registry']['explicit_release_approved'] == 0
    # CI is intentionally not given the private owner snapshot.
    assert result['historical_market_snapshot']['status'] == 'not provided'
