"""One-time converter: 2026 block-layout sheet -> two-sheet tabular workbook.

Input (block layout, header in row 1):
    Code | Name | Phone | Address | Gender | Child_Name | Age | Size | Wishes | Num_Kids | Pickup | Notes
    A code row holds the family fields; the rows after it, up to the next code, are its kids.

Output workbook sheets:
    Families: Code | Parent1_Name | Parent2_Name | Phone1 | Phone2 | Street | Unit | City | Zip | Pickup | Notes
    Kids:     Code | Child_Name | Gender | Age | Size | Wishes
    Review:   one row per guess or problem, with the Excel row number, so a human can check it.

The original file is never modified. Printed output is counts and codes only.

Usage:
    uv run python scripts/convert_2026.py "data/Giving Tree 2026.xlsx" "data/Giving Tree 2026 tabular.xlsx"
"""
import argparse
import datetime as dt
import re
import sys
from pathlib import Path

import pandas as pd

FAMILY_COLUMNS = ['Code', 'Parent1_Name', 'Parent2_Name', 'Phone1', 'Phone2',
                  'Street', 'Unit', 'City', 'Zip', 'Pickup', 'Notes']
KID_COLUMNS = ['Code', 'Child_Name', 'Gender', 'Age', 'Size', 'Wishes']
REVIEW_COLUMNS = ['Excel_Row', 'Code', 'Column', 'Issue', 'Original', 'Converted_To']

# Source headers after normalizing (strip, lowercase, spaces -> _). Value = accepted spellings.
SOURCE_HEADERS = {
    'code': ['code'],
    'name': ['name', 'parent_name', 'parent_names', 'family_name'],
    'phone': ['phone'],
    'address': ['address'],
    'gender': ['gender'],
    'child_name': ['child_name'],
    'age': ['age'],
    'size': ['size'],
    'wishes': ['wishes'],
    'num_kids': ['num_kids'],
}
OPTIONAL_SOURCE_HEADERS = {'pickup': ['pickup'], 'notes': ['notes']}

FAMILY_ONLY_FIELDS = ['name', 'phone', 'address', 'num_kids', 'pickup', 'notes']
KID_FIELDS = ['child_name', 'gender', 'age', 'size', 'wishes']

PICKUP_YES = {'yes', 'y', 'x', 'true', '1', 'pickup', 'pick up', 'pick-up'}
PICKUP_NO = {'', 'no', 'n', 'false', '0'}

PHONE_RE = re.compile(r'\(?(\d{3})\)?[\s.\-]*(\d{3})[\s.\-]*(\d{4})')
NOTE_RE = re.compile(r'\[([^\]]*)\]|\(([^)]*)\)')
PARENT_SPLIT_RE = re.compile(r'\s+(?:y|and)\s+|\s*&\s*|\s*/\s*', re.IGNORECASE)
ZIP_RE = re.compile(r'[\s,]*\b(\d{5})(?:-\d{4})?\s*$')
STATE_RE = re.compile(r'[\s,]*\b(?:CA|Calif\.?|California)\s*$', re.IGNORECASE)
UNIT_RE = re.compile(
    r'[\s,]*(?:#\s*|\b(?:apt|apartment|unit|ste|suite|spc|space|rm)\b\.?\s*#?\s*)([A-Za-z]?\d+[A-Za-z]?|[A-Za-z])\b',
    re.IGNORECASE)
UNIT_WORD_RE = re.compile(r'#|\b(?:apt|apartment|unit|ste|suite|spc|space|rm)\b', re.IGNORECASE)
# Used only when an address has no comma between street and city.
STREET_SUFFIX_RE = re.compile(
    r'^(.*\b(?:st|street|ave|avenue|rd|road|dr|drive|way|ln|lane|ct|court|blvd|boulevard|'
    r'pl|place|cir|circle|ter|terrace|hwy|highway|pkwy|parkway|real)\b\.?)\s+(.+)$',
    re.IGNORECASE)


def normalize_header(h):
    return re.sub(r'\s+', '_', str(h).strip().lower())


def cell_text(v):
    """Cell value -> trimmed text. Blank, NaN and None become ''."""
    if v is None or (isinstance(v, float) and pd.isna(v)) or v is pd.NaT:
        return ''
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return re.sub(r'\s+', ' ', str(v)).strip()


def kid_cell(v):
    """Like cell_text, but undoes Excel turning sizes like 10-12 into dates. Returns (text, was_date)."""
    if isinstance(v, (dt.datetime, dt.date, pd.Timestamp)):
        return f'{v.month}-{v.day}', True
    return cell_text(v), False


def clean_code(v):
    return re.sub(r'\s+', '', cell_text(v)).upper()


