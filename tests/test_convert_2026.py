import datetime as dt
from pathlib import Path

import pandas as pd
import pytest

import convert_2026 as c

FIXTURE = Path(__file__).parents[1] / 'fixtures' / 'giving-tree-2026-fake.xlsx'


# ---- cell parsers ----

@pytest.mark.parametrize('text, p1, p2', [
    ('Ana Fake', 'Ana Fake', ''),
    ('Ben y Carla Fakeson', 'Ben Fakeson', 'Carla Fakeson'),
    ('Ivy and Jon Faker', 'Ivy Faker', 'Jon Faker'),
    ('Dora Fake & Eli Other', 'Dora Fake', 'Eli Other'),
    ('Dora Fake&Eli Other', 'Dora Fake', 'Eli Other'),
    ('Fakeman, Gus', 'Gus Fakeman', ''),
    ('Hal Middle Fake', 'Hal Middle Fake', ''),
    ('Ben Y Carla Fakeson', 'Ben Fakeson', 'Carla Fakeson'),
])
def test_split_parents(text, p1, p2):
    got1, got2, _, _ = c.split_parents(text)
    assert (got1, got2) == (p1, p2)


def test_split_parents_does_not_split_inside_names():
    # 'y' and 'and' only count as separators when they are whole words
    p1, p2, _, _ = c.split_parents('Andy Fakey')
    assert (p1, p2) == ('Andy Fakey', '')


def test_split_parents_moves_notes():
    p1, _, notes, issues = c.split_parents('Hal Fake (prefers Spanish) [new]')
    assert p1 == 'Hal Fake'
    assert notes == ['prefers Spanish', 'new']
    assert 'note moved from name to Notes' in issues


def test_split_parents_three_names_left_whole():
    p1, p2, _, issues = c.split_parents('A Fake & B Fake & C Fake')
    assert (p1, p2) == ('A Fake & B Fake & C Fake', '')
    assert any('more than two' in i for i in issues)


@pytest.mark.parametrize('text, ph1, ph2', [
    ('650 555 0101', '650-555-0101', ''),
    ('650 555-0101', '650-555-0101', ''),
    ('650-555-0101', '650-555-0101', ''),
    ('650 555 -0101', '650-555-0101', ''),
    ('(650) 555-0101', '650-555-0101', ''),
    ('650 555-0101 - 650 555-0102', '650-555-0101', '650-555-0102'),
    ('650 555-0101 650 555-0102', '650-555-0101', '650-555-0102'),
    ('6505550101', '650-555-0101', ''),
])
def test_split_phones(text, ph1, ph2):
    got1, got2, issues = c.split_phones(text)
    assert (got1, got2, issues) == (ph1, ph2, [])


def test_split_phones_flags_short_number():
    _, _, issues = c.split_phones('555-0101')
    assert 'no phone number found' in issues


@pytest.mark.parametrize('text, street, unit, city, zip_code', [
    ('100 Test St #2, Belmont, 94002', '100 Test St', '2', 'Belmont', '94002'),
    ('100 Test St # 2, Belmont, 94002', '100 Test St', '2', 'Belmont', '94002'),
    ('100 Test St, #2, Belmont, 94002', '100 Test St', '2', 'Belmont', '94002'),
    ('200 Sample Ave Apt 3B, San Carlos, CA 94070', '200 Sample Ave', '3B', 'San Carlos', '94070'),
    ('200 Sample Ave Apt. 3b, San Carlos CA 94070', '200 Sample Ave', '3B', 'San Carlos', '94070'),
    ('600 Fake Blvd Unit 5, Belmont, 94002', '600 Fake Blvd', '5', 'Belmont', '94002'),
    ('300 Mock Rd, Redwood City 94061', '300 Mock Rd', '', 'Redwood City', '94061'),
    ('300 Mock Rd, Redwood City, CA 94061-1234', '300 Mock Rd', '', 'Redwood City', '94061'),
    ('500 Example Way Belmont 94002', '500 Example Way', '', 'Belmont', '94002'),
    ('700 El Camino Real San Carlos 94070', '700 El Camino Real', '', 'San Carlos', '94070'),
])
def test_split_address(text, street, unit, city, zip_code):
    s, u, ci, z, _ = c.split_address(text)
    assert (s, u, ci, z) == (street, unit, city, zip_code)


def test_split_address_flags_missing_zip_and_city():
    _, _, _, _, issues = c.split_address('100 Test Something')
    assert 'no zip' in issues
    assert 'could not find city' in issues


