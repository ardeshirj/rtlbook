# Words below are everyday Persian words, chosen for these tests (no book text).
from rtlbook.halfspace import join, join_pages
from rtlbook.model import Line, Page

Z = "‌"


def test_prefixes_and_endings_get_a_half_space():
    assert join("او می رفت") == (f"او می{Z}رفت", 1)
    assert join("نمی دانم") == (f"نمی{Z}دانم", 1)
    assert join("کتاب ها را دیدم") == (f"کتاب{Z}ها را دیدم", 1)
    assert join("بزرگ تر از خانه") == (f"بزرگ{Z}تر از خانه", 1)
    assert join("خانه ام بی صدا بود") == (f"خانه{Z}ام بی{Z}صدا بود", 2)
    assert join("کتاب های تازه") == (f"کتاب{Z}های تازه", 1)


def test_leaves_the_rest_alone():
    assert join("کتاب ام") == ("کتاب ام", 0)  # -am only after a silent h
    assert join("صاحب خانه") == ("صاحب خانه", 0)  # compounds: word knowledge
    assert join("گفت: می") == ("گفت: می", 0)
    assert join("«می» رفت") == ("«می» رفت", 0)  # punctuation between them: two words
    assert join("می، رفت") == ("می، رفت", 0)
    assert join(f"می{Z}رفت") == (f"می{Z}رفت", 0)  # already right
    assert join("۱۲ ها") == ("۱۲ ها", 0)
    assert join("بی بی خانم") == (f"بی{Z}بی خانم", 1)  # a prefix only as a whole word, not after a join


def test_punctuation_outside_stays():
    assert join("«کتاب ها»،") == (f"«کتاب{Z}ها»،", 1)


def test_join_pages():
    page = Page(1, "ocr", lines=[Line("او می رفت", (0, 0, 10, 10)), Line("کتاب ها", (0, 20, 10, 30))])
    assert join_pages([page]) == 2
    assert page.lines[1].text == f"کتاب{Z}ها"


def test_tar_the_word_wet_is_left_apart():
    """تر is also "wet": never joined after a short word (nothing compares it), nor in تر و تازه / تر و خشک."""
    assert join("لباس را تر کرد") == ("لباس را تر کرد", 0)
    assert join("و تر شدند") == ("و تر شدند", 0)
    assert join("با تر دستی") == ("با تر دستی", 0)
    assert join("گل تر و تازه بود") == ("گل تر و تازه بود", 0)
    assert join("هیزم تر و خشک") == ("هیزم تر و خشک", 0)
    assert join("بزرگ تر و بهتر") == (f"بزرگ{Z}تر و بهتر", 1)  # و and another word: the comparative still
    assert join("بی تر دید") == (f"بی{Z}تر دید", 1)  # the prefix's rule, whatever follows it


def test_every_tar_joined_is_listed_for_a_person():
    """A noun before "wet" is still joined, like a comparative: every -tar joined is listed with the words around it,
    by page and line; the other endings and prefixes are not."""
    unsure = []
    assert join("چوب تر را آورد", unsure) == (f"چوب{Z}تر را آورد", 1)
    assert unsure == [f"چوب{Z}تر را آورد"]
    page = Page(3, "ocr", lines=[Line("یک دو سه کوه بلند ترین بود و گل ها", (0, 0, 10, 10)),
                                 Line("او می رفت", (0, 20, 10, 30))])
    found = []
    assert join_pages([page], found) == 3
    assert found == [{"page": 3, "bbox": [0, 0, 10, 10], "words": f"دو سه کوه بلند{Z}ترین بود و گل{Z}ها"}]
