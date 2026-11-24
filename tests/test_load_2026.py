import pandas as pd
import pytest

import load_2026 as L

FAM_HEADER = L.FAMILY_HEADERS


def fam_row(code, street='1 A St', city='Belmont', zip_code='94002', pickup='', **kw):
    row = dict.fromkeys(FAM_HEADER, '')
    row.update(Code=code, Parent1_Name='Ana Fake', Phone1='650-555-0101',
               Street=street, City=city, Zip=zip_code, Pickup=pickup)
    row.update(kw)
    return row


def write_book(path, families, kid_codes, kid_extra=True):
    fam = pd.DataFrame(families, columns=FAM_HEADER)
    kids = pd.DataFrame({'Code': kid_codes})
    if kid_extra:
        kids['Child_Name'] = 'Secret Kid'
        kids['Wishes'] = 'secret wish'
    with pd.ExcelWriter(path) as xw:
        fam.to_excel(xw, sheet_name='Families', index=False)
        kids.to_excel(xw, sheet_name='Kids', index=False)
    return path


@pytest.fixture
def book(tmp_path):
    families = [
        fam_row('T-1', Unit='2', Notes='dog in yard'),
        fam_row('T-2', zip_code=94070, city='San Carlos'),           # zip stored as a number
        fam_row('T-3', street='', city='Hayward', zip_code='', pickup='yes'),  # pickup, incomplete address
        fam_row('T-4', zip_code=''),                                 # delivery missing zip
        fam_row('T-5'),                                              # no kids
        fam_row('T-6', pickup='maybe'),                              # odd pickup value
        fam_row(' t- 7 '),                                           # messy code
    ]
    kids = ['T-1', 'T-1', 'T-2', 'T-3', 'T-4', 'T-6', 'T-7', 'T-7', 'T-7']
    return write_book(tmp_path / 'tab.xlsx', families, kids)


def test_rows_and_columns(book):
    fam, _ = L.load_families(book)
    assert list(fam['code']) == ['T-1', 'T-2', 'T-3', 'T-4', 'T-5', 'T-6', 'T-7']
    assert list(fam.columns) == ['code', 'parent1_name', 'parent2_name', 'phone1', 'phone2', 'street',
                                 'unit', 'city', 'zip', 'is_pickup', 'notes', 'num_kids', 'geocode_query', 'bag_tags',
                                 'bikes', 'bikes_from']
    assert set(fam['bag_tags']) == {''}   # Bag_Tags column missing from the sheet -> blank


def test_kid_details_never_loaded(book):
    fam, _ = L.load_families(book)
    flat = fam.astype(str).to_numpy().ravel()
    assert not any('Secret' in v or 'secret' in v for v in flat)


def test_num_kids_counted(book):
    fam, _ = L.load_families(book)
    assert dict(zip(fam['code'], fam['num_kids'])) == {
        'T-1': 2, 'T-2': 1, 'T-3': 1, 'T-4': 1, 'T-5': 0, 'T-6': 1, 'T-7': 3}


def test_pickup_flag(book):
    fam, _ = L.load_families(book)
    assert list(fam.loc[fam['is_pickup'], 'code']) == ['T-3']


def test_geocode_query_leaves_out_unit(book):
    fam, _ = L.load_families(book)
    q = fam.set_index('code')['geocode_query']
    assert q['T-1'] == '1 A St, Belmont, CA 94002'
    assert q['T-2'] == '1 A St, San Carlos, CA 94070'
    assert q['T-3'] == ''
    assert fam.set_index('code').at['T-1', 'unit'] == '2'


def test_warnings(book):
    _, warnings = L.load_families(book)
    assert sorted(warnings) == sorted([
        ('T-4', 'delivery family missing zip'),
        ('T-5', 'no kids on the Kids sheet'),
        ('T-6', 'unrecognized pickup value; treated as delivery'),
    ])


def test_pickup_with_incomplete_address_is_not_warned(book):
    _, warnings = L.load_families(book)
    assert not [w for w in warnings if w[0] == 'T-3']


def test_blank_rows_ignored(tmp_path):
    p = write_book(tmp_path / 'b.xlsx', [fam_row('T-1'), dict.fromkeys(FAM_HEADER, '')], ['T-1'])
    fam, _ = L.load_families(p)
    assert len(fam) == 1


@pytest.mark.parametrize('families, kids, message', [
    ([fam_row('T-1'), fam_row('T-1')], ['T-1'], 'duplicate family codes'),
    ([fam_row('T-1'), fam_row('T- 1')], ['T-1'], 'duplicate family codes'),
    ([fam_row('T-1')], ['T-1', 'T-9'], "no family: ['T-9']"),
    ([fam_row('T-1'), fam_row('', Notes='orphan note')], ['T-1'], 'no Code'),
])
def test_hard_stops(tmp_path, families, kids, message):
    p = write_book(tmp_path / 'bad.xlsx', families, kids)
    with pytest.raises(L.LoadError, match=message.replace('[', r'\[').replace(']', r'\]')):
        L.load_families(p)


def test_missing_header_stops(tmp_path):
    p = tmp_path / 'h.xlsx'
    with pd.ExcelWriter(p) as xw:
        pd.DataFrame({'Code': ['T-1'], 'Street': ['1 A St']}).to_excel(xw, sheet_name='Families', index=False)
        pd.DataFrame({'Code': ['T-1']}).to_excel(xw, sheet_name='Kids', index=False)
    with pytest.raises(L.LoadError, match='missing column'):
        L.load_families(p)