def split_parents(text):
    """'Ana y Ben Fake' -> ('Ana Fake', 'Ben Fake', notes, issues)."""
    issues = []
    notes = [a or b for a, b in NOTE_RE.findall(text)]
    notes = [n.strip() for n in notes if n.strip()]
    if notes:
        issues.append('note moved from name to Notes')
    rest = re.sub(r'\s+', ' ', NOTE_RE.sub(' ', text)).strip(' ,;-')
    if not rest:
        return '', '', notes, issues + ['no parent name']

    parts = [p.strip(' ,') for p in PARENT_SPLIT_RE.split(rest) if p.strip(' ,')]
    if len(parts) > 2:
        return rest, '', notes, issues + ['more than two parents; left whole in Parent1_Name']

    fixed = []
    for p in parts:
        if p.count(',') == 1:
            last, first = (s.strip() for s in p.split(','))
            p = f'{first} {last}'.strip()
            issues.append('flipped "Last, First" to "First Last"')
        elif ',' in p:
            issues.append('odd commas in name')
        fixed.append(p)

    if len(fixed) == 2:
        p1_words, p2_words = fixed[0].split(), fixed[1].split()
        if len(p1_words) == 1 and len(p2_words) >= 2:
            fixed[0] = ' '.join(p1_words + p2_words[1:])
            issues.append("copied Parent2's last name to Parent1")
    p1 = fixed[0]
    p2 = fixed[1] if len(fixed) == 2 else ''
    if len(p1.split()) == 1:
        issues.append('Parent1 has one word')
    return p1, p2, notes, issues


def split_phones(text):
    """Returns (phone1, phone2, issues). Phones are formatted ###-###-####."""
    if not text:
        return '', '', ['no phone']
    matches = list(PHONE_RE.finditer(text))
    phones = ['-'.join(m.groups()) for m in matches]
    leftover = PHONE_RE.sub(' ', text)
    issues = []
    if not phones:
        issues.append('no phone number found')
    if len(phones) > 2:
        issues.append('more than two phone numbers; kept first two')
    if re.search(r'\d', leftover):
        issues.append('extra digits outside the phone numbers')
    if re.search(r'[A-Za-z]', leftover):
        issues.append('text next to the phone numbers')
    phones += ['', '']
    return phones[0], phones[1], issues


def split_address(text):
    """'100 Test St #2, Belmont, CA 94002' -> ('100 Test St', '2', 'Belmont', '94002', issues)."""
    if not text:
        return '', '', '', '', ['no address']
    issues = []
    s = text

    zip_code = ''
    m = ZIP_RE.search(s)
    if m:
        zip_code = m.group(1)
        s = s[:m.start()]
    else:
        issues.append('no zip')
    s = STATE_RE.sub('', s)

    units = [u.group(1) for u in UNIT_RE.finditer(s)]
    s = UNIT_RE.sub('', s)
    unit = units[0].upper() if units else ''
    if len(units) > 1:
        issues.append('more than one unit; kept the first')

    parts = [p.strip() for p in s.split(',') if p.strip()]
    if len(parts) >= 2:
        street, city = parts[0], parts[-1]
        if len(parts) > 2:
            issues.append('extra comma-separated part dropped')
    elif len(parts) == 1:
        sm = STREET_SUFFIX_RE.match(parts[0])
        if sm:
            street, city = sm.group(1), sm.group(2)
            issues.append('no comma before city; split at street suffix')
        else:
            street, city = parts[0], ''
            issues.append('could not find city')
    else:
        street, city = '', ''
        issues.append('no street')

    if street and not street[0].isdigit():
        issues.append('street does not start with a number')
    if UNIT_WORD_RE.search(street):
        issues.append('unit-like text left in street')
    return street, unit, city, zip_code, issues


def map_source_columns(df):
    """Rename source columns to canonical keys. Raises ValueError listing what's missing."""
    found = {normalize_header(c): c for c in df.columns}
    rename, missing = {}, []
    for key, spellings in {**SOURCE_HEADERS, **OPTIONAL_SOURCE_HEADERS}.items():
        match = next((found[s] for s in spellings if s in found), None)
        if match is not None:
            rename[match] = key
        elif key in SOURCE_HEADERS:
            missing.append(key)
    if missing:
        raise ValueError(f'missing column(s) {missing}; found headers {list(df.columns)}')
    out = df.rename(columns=rename)[list(rename.values())]
    for key in OPTIONAL_SOURCE_HEADERS:
        if key not in out.columns:
            out[key] = None
    return out


