"""Loads the 2026 tabular workbook (made by convert_2026.py, then fixed by hand) for routing.

Reads the Families sheet and only the Code and Wishes columns of Kids. Wishes is used only to
count bikes and is dropped right away, so kid details never enter the pipeline. Returns one row
per family:
    code, parent1_name, parent2_name, phone1, phone2, street, unit, city, zip,
    is_pickup, notes, num_kids, geocode_query, bag_tags, bikes, bikes_from

Bikes (rule: at most one bike family per route): a kid's wish counts as a bike when it has the
whole word bike, bicycle, bici or bicicleta (any case, singular or plural). An optional Bikes column
in the Families sheet overrides the count: blank = use the wishes, a whole number = use that.
bikes_from says which: 'wishes', 'Bikes column' or '' (no bikes).

Bag_Tags is optional (blank until tags are assigned; the column may be missing). Tags are
written as a comma or semicolon list ('12, 13, 14') and come back normalized as '12, 13, 14'.

Hard stops (LoadError): missing sheet or header, blank or duplicate family code,
a Kids code with no family.
Warnings (returned, run continues): family with no kids, delivery family missing
street/city/zip, unrecognized pickup value (treated as delivery).

Usage: uv run python scripts/load_2026.py "data/Giving Tree 2026 tabular.xlsx"
"""
import re
import sys

import pandas as pd

STATE = 'CA'
FAMILY_HEADERS = ['Code', 'Parent1_Name', 'Parent2_Name', 'Phone1', 'Phone2',
                  'Street', 'Unit', 'City', 'Zip', 'Pickup', 'Notes']
OPTIONAL_FAMILY_HEADERS = ['Bag_Tags', 'Bikes']
PICKUP_YES = {'yes', 'y', 'x', 'true'}
PICKUP_NO = {'', 'no', 'n', 'false'}
ADDRESS_PARTS = ['street', 'city', 'zip']
BIKE_RE = re.compile(r'\b(?:bikes?|bicycles?|bicis?|bicicletas?)\b', re.IGNORECASE)


class LoadError(Exception):
    pass


