"""``find_formula`` accepts the sidecar file name in any capitalisation."""

from ailsa.case.scan import find_formula


def test_any_capitalisation_returns_the_real_file_name(tmp_path):
    (tmp_path / "MolecularFormula.txt").write_text("C10H18O\n")
    assert find_formula(tmp_path) == ("C10H18O", "MolecularFormula.txt")


def test_hyphenated_mixed_case(tmp_path):
    (tmp_path / "Molecular-Formula.txt").write_text("C6H6")
    assert find_formula(tmp_path) == ("C6H6", "Molecular-Formula.txt")


def test_canonical_name_preferred_over_other_names(tmp_path):
    (tmp_path / "MolecularFormula.txt").write_text("C1H4")
    (tmp_path / "molecular-formula.txt").write_text("C2H6")
    assert find_formula(tmp_path) == ("C2H6", "molecular-formula.txt")


def test_directory_with_that_name_is_ignored(tmp_path):
    (tmp_path / "Molecular-Formula.txt").mkdir()
    assert find_formula(tmp_path) == (None, None)
