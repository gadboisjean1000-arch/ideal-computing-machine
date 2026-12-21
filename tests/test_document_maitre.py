import pathlib
import pytest

DOC_PATH = pathlib.Path(__file__).resolve().parent.parent / "Document_Maitre.md"

@pytest.fixture(scope="module")
def document_text():
    return DOC_PATH.read_text(encoding="utf-8")

def test_rule_4_section_exists(document_text):
    assert "### Règle 4" in document_text, "Section Règle 4 missing in Document_Maitre.md"

def test_rule_4_content(document_text):
    # Verify bullet points are present
    bullets = [
        "son statut ;",
        "ses preuves ;",
        "son contexte temporel ;",
        "ses conditions de révision ;",
        "son mode d'archivage."
    ]
    for bullet in bullets:
        assert bullet in document_text, f"Bullet '{bullet}' not found in Règle 4"

def test_concluding_poem(document_text):
    poem_line = "Nous savons certaines choses."
    assert poem_line in document_text, "Concluding poem not found after Règle 4"