def test_missing_sheet_stops(tmp_path):
    p = tmp_path / 's.xlsx'
    pd.DataFrame([fam_row('T-1')], columns=FAM_HEADER).to_excel(p, sheet_name='Families', index=False)
    with pytest.raises(L.LoadError, match="'Kids' not found"):
        L.load_families(p)


def test_reads_converter_output(tmp_path):
    """The converter's output on the block fixture loads cleanly."""
    import convert_2026
    from pathlib import Path
    out = tmp_path / 'conv.xlsx'
    convert_2026.main([str(Path(__file__).parents[1] / 'fixtures' / 'giving-tree-2026-fake.xlsx'), str(out)])
    fam, warnings = L.load_families(out)
    assert len(fam) == 7
    assert fam['num_kids'].sum() == 11
    assert ('T-6', 'delivery family missing street/city/zip') not in warnings  # T-6 is a pickup


def test_main_stop_message(tmp_path, capsys):
    p = write_book(tmp_path / 'bad.xlsx', [fam_row('T-1'), fam_row('T-1')], ['T-1'])
    with pytest.raises(SystemExit) as e:
        L.main([str(p)])
    assert 'STOP: duplicate family codes' in str(e.value)


def test_bag_tags_normalized(tmp_path):
    families = [fam_row('T-1', Bag_Tags='12,13 ; 14'), fam_row('T-2', Bag_Tags=''), fam_row('T-3', Bag_Tags=21),
                fam_row('T-4', Bag_Tags='A 1, A 2,')]
    p = tmp_path / 'tab.xlsx'
    with pd.ExcelWriter(p) as xw:
        pd.DataFrame(families).to_excel(xw, sheet_name='Families', index=False)
        pd.DataFrame({'Code': ['T-1', 'T-2', 'T-3', 'T-4']}).to_excel(xw, sheet_name='Kids', index=False)
    fam, _ = L.load_families(p)
    assert list(fam['bag_tags']) == ['12, 13, 14', '', '21', 'A 1, A 2']


@pytest.mark.parametrize('text, tags', [('', []), ('12', ['12']), ('12, 13;14', ['12', '13', '14']),
                                        ('E-4-1, E-4-2', ['E-4-1', 'E-4-2']), (' , ', [])])
def test_tag_list(text, tags):
    assert L.tag_list(text) == tags


# ---- bikes ----

@pytest.mark.parametrize('wish, is_bike', [
    ('Bike', True), ('a bicycle and a ball', True), ('BICI roja', True), ('bicicleta', True),
    ('2 bikes', True), ('bicicletas', True), ('scooter', False), ('motorbike toy', False),
    ('biker jacket', False), ('', False)])
def test_is_bike_wish(wish, is_bike):
    assert L.is_bike_wish(wish) is is_bike


def bike_book(tmp_path, bikes_column=None):
    families = [fam_row('T-1'), fam_row('T-2'), fam_row('T-3'), fam_row('T-4', pickup='yes'), fam_row('T-5')]
    fam = pd.DataFrame(families, columns=FAM_HEADER)
    if bikes_column is not None:
        fam['Bikes'] = bikes_column
    kids = pd.DataFrame({'Code': ['T-1', 'T-1', 'T-2', 'T-3', 'T-4', 'T-5'],
                         'Wishes': ['Bike', 'bicicleta', 'lego', 'Bicycle', 'bike', 'doll']})
    p = tmp_path / 'bikes.xlsx'
    with pd.ExcelWriter(p) as xw:
        fam.to_excel(xw, sheet_name='Families', index=False)
        kids.to_excel(xw, sheet_name='Kids', index=False)
    return p


def test_bikes_counted_from_wishes(tmp_path):
    fam, _ = L.load_families(bike_book(tmp_path))
    assert dict(zip(fam['code'], fam['bikes'])) == {'T-1': 2, 'T-2': 0, 'T-3': 1, 'T-4': 1, 'T-5': 0}
    assert dict(zip(fam['code'], fam['bikes_from'])) == {
        'T-1': 'wishes', 'T-2': '', 'T-3': 'wishes', 'T-4': 'wishes', 'T-5': ''}


def test_bikes_column_overrides(tmp_path):
    # T-1 '' = use wishes; T-2 1 = a bike the wishes missed; T-3 0 = false hit; T-5 'lots' = not a number
    fam, warnings = L.load_families(bike_book(tmp_path, ['', 1, 0, '', 'lots']))
    assert dict(zip(fam['code'], fam['bikes'])) == {'T-1': 2, 'T-2': 1, 'T-3': 0, 'T-4': 1, 'T-5': 0}
    assert fam.set_index('code').at['T-2', 'bikes_from'] == 'Bikes column'
    assert ('T-5', 'Bikes column is not a whole number; counted bikes from wishes') in warnings


def test_wish_text_never_kept(tmp_path):
    fam, _ = L.load_families(bike_book(tmp_path))
    flat = fam.astype(str).to_numpy().ravel()
    assert not any(w in flat for w in ['Bike', 'bicicleta', 'lego', 'Bicycle', 'doll'])


def test_no_wishes_column_means_no_bikes(book):
    fam, _ = L.load_families(book)    # 'secret wish' only
    assert set(fam['bikes']) == {0}


def test_bike_line(tmp_path):
    fam, _ = L.load_families(bike_book(tmp_path, ['', 1, '', '', '']))
    assert L.bike_line(fam) == ('bike families: 4: T-1 (2), T-2 (1, from Bikes column), T-3 (1), '
                                'T-4 (1, pickup)')
