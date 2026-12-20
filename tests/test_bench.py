# All Persian sentences below are synthetic, written for these tests (no book text).
from rtlbook.bench import breaks, gap_errors, spacing

REF = "او می‌گفت که به خانه رفته است"  # 7 gaps: 6 spaces, 1 half-space


def test_same_text_has_no_spacing_errors():
    assert spacing(REF, REF) == (0, 7)


def test_joined_split_and_half_space_each_count_once():
    assert spacing(REF, "او میگفت که به خانه رفته است") == (1, 7)  # half-space lost
    assert spacing(REF, "او می گفت که بهخانه رفته است") == (2, 7)  # half-space as a space; two words joined
    assert spacing(REF, "او می‌گفت که به خا نه رفته است") == (1, 7)  # a word split


def test_letter_errors_dont_count_as_spacing():
    assert spacing(REF, "او می‌گفت که به خانه رفنه است") == (0, 7)
    assert spacing(REF, "او می‌گفت که بخانه رفته است") == (0, 7)  # a letter lost with the space: a letter error


def test_breaks_of_the_wrong_kind_each_way():
    """A half-space where the reference has a space (a word joined that is two), and a space where it has a
    half-space, are each counted by themselves; a lost gap is neither."""
    found = gap_errors(REF, "او می گفت که به‌خانه رفته‌است")
    assert breaks(found) == {"half_for_space": 2, "space_for_half": 1}
    assert breaks(gap_errors(REF, "او میگفت که به خانه رفته است")) == {"half_for_space": 0, "space_for_half": 0}
