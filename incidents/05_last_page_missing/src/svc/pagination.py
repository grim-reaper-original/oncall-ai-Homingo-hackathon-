class PageNotFound(Exception):
    pass


def total_pages(total: int, per_page: int) -> int:
    return total // per_page


def get_page(items, page, per_page=20):
    pages = total_pages(len(items), per_page)
    if page < 1 or page > pages:
        raise PageNotFound(f"page {page} out of range (pages={pages})")
    start = (page - 1) * per_page
    return items[start:start + per_page]
