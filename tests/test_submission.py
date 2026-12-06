import os, re

def test_submission_within_word_limit_and_sections():
    p = os.path.join(os.path.dirname(__file__), "..", "SUBMISSION.md")
    text = open(p).read()
    assert len(re.findall(r"\S+", text)) <= 800
    for n in range(1, 9):
        assert re.search(rf"^#+\s*{n}\.", text, re.M), f"missing section {n}"
