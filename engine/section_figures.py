"""Look up publisher figures in the checked edition of a generated reading."""

from .catalog import HOME, read_json, safe_id

CATALOGS = HOME / "atlas" / "figures"


def _inside_page(box):
    if not (isinstance(box, list) and len(box) == 4):
        return False
    if not all(type(value) in (int, float) for value in box):
        return False
    x, y, width, height = box
    return 0 <= x < x + width <= 1 and 0 <= y < y + height <= 1


def figures(work, pages):
    """Return the original figure rectangles and captions on the supplied PDF pages.

    Catalogs bind positions to one PDF fingerprint. A catalog is made from the publisher's
    placed image rectangles and caption blocks on the same page; doubtful figures are checked
    against rendered pages. How each catalog was made is recorded in the catalog file itself.
    """
    selected = {page for page in pages if type(page) is int and page > 0}
    if not selected:
        return []
    try:
        catalog = read_json(CATALOGS / (safe_id(work.get("id")) + ".json"))
    except (OSError, ValueError):
        return []
    if not isinstance(catalog, dict) or not catalog.get("sourceId"):
        return []
    if any(catalog.get(key) != work.get(key) for key in ("book", "sourceId")):
        return []
    rows = catalog.get("figures")
    if not isinstance(rows, list):
        return []
    found = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        page, box, caption = row.get("p"), row.get("box"), row.get("caption")
        if type(page) is int and page in selected and _inside_page(box) and isinstance(caption, str) and caption.strip():
            found.append(dict(p=page, box=box, caption=caption))
    return found
