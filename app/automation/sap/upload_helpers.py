from datetime import date


def format_sap_date(value: date) -> str:
    months = (
        "jan", "fev", "mar", "abr", "mai", "jun",
        "jul", "ago", "set", "out", "nov", "dez",
    )
    return f"{value.day} de {months[value.month - 1]} de {value.year}"


def digits(value) -> str:
    import re

    return re.sub(r"\D", "", str(value or ""))


def box_inside(box, container):
    if not box or not container:
        return False
    return (
        box["x"] >= container["x"]
        and box["y"] >= container["y"]
        and box["x"] + box["width"] <= container["x"] + container["width"]
        and box["y"] + box["height"] <= container["y"] + container["height"]
    )