def convert(df):
    """Block-layout DataFrame (as read by read_excel) -> (families, kids, review) DataFrames."""
    src = map_source_columns(df)
    families, kids, review = [], [], []

    def flag(row, code, column, issue, original='', converted=''):
        review.append({'Excel_Row': row, 'Code': code, 'Column': column, 'Issue': issue,
                       'Original': original, 'Converted_To': converted})

    current = None  # family dict being filled
    for i, r in src.iterrows():
        excel_row = i + 2  # header is row 1
        code = clean_code(r['code'])

        if code:
            if current:
                families.append(current)
            raw_code = cell_text(r['code'])
            if raw_code.upper() != code:
                flag(excel_row, code, 'Code', 'removed spaces from code', raw_code, code)

            name = cell_text(r['name'])
            p1, p2, notes, issues = split_parents(name)
            for iss in issues:
                flag(excel_row, code, 'Name', iss, name, ' | '.join(x for x in (p1, p2) if x))

            phone = cell_text(r['phone'])
            ph1, ph2, issues = split_phones(phone)
            for iss in issues:
                flag(excel_row, code, 'Phone', iss, phone, ' | '.join(x for x in (ph1, ph2) if x))

            addr = cell_text(r['address'])
            street, unit, city, zip_code, issues = split_address(addr)
            pickup_raw = cell_text(r['pickup']).lower()
            if pickup_raw in PICKUP_YES:
                pickup = 'yes'
            else:
                pickup = ''
                if pickup_raw not in PICKUP_NO:
                    flag(excel_row, code, 'Pickup', 'unrecognized pickup value; treated as delivery',
                         cell_text(r['pickup']), '')
            for iss in issues:
                if iss == 'no address' and pickup:
                    continue  # pickups don't need one
                flag(excel_row, code, 'Address', iss, addr,
                     ' | '.join(x for x in (street, unit and f'Unit {unit}', city, zip_code) if x))

            sheet_note = cell_text(r['notes'])
            current = {
                'Code': code, 'Parent1_Name': p1, 'Parent2_Name': p2, 'Phone1': ph1, 'Phone2': ph2,
                'Street': street, 'Unit': unit, 'City': city, 'Zip': zip_code, 'Pickup': pickup,
                'Notes': '; '.join(n for n in [sheet_note, *notes] if n),
                '_row': excel_row, '_num_kids': cell_text(r['num_kids']), '_kids': 0,
            }
            if any(cell_text(r[f]) for f in KID_FIELDS):
                flag(excel_row, code, 'Child_Name', 'kid details on the family row; not copied to Kids')
            continue

        stray = {f: cell_text(r[f]) for f in FAMILY_ONLY_FIELDS if cell_text(r[f])}
        has_kid = any(cell_text(r[f]) for f in KID_FIELDS)
        if not stray and not has_kid:
            continue  # blank spacer row
        owner = current['Code'] if current else ''
        for f, v in stray.items():
            flag(excel_row, owner, f.title(), 'text on a kid row; not copied, check by hand', v)
        if not has_kid:
            continue
        if current is None:
            flag(excel_row, '', 'Code', 'kid row before the first family; skipped')
            continue

        kid = {'Code': owner}
        for f in KID_FIELDS:
            text, was_date = kid_cell(r[f])
            kid[f.title()] = text
            if was_date:
                flag(excel_row, owner, f.title(), 'Excel had turned this into a date; rewrote as M-D',
                     str(r[f]), text)
        kids.append(kid)
        current['_kids'] += 1

    if current:
        families.append(current)

    seen = set()
    for fam in families:
        if fam['Code'] in seen:
            flag(fam['_row'], fam['Code'], 'Code', 'duplicate code')
        seen.add(fam['Code'])
        typed = fam['_num_kids']
        if not typed:
            flag(fam['_row'], fam['Code'], 'Num_Kids', 'blank; using counted kids', '', str(fam['_kids']))
        elif not typed.isdigit() or int(typed) != fam['_kids']:
            flag(fam['_row'], fam['Code'], 'Num_Kids', 'typed count differs from kid rows',
                 typed, str(fam['_kids']))
        if fam['_kids'] == 0:
            flag(fam['_row'], fam['Code'], 'Child_Name', 'family has no kid rows')

    families_df = pd.DataFrame(families, columns=FAMILY_COLUMNS)
    kids_df = pd.DataFrame(kids, columns=KID_COLUMNS)
    review_df = pd.DataFrame(review, columns=REVIEW_COLUMNS).sort_values('Excel_Row', kind='stable')
    return families_df, kids_df, review_df.reset_index(drop=True)


def write_workbook(path, families, kids, review):
    with pd.ExcelWriter(path, engine='openpyxl') as xw:
        for name, frame in (('Families', families), ('Kids', kids), ('Review', review)):
            frame.to_excel(xw, sheet_name=name, index=False)
            ws = xw.sheets[name]
            ws.freeze_panes = 'A2'
            for col_cells in ws.columns:
                width = max(len(str(c.value or '')) for c in col_cells)
                ws.column_dimensions[col_cells[0].column_letter].width = min(max(width + 2, 8), 50)
                if name != 'Review':
                    for c in col_cells:  # keep text as text so Excel can't re-date sizes or reformat phones
                        c.number_format = '@'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source')
    ap.add_argument('output')
    ap.add_argument('--force', action='store_true', help='overwrite the output file if it exists')
    args = ap.parse_args(argv)

    src, out = Path(args.source), Path(args.output)
    if src.resolve() == out.resolve():
        sys.exit('output must be a different file from the source')
    if out.exists() and not args.force:
        sys.exit(f'{out} exists; it may have hand edits. Pass --force to overwrite.')

    families, kids, review = convert(pd.read_excel(src, sheet_name=0, dtype=object))
    write_workbook(out, families, kids, review)

    print(f'families: {len(families)}  kids: {len(kids)}  pickups: {(families["Pickup"] == "yes").sum()}')
    print(f'review rows: {len(review)}')
    if len(review):
        print(review.groupby(['Column', 'Issue']).size().to_string())
        print('codes with review rows:', ', '.join(sorted(set(review['Code']) - {''})))
    print(f'wrote {out}')


if __name__ == '__main__':
    main()
