from utils.ats import calculate_overall_match

def test_overall_match():
    from config import ATS_WEIGHT, SEMANTIC_WEIGHT
    assert calculate_overall_match(80, 90) == round(80 * ATS_WEIGHT + 90 * SEMANTIC_WEIGHT, 1)
