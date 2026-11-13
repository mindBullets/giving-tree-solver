from types import SimpleNamespace

import pandas as pd
import pytest

import geocode_2026 as g
from geo import haversine_miles

DEPOT = {'lat': 37.5583, 'long': -122.3228}
NEAR = (37.52, -122.28)    # ~3.5 mi
FAR = (37.67, -122.08)     # ~15.6 mi


def loc(lat, lon, rank=30, address='somewhere'):
    return SimpleNamespace(latitude=lat, longitude=lon, address=address, raw={'place_rank': rank})


def fam(code, street='1 A St', city='Belmont', zip_code='94002', pickup=False):
    q = f'{street}, {city}, CA {zip_code}' if street else ''
    return {'code': code, 'street': street, 'unit': '', 'city': city, 'zip': zip_code,
            'is_pickup': pickup, 'geocode_query': q}


class FakeGeocoder:
    """Answers by street. structured=False makes structured (dict) queries miss."""
    def __init__(self, answers, structured=True):
        self.answers, self.structured, self.calls = answers, structured, []

    def __call__(self, query):
        self.calls.append(query)
        if isinstance(query, dict):
            return self.answers.get(query.get('street')) if self.structured else None
        street = query.split(',')[0]
        return self.answers.get(street)


def run(families, answers, previous=None, structured=True, radius=15):
    geo = FakeGeocoder(answers, structured)
    out, counts = g.geocode_families(pd.DataFrame(families), previous or {}, geo, radius, DEPOT)
    return out.set_index('code'), counts, geo


def test_haversine_known_distance():
    # San Francisco to Los Angeles, about 347 miles
    assert haversine_miles(37.7749, -122.4194, 34.0522, -118.2437) == pytest.approx(347, abs=2)
    assert haversine_miles(*NEAR, *NEAR) == 0


@pytest.mark.parametrize('rank, status', [(30, 'address_found'), (29, 'address_found'),
                                          (28, 'interpolated'), (26, 'imprecise')])
def test_status_for_rank(rank, status):
    assert g.status_for_rank(rank) == status


def test_found_structured():
    out, counts, geo = run([fam('T-1')], {'1 A St': loc(*NEAR)})
    r = out.loc['T-1']
    assert (r['status'], r['method'], r['needs_review']) == ('address_found', 'structured', False)
    assert r['miles_from_depot'] == pytest.approx(3.5, abs=0.3)
    assert geo.calls[0] == {'street': '1 A St', 'city': 'Belmont', 'state': 'CA',
                            'postalcode': '94002', 'country': 'USA'}
    assert counts == {'looked_up': 1, 'reused': 0}


def test_falls_back_to_free_text():
    out, _, geo = run([fam('T-1')], {'1 A St': loc(*NEAR)}, structured=False)
    assert out.loc['T-1', 'method'] == 'free_text'
    assert geo.calls[1] == '1 A St, Belmont, CA 94002'


def test_not_found_flagged():
    out, _, _ = run([fam('T-1')], {})
    r = out.loc['T-1']
    assert (r['status'], r['needs_review'], r['review_reason']) == ('not_found', True, 'not found')


def test_interpolated_and_imprecise_flagged():
    out, _, _ = run([fam('T-1'), fam('T-2', street='2 B St')],
                    {'1 A St': loc(*NEAR, rank=28), '2 B St': loc(*NEAR, rank=26)})
    assert out.loc['T-1', 'review_reason'] == 'interpolated'
    assert out.loc['T-2', 'review_reason'] == 'imprecise'


def test_outside_radius_flagged_not_dropped():
    out, _, _ = run([fam('T-1')], {'1 A St': loc(*FAR)})
    r = out.loc['T-1']
    assert r['status'] == 'address_found'
    assert r['needs_review'] and r['review_reason'] == 'outside 15 mi radius'
    out, _, _ = run([fam('T-1')], {'1 A St': loc(*FAR)}, radius=20)
    assert not out.loc['T-1', 'needs_review']


