"""Builds fixtures/giving-tree-2026-fake.xlsx: fake data in the 2026 block layout.

Every family is invented. Each one plants an edge case seen in the real sheet (described by
shape only, never copied). Rerun after editing: uv run python fixtures/make_2026_fake.py
"""
import datetime as dt
from pathlib import Path

from openpyxl import Workbook

HEADER = ['Code', 'Name', 'Phone', 'Address', 'Gender', 'Child_Name', 'Age', 'Size',
          'Wishes', 'Num_Kids', 'Pickup', 'Notes']

# (code, name, phone, address, num_kids, pickup, notes, [kids]); kid = (gender, name, age, size, wishes)
FAMILIES = [
    # plain: one parent, unit with '#', spaced phone, sheet note
    ('T-1', 'Ana Fake', '650 555 0101', '100 Test St #2, Belmont, 94002', 2, None, 'dog in yard',
     [('Girl', 'Kid One', '7', '8', 'bike'), ('Boy', 'Kid Two', 10, 'M', 'ball')]),
    # 'y' parents sharing a last name, two phones with ' - ', Apt + state, Excel-dated size
    ('T-2', 'Ben y Carla Fakeson', '650 555-0102 - 650 555-0103', '200 Sample Ave Apt 3B, San Carlos, CA 94070', 3,
     None, None,
     [('Boy', 'Kid Three', '14', 'S Adult', 'shoes'), ('Girl', 'Kid Four', '9', dt.datetime(2026, 10, 12), 'coat'),
      ('Boy', 'Kid Five', '3', '3T', 'blocks')]),
    # stray space in code, '&' parents with different last names, '# 2' unit, no comma before zip, pickup
    ('T- 3', 'Dora Fake & Eli Other', '650-555-0104', '300 Mock Rd # 4, Redwood City 94061', 1, 'yes', None,
     [('Girl', 'Kid Six', '5', '5T', 'doll')]),
    # 'Last, First', bracket note, ' -' phone, Num_Kids says 3 but only 2 kid rows
    ('T-4', 'Fakeman, Gus [new this year]', '650 555 -0105', '400 Demo Ln, Belmont, 94002', 3, None, None,
     [('Boy', 'Kid Seven', '11', 'L', 'books'), ('Girl', 'Kid Eight', '6', '6', 'paints')]),
    # middle name, paren note, two phones with a space, no commas in address; kid row with notes in B and D
    ('T-5', 'Hal Middle Fake (prefers Spanish)', '650 555-0106 650 555-0107', '500 Example Way Belmont 94002', 1,
     None, None, [('Boy', 'Kid Nine', '8', '8', 'lego')]),
    # 'and' parents, blank phone and address, pickup
    ('T-6', 'Ivy and Jon Faker', None, None, 1, 'yes', None, [('Girl', 'Kid Ten', 12, '12', 'art set')]),
    # 'Unit' word, numeric phone cell (Excel stored it as a number)
    ('T-7', 'Kim Fake', 6505550108, '600 Fake Blvd Unit 5, Belmont, 94002', 1, None, None,
     [('Boy', 'Kid Eleven', '4', '4T', 'truck')]),
]


def build(path):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Giving Tree 2026'
    ws.append(HEADER)
    for code, name, phone, addr, n, pickup, notes, kids in FAMILIES:
        ws.append([code, name, phone, addr, None, None, None, None, None, n, pickup, notes])
        for gender, kid, age, size, wishes in kids:
            ws.append([None, None, None, None, gender, kid, age, size, wishes, None, None, None])
        if code == 'T-5':  # like real row 115: notes typed into family columns on a kid row
            row = ws.max_row
            ws.cell(row=row, column=2, value='needs help, goes to college')
            ws.cell(row=row, column=4, value='gate code at side door')
        if code == 'T-2':
            ws.append([None] * len(HEADER))  # blank spacer row
    wb.save(path)


if __name__ == '__main__':
    out = Path(__file__).with_name('giving-tree-2026-fake.xlsx')
    build(out)
    print(f'wrote {out}')