def _text(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ''
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return re.sub(r'\s+', ' ', str(v)).strip()


def _code(v):
    return re.sub(r'\s+', '', _text(v)).upper()


def _sheet(path, name, **kw):
    try:
        return pd.read_excel(path, sheet_name=name, dtype=object, **kw)
    except ValueError as e:
        if 'not found' in str(e).lower():
            raise LoadError(f'sheet {name!r} not found in {path}') from e
        raise


def _check_headers(df, required, sheet):
    df.columns = [str(c).strip() for c in df.columns]
    missing = [h for h in required if h not in df.columns]
    if missing:
        raise LoadError(f'{sheet} sheet is missing column(s) {missing}; found {list(df.columns)}')


def tag_list(text):
    """'12, 13;14' -> ['12', '13', '14']. Spaces inside a tag are kept."""
    return [t.strip() for t in re.split(r'[,;]', text or '') if t.strip()]


def is_bike_wish(text):
    return bool(BIKE_RE.search(text or ''))


def _bike_override(text):
    """Bikes column cell -> int, None for blank, or ValueError for anything else."""
    if text == '':
        return None
    if not text.isdigit():
        raise ValueError(text)
    return int(text)


def load_families(path):
    """Returns (families DataFrame, warnings list of (code, issue))."""
    fam = _sheet(path, 'Families')
    _check_headers(fam, FAMILY_HEADERS, 'Families')
    kids = _sheet(path, 'Kids')
    _check_headers(kids, ['Code'], 'Kids')
    if 'Wishes' not in kids.columns:
        kids['Wishes'] = ''
    kid_bikes = kids['Wishes'].map(_text).map(is_bike_wish)   # a yes/no per kid; the text is not kept
    kids = kids[['Code']]  # nothing else from Kids is kept

    for h in OPTIONAL_FAMILY_HEADERS:
        if h not in fam.columns:
            fam[h] = ''
    fam = fam[FAMILY_HEADERS + OPTIONAL_FAMILY_HEADERS].map(_text)
    fam = fam[fam.ne('').any(axis=1)]  # drop fully blank rows
    fam['Code'] = fam['Code'].map(_code)
    fam.columns = [c.lower() for c in fam.columns]

    if (fam['code'] == '').any():
        raise LoadError(f'{(fam["code"] == "").sum()} family row(s) have no Code')
    dupes = sorted(fam.loc[fam['code'].duplicated(), 'code'].unique())
    if dupes:
        raise LoadError(f'duplicate family codes: {dupes}')

    kid_codes = kids['Code'].map(_code)
    kid_codes = kid_codes[kid_codes != '']
    orphans = sorted(set(kid_codes) - set(fam['code']))
    if orphans:
        raise LoadError(f'Kids sheet has codes with no family: {orphans}')

    warnings = []
    pickup = fam.pop('pickup').str.lower()
    for code in fam.loc[~pickup.isin(PICKUP_YES | PICKUP_NO), 'code']:
        warnings.append((code, 'unrecognized pickup value; treated as delivery'))
    fam['is_pickup'] = pickup.isin(PICKUP_YES)

    fam['num_kids'] = fam['code'].map(kid_codes.value_counts()).fillna(0).astype(int)
    for code in fam.loc[fam['num_kids'] == 0, 'code']:
        warnings.append((code, 'no kids on the Kids sheet'))

    for _, r in fam[~fam['is_pickup']].iterrows():
        gaps = [p for p in ADDRESS_PARTS if not r[p]]
        if gaps:
            warnings.append((r['code'], f'delivery family missing {"/".join(gaps)}'))

    fam['geocode_query'] = [
        f'{r.street}, {r.city}, {STATE} {r.zip}'.strip() if r.street else ''
        for r in fam.itertuples()
    ]
    fam['bag_tags'] = fam['bag_tags'].map(lambda t: ', '.join(tag_list(t)))

    from_wishes = kid_codes.to_frame('code').assign(bike=kid_bikes[kid_codes.index]).groupby('code')['bike'].sum()
    bikes, bikes_from = [], []
    for code, cell in zip(fam['code'], fam.pop('bikes')):
        auto = int(from_wishes.get(code, 0))
        try:
            override = _bike_override(cell)
        except ValueError:
            warnings.append((code, 'Bikes column is not a whole number; counted bikes from wishes'))
            override = None
        n = auto if override is None else override
        bikes.append(n)
        bikes_from.append('' if n == 0 else 'wishes' if override is None else 'Bikes column')
    fam['bikes'], fam['bikes_from'] = bikes, bikes_from

    cols = ['code', 'parent1_name', 'parent2_name', 'phone1', 'phone2', 'street', 'unit',
            'city', 'zip', 'is_pickup', 'notes', 'num_kids', 'geocode_query', 'bag_tags', 'bikes', 'bikes_from']
    return fam[cols].reset_index(drop=True), warnings


def bike_line(fam):
    """One line naming every bike family so a human can check the wishes match."""
    b = fam[fam['bikes'] > 0]
    if b.empty:
        return 'bike families: 0'
    parts = [f'{r.code} ({r.bikes}{", from Bikes column" if r.bikes_from == "Bikes column" else ""}'
             f'{", pickup" if r.is_pickup else ""})' for r in b.itertuples()]
    return f'bike families: {len(b)}: ' + ', '.join(parts)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        sys.exit('usage: load_2026.py <tabular workbook>')
    try:
        fam, warnings = load_families(argv[0])
    except LoadError as e:
        sys.exit(f'STOP: {e}')
    print(f'families: {len(fam)}  deliveries: {(~fam["is_pickup"]).sum()}  '
          f'pickups: {fam["is_pickup"].sum()}  kids: {fam["num_kids"].sum()}')
    print(bike_line(fam))
    print(f'warnings: {len(warnings)}')
    by_issue = {}
    for code, issue in warnings:
        by_issue.setdefault(issue, []).append(code)
    for issue, codes in by_issue.items():
        print(f'  {issue}: {", ".join(codes)}')


if __name__ == '__main__':
    main()
