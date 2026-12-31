import csv
import io

import pytest
from openpyxl import load_workbook

from src.core.exporters import COLUMNS, ExportEntry, file_name, to_csv, to_text, to_xlsx
from src.core.models import Confidence, EntryKind

URL = "https://www.youtube.com/watch?v=x"
HEROES = ExportEntry(EntryKind.TRACK, 270, f"{URL}&t=270s", "Bossma 7", "Heroes", "DJ Juanma Remix", Confidence.SURE,
                     "Sello", "ES1")
GAP = ExportEntry(EntryKind.UNIDENTIFIED, 400, URL)
MAGIC = ExportEntry(EntryKind.TRACK, 3720, URL, "Ñu", "Canción Mágica", confidence=Confidence.DOUBTFUL)


def titled(title, **changes):
    return ExportEntry(EntryKind.TRACK, 0, URL, title=title, **changes)


def read_csv(data):
    return list(csv.reader(io.StringIO(data.decode("utf-8-sig")), delimiter=";"))


def read_xlsx(data):
    return load_workbook(io.BytesIO(data)).active


def test_csv():
    data = to_csv("Mi sesión", [HEROES, GAP, MAGIC])
    assert data.startswith(b"\xef\xbb\xbf")
    assert read_csv(data) == [
        list(COLUMNS),
        ["1", "Bossma 7", "Heroes", "DJ Juanma Remix", "04:30", "Segura", "Sello", "ES1", "Mi sesión", f"{URL}&t=270s"],
        ["2", "Ñu", "Canción Mágica", "", "1:02:00", "Dudosa", "", "", "Mi sesión", URL],
    ]


def test_xlsx():
    sheet = read_xlsx(to_xlsx("Mi sesión", [HEROES, GAP, MAGIC]))
    rows = list(sheet.iter_rows(values_only=True))
    assert rows[0] == ("Mi sesión", *[None] * 9)
    assert rows[1] == COLUMNS
    assert rows[2] == (1, "Bossma 7", "Heroes", "DJ Juanma Remix", "04:30", "Segura", "Sello", "ES1", "Mi sesión",
                       f"{URL}&t=270s")
    assert len(rows) == 4


def test_repeated_songs_are_kept():
    assert len(read_csv(to_csv("x", [HEROES, MAGIC, HEROES]))) == 4


@pytest.mark.parametrize("text", ["=1+1", "+1", "-1", "@SUM(A1)"])
def test_formulas_are_text(text):
    assert read_csv(to_csv(text, [titled(text)]))[1][2] == f"'{text}"
    sheet = read_xlsx(to_xlsx(text, [titled(text)]))
    for cell in (sheet["A1"], sheet["C3"], sheet["I3"]):
        assert (cell.value, cell.data_type) == (text, "s")


def test_separators_and_control_characters():
    entry = titled('Uno; "dos"\nTres\x00\x0b')
    assert read_csv(to_csv("x", [entry]))[1][2] == 'Uno; "dos" Tres'
    assert read_xlsx(to_xlsx("x", [entry]))["C3"].value == 'Uno; "dos" Tres'


@pytest.mark.parametrize("title, expected", [
    ("Angerfist / Defqon 2019", "Angerfist - Defqon 2019"), ("A / / B", "A - - B"), ("AC/DC", "AC/DC")])
def test_slash_in_the_list_name(title, expected):
    assert read_xlsx(to_xlsx(title, [HEROES]))["A1"].value == expected


def test_text():
    assert to_text([HEROES, GAP, MAGIC, titled("Sola")]) == (
        "04:30 Bossma 7 - Heroes (DJ Juanma Remix)\n"
        "06:40 ID - ID\n"
        "1:02:00 Ñu - Canción Mágica\n"
        "00:00 Sola\n")


@pytest.mark.parametrize("title, expected", [
    ("Thunderdome 2019", "Thunderdome 2019"),
    ("Angerfist @ Defqon.1: 2019/2020?", "Angerfist @ Defqon.1 2019-2020"),
    ("Fred again.. | Boiler Room: London", "Fred again.. Boiler Room London"),
    ("Angerfist / Defqon", "Angerfist - Defqon"),
    ("Canción\nMágica", "Canción Mágica"),
    ("..oculto. ", "oculto"),
    ("../../etc/passwd", "-..-etc-passwd"),
    ("CON", "tracklist CON"), ("nul.txt", "tracklist nul.txt"),
    ("???", "tracklist"), ("", "tracklist"), ("///", "tracklist"),
])
def test_file_name(title, expected):
    assert file_name(title, "csv") == f"{expected}.csv"


def test_long_file_name():
    name = file_name("ñ" * 500, "xlsx")
    assert name == "ñ" * 100 + ".xlsx"