def test_pickup_never_geocoded():
    out, counts, geo = run([fam('T-1', street='', city='Hayward', zip_code='', pickup=True)], {})
    assert out.loc['T-1', 'status'] == 'pick_up'
    assert not out.loc['T-1', 'needs_review']
    assert geo.calls == [] and counts['looked_up'] == 0


def test_delivery_without_address():
    out, _, geo = run([fam('T-1', street='')], {})
    assert out.loc['T-1', 'status'] == 'no_address'
    assert out.loc['T-1', 'review_reason'] == 'no address'
    assert geo.calls == []


def prev_row(f, status='address_found', lat=NEAR[0], lon=NEAR[1], method='structured'):
    return {'status': status, 'method': method, 'lat': lat, 'long': lon, 'place_rank': 30,
            'geocode_query': f['geocode_query'], 'nominatim_returned': 'x'}


def test_reuse_when_address_unchanged():
    f = fam('T-1')
    out, counts, geo = run([f], {}, previous={'T-1': prev_row(f)})
    assert geo.calls == [] and counts == {'looked_up': 0, 'reused': 1}
    assert out.loc['T-1', 'status'] == 'address_found'


def test_relookup_when_address_changed():
    f = fam('T-1')
    old = prev_row(fam('T-1', street='9 Old St'))
    out, counts, geo = run([f], {'1 A St': loc(*NEAR)}, previous={'T-1': old})
    assert counts['looked_up'] == 1


def test_not_found_is_retried():
    f = fam('T-1')
    out, counts, _ = run([f], {'1 A St': loc(*NEAR)}, previous={'T-1': prev_row(f, status='not_found', lat='', lon='')})
    assert counts['looked_up'] == 1 and out.loc['T-1', 'status'] == 'address_found'


def test_manual_kept_and_still_radius_checked():
    f = fam('T-1')
    out, counts, geo = run([f], {}, previous={'T-1': prev_row(f, status='manual', lat=FAR[0], lon=FAR[1], method='')})
    r = out.loc['T-1']
    assert geo.calls == [] and r['status'] == 'manual'
    assert r['review_reason'] == 'outside 15 mi radius'


def test_manual_dropped_when_address_changes():
    old = prev_row(fam('T-1', street='9 Old St'), status='manual')
    out, _, _ = run([fam('T-1')], {'1 A St': loc(*NEAR)}, previous={'T-1': old})
    r = out.loc['T-1']
    assert r['status'] == 'address_found'
    assert 'manual lat/long was dropped' in r['review_reason']


def test_manual_without_coordinates_is_relooked_up():
    f = fam('T-1')
    out, _, _ = run([f], {}, previous={'T-1': prev_row(f, status='manual', lat='', lon='')})
    assert out.loc['T-1', 'status'] == 'not_found'
    assert 'no valid lat/long' in out.loc['T-1', 'review_reason']


def test_csv_round_trip_reuse(tmp_path):
    """Write output, read it back the way main() does, and confirm a rerun reuses it."""
    f = fam('T-1')
    out, _, _ = run([f], {'1 A St': loc(*NEAR)})
    p = tmp_path / 'geo.csv'
    out.reset_index().to_csv(p, index=False)
    _, counts, geo = run([f], {}, previous=g.read_previous(p))
    assert geo.calls == [] and counts['reused'] == 1


def test_summary_lists_review_codes_and_farthest():
    pickup = fam('T-3', street='', city='Hayward', zip_code='', pickup=True)
    out, counts, _ = run([fam('T-1'), fam('T-2', street='2 B St'), pickup], {'1 A St': loc(*FAR)})
    assert out['needs_review'].dtype == bool
    text = g.summarize(out.reset_index(), counts, 15)
    assert 'T-1: outside 15 mi radius' in text
    assert 'T-2: not found' in text
    assert 'farthest delivery: 15.' in text
