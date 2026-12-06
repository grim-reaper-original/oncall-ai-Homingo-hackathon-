import pytest
from svc.pagination import PageNotFound, get_page, total_pages


def test_exact_multiple():
    assert total_pages(40, 20) == 2


def test_single_item():
    assert total_pages(1, 20) == 1


def test_page_past_end_still_errors():
    with pytest.raises(PageNotFound):
        get_page(list(range(45)), 4)


def test_empty_list_has_no_pages():
    with pytest.raises(PageNotFound):
        get_page([], 1)