def test_split_address_keeps_street_numbers_out_of_unit():
    s, u, _, _, _ = c.split_address('1234 Unity Ct, Belmont, 94002')
    assert (s, u) == ('1234 Unity Ct', '')


def test_kid_cell_undoes_excel_dates():
    assert c.kid_cell(dt.datetime(2026, 10, 12)) == ('10-12', True)
    assert c.kid_cell(14.0) == ('14', False)


def test_clean_code():
    assert c.clean_code('T- 3') == 'T-3'
    assert c.clean_code(' t -1 ') == 'T-1'


# ---- whole fixture ----

@pytest.fixture(scope='module')
def converted():
    return c.convert(pd.read_excel(FIXTURE, sheet_name=0, dtype=object))


def test_counts(converted):
    families, kids, _ = converted
    assert len(families) == 7
    assert len(kids) == 11
    assert list(families['Code']) == [f'T-{i}' for i in range(1, 8)]
    assert set(kids['Code']) <= set(families['Code'])


def test_output_columns(converted):
    families, kids, review = converted
    assert list(families.columns) == c.FAMILY_COLUMNS
    assert list(kids.columns) == c.KID_COLUMNS
    assert list(review.columns) == c.REVIEW_COLUMNS


def test_pickups(converted):
    families, _, review = converted
    assert set(families.loc[families['Pickup'] == 'yes', 'Code']) == {'T-3', 'T-6'}
    # T-6 is a pickup with no address: not flagged
    assert not ((review['Code'] == 'T-6') & (review['Column'] == 'Address')).any()


def test_notes_merged(converted):
    families, _, _ = converted
    notes = families.set_index('Code')['Notes']
    assert notes['T-1'] == 'dog in yard'
    assert notes['T-4'] == 'new this year'
    assert notes['T-5'] == 'prefers Spanish'


def test_numeric_phone_cell(converted):
    families, _, _ = converted
    assert families.set_index('Code').at['T-7', 'Phone1'] == '650-555-0108'


def review_has(review, code, column, issue_part, row=None):
    m = (review['Code'] == code) & (review['Column'] == column) & review['Issue'].str.contains(issue_part, regex=False)
    if row is not None:
        m &= review['Excel_Row'] == row
    return m.any()


def test_review_rows(converted):
    _, _, review = converted
    assert review_has(review, 'T-3', 'Code', 'removed spaces', row=10)
    assert review_has(review, 'T-4', 'Num_Kids', 'differs')
    assert review_has(review, 'T-4', 'Name', 'flipped')
    assert review_has(review, 'T-2', 'Size', 'date')
    assert review_has(review, 'T-6', 'Phone', 'no phone')
    # notes typed on a kid row are reported, with the kid's Excel row, not silently dropped
    assert review_has(review, 'T-5', 'Name', 'kid row', row=16)
    assert review_has(review, 'T-5', 'Address', 'kid row', row=16)
    assert len(review) == 12


def test_kid_row_note_not_copied_into_family(converted):
    families, _, _ = converted
    t5 = families.set_index('Code').loc['T-5']
    assert 'college' not in t5['Notes']
    assert 'gate' not in t5['Street']


def test_missing_header_is_a_clear_error():
    df = pd.DataFrame(columns=['Code', 'Name', 'Phone'])
    with pytest.raises(ValueError, match='missing column'):
        c.convert(df)


def test_header_spacing_and_case_tolerated():
    df = pd.DataFrame([['T-1', 'Ana Fake', '650 555 0101', '1 A St, Belmont, 94002', None, None, None, None, None, 1],
                       [None, None, None, None, 'Girl', 'Kid', '5', '5', 'x', None]],
                      columns=['Code ', 'Name ', 'Phone', 'Address ', 'Gender', 'Child_Name', 'Age ', 'Size',
                               'Wishes', 'Num_Kids'])
    families, kids, _ = c.convert(df)
    assert len(families) == 1 and len(kids) == 1
    assert families.at[0, 'Pickup'] == ''


def test_main_refuses_to_overwrite(tmp_path):
    out = tmp_path / 'out.xlsx'
    out.write_text('hand edits')
    with pytest.raises(SystemExit):
        c.main([str(FIXTURE), str(out)])
    assert out.read_text() == 'hand edits'


def test_main_writes_three_sheets_as_text(tmp_path):
    out = tmp_path / 'out.xlsx'
    c.main([str(FIXTURE), str(out)])
    sheets = pd.read_excel(out, sheet_name=None, dtype=str)
    assert list(sheets) == ['Families', 'Kids', 'Review']
    assert '10-12' in set(sheets['Kids']['Size'])
