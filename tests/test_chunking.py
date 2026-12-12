from utils.chunking import split_text

def test_split_text():
    chunks = split_text("Experience\nData Analyst\n" * 50)
    assert len(chunks) > 0
