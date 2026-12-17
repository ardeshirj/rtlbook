# All Persian sentences below are synthetic, written for these tests (no book text).
from rtlbook.bench import spacing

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
