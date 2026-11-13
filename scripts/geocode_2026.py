"""Geocodes the 2026 families (from load_2026) and flags what a human should check.

Same design as geocode.py (2025): one status per family, reuse of earlier results when the
address hasn't changed, summary of codes to review. Differences:
  - input comes from the loader (Street/City/Zip already split, unit already separate)
  - Nominatim gets a structured query first, then free text as a fallback; `method` records which
  - hand fixes: set a row's status to `manual` and type its lat/long in the output CSV;
    reruns keep it as long as the family's address is unchanged
  - every delivery gets miles_from_depot; beyond RADIUS_MILES it is flagged, never dropped

Output (data/, git-ignored) holds codes, statuses and coordinates only; names and phones stay
in the workbook and are joined back by code later.

Usage: uv run python scripts/geocode_2026.py [tabular workbook] [output csv]
"""
import sys
from pathlib import Path

import pandas as pd

import config_2026 as cfg
from geo import haversine_miles
from load_2026 import LoadError, load_families

# Statuses: address_found, interpolated, imprecise, not_found, no_address, pick_up, manual
REUSABLE_STATUSES = {'address_found', 'interpolated', 'manual'}
REVIEW_STATUSES = {'interpolated', 'imprecise', 'not_found', 'no_address'}
OUTPUT_COLUMNS = ['code', 'status', 'method', 'needs_review', 'review_reason', 'lat', 'long',
                  'miles_from_depot', 'place_rank', 'geocode_query', 'nominatim_returned']


def status_for_rank(rank):
    if rank > cfg.INTERPOLATED_PLACE_RANK:
        return 'address_found'
    if rank == cfg.INTERPOLATED_PLACE_RANK:
        return 'interpolated'
    return 'imprecise'


def lookup(family, geocode):
    """Structured query first, free text second. Returns (location or None, method)."""
    structured = {'street': family['street'], 'city': family['city'], 'state': cfg.STATE,
                  'postalcode': family['zip'], 'country': cfg.COUNTRY}
    structured = {k: v for k, v in structured.items() if v}
    location = geocode(structured)
    if location is not None:
        return location, 'structured'
    location = geocode(family['geocode_query'])
    return location, ('free_text' if location is not None else '')


def _blank(v):
    return v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == ''


def _reusable(prev, family):
    """Previous row if it can be kept as is, else None. Returns (row or None, note)."""
    if prev is None or prev.get('status') not in REUSABLE_STATUSES:
        return None, ''
    if str(prev.get('geocode_query') or '') != family['geocode_query']:
        if prev['status'] == 'manual':
            return None, 'address changed, so the manual lat/long was dropped'
        return None, ''
    try:
        float(prev['lat']), float(prev['long'])
    except (TypeError, ValueError, KeyError):
        return None, 'manual row has no valid lat/long'
    return prev, ''


def geocode_families(families, previous, geocode, radius_miles=cfg.RADIUS_MILES, depot=cfg.DEPOT):
    """families: loader output. previous: {code: row dict} from the last run.
    geocode: callable(query) -> geopy Location or None. Returns (DataFrame, counts dict)."""
    rows = []
    looked_up = reused = 0
    for _, fam in families.iterrows():
        code = fam['code']
        row = dict.fromkeys(OUTPUT_COLUMNS, '')
        row.update(code=code, geocode_query=fam['geocode_query'])
        reasons = []

        if fam['is_pickup']:
            row.update(status='pick_up', method='', needs_review=False)
            rows.append(row)
            continue
        if not fam['geocode_query']:
            row.update(status='no_address')
            reasons.append('no address')
        else:
            prev, note = _reusable(previous.get(code), fam)
            if note:
                reasons.append(note)
            if prev is not None:
                row.update({k: prev.get(k, '') for k in OUTPUT_COLUMNS
                            if k not in ('code', 'needs_review', 'review_reason')})
                row['geocode_query'] = fam['geocode_query']
                if prev['status'] == 'manual':
                    row['method'] = 'manual'
                reused += 1
            else:
                looked_up += 1
                location, method = lookup(fam, geocode)
                if location is None:
                    row.update(status='not_found', method='')
                else:
                    rank = location.raw.get('place_rank', 0)
                    row.update(status=status_for_rank(rank), method=method, place_rank=rank,
                               lat=location.latitude, long=location.longitude,
                               nominatim_returned=location.address)

        if row['status'] in REVIEW_STATUSES and row['status'] != 'no_address':
            reasons.append(row['status'].replace('_', ' '))
        if not _blank(row['lat']):
            miles = haversine_miles(depot['lat'], depot['long'], float(row['lat']), float(row['long']))
            row['miles_from_depot'] = round(miles, 1)
            if miles > radius_miles:
                reasons.append(f'outside {radius_miles} mi radius')
        row['needs_review'] = bool(reasons)
        row['review_reason'] = '; '.join(reasons)
        rows.append(row)

    out = pd.DataFrame(rows, columns=OUTPUT_COLUMNS)
    out['needs_review'] = out['needs_review'].astype(bool)
    return out, {'looked_up': looked_up, 'reused': reused}


def read_previous(path):
    p = Path(path)
    if not p.is_file():
        return {}
    prev = pd.read_csv(p, dtype={'code': str, 'geocode_query': str}, keep_default_na=False)
    return prev.set_index('code').to_dict('index')


def make_geocoder():
    from geopy.extra.rate_limiter import RateLimiter
    from geopy.geocoders import Nominatim
    geolocator = Nominatim(user_agent='giving-tree-route-prototype', timeout=10)
    return RateLimiter(geolocator.geocode, min_delay_seconds=1)


def summarize(out, counts, radius_miles=cfg.RADIUS_MILES):
    lines = [f'looked up: {counts["looked_up"]}  reused: {counts["reused"]}',
             'status: ' + ', '.join(f'{k} {v}' for k, v in out['status'].value_counts().items())]
    methods = out.loc[out['method'] != '', 'method'].value_counts()
    if len(methods):
        lines.append('method: ' + ', '.join(f'{k} {v}' for k, v in methods.items()))
    miles = pd.to_numeric(out['miles_from_depot'], errors='coerce')
    if miles.notna().any():
        lines.append(f'farthest delivery: {miles.max():.1f} mi (radius {radius_miles} mi)')
    review = out[out['needs_review']]
    lines.append(f'needs review: {len(review)}')
    for _, r in review.iterrows():
        dist = f' ({r["miles_from_depot"]} mi)' if r['miles_from_depot'] != '' else ''
        lines.append(f'  {r["code"]}: {r["review_reason"]}{dist}')
    return '\n'.join(lines)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    src = argv[0] if len(argv) > 0 else cfg.LOADER_INPUT
    dst = argv[1] if len(argv) > 1 else cfg.GEOCODED_OUTPUT
    try:
        families, warnings = load_families(src)
    except LoadError as e:
        sys.exit(f'STOP: {e}')
    if warnings:
        print(f'loader warnings: {len(warnings)} (run load_2026.py to see them)')
    out, counts = geocode_families(families, read_previous(dst), make_geocoder())
    out.to_csv(dst, index=False)
    print(summarize(out, counts))
    print(f'wrote {dst}')


if __name__ == '__main__':
    main()
