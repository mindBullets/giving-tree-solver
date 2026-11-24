from pathlib import Path

import pandas as pd
import pytest

import config_2026 as cfg
import drivers_2026 as dr
import routing
import solve_2026 as s
from conftest import osrm_down

FIXTURES = Path(__file__).parents[1] / 'fixtures'


# ---- drivers ----

def test_fake_driver_fixture():
    drivers, warnings = dr.load_drivers(FIXTURES / 'drivers-fake.csv')
    ids = list(drivers['driver_id'])
    assert 'D-09' not in ids                      # not confirmed
    assert len(ids) == 14
    d13 = drivers.set_index('driver_id').loc['D-13']
    assert d13['capacity_bags'] == cfg.STANDARD_CAPACITY_BAGS
    assert ('D-13', f'blank capacity; using standard {cfg.STANDARD_CAPACITY_BAGS} bags') in warnings


def write_drivers(tmp_path, rows):
    p = tmp_path / 'drivers.csv'
    pd.DataFrame(rows, columns=['driver_id', 'name', 'phone', 'vehicle', 'capacity_bags', 'confirmed']).to_csv(p, index=False)
    return p


@pytest.mark.parametrize('rows, message', [
    ([('D-1', 'a', '', 'suv', '4', 'yes'), ('D-1', 'b', '', 'suv', '4', 'yes')], 'duplicate driver ids'),
    ([('D-1', 'a', '', 'suv', 'big', 'yes')], 'not a positive whole number'),
    ([('D-1', 'a', '', 'suv', '12.5', 'yes')], 'not a positive whole number'),
    ([('D-1', 'a', '', 'suv', '4', 'no')], 'no confirmed drivers'),
])
def test_driver_errors(tmp_path, rows, message):
    with pytest.raises(dr.DriverError, match=message):
        dr.load_drivers(write_drivers(tmp_path, rows))


def test_driver_xlsx_and_messy_headers(tmp_path):
    p = tmp_path / 'd.xlsx'
    pd.DataFrame({'Driver ID': ['D-1'], 'Capacity Bags': [16], 'Confirmed ': ['Yes']}).to_excel(p, index=False)
    drivers, _ = dr.load_drivers(p)
    assert drivers.at[0, 'capacity_bags'] == 16


# ---- solver core ----

def line_matrix(n, step=60):
    """Depot at 0, stops on a line, step seconds apart."""
    return [[abs(i - j) * step for j in range(n)] for i in range(n)]


def stops_of(routes):
    return [[node for node, _, _ in r] for r, _ in routes]


@pytest.mark.parametrize('n_stops, n_drivers, wanted, expected', [
    (64, 10, 4, 4), (10, 5, 4, 2), (3, 5, 4, 0), (8, 2, 4, 4)])
def test_effective_min_stops(n_stops, n_drivers, wanted, expected):
    assert s.effective_min_stops(n_stops, n_drivers, wanted) == expected


def test_all_routed_capacity_respected():
    m = line_matrix(9)
    demands = [0, 2, 3, 1, 2, 4, 1, 2, 3]
    routes, dropped, _ = s.solve(m, demands, [10, 10], min_stops=2, time_limit_s=1)
    assert dropped == []
    visited = sorted(n for r in stops_of(routes) for n in r)
    assert visited == list(range(1, 9))
    for r, _ in routes:
        assert sum(demands[n] for n, _, _ in r) <= 10


def test_every_driver_gets_min_stops():
    m = line_matrix(9)
    routes, _, used = s.solve(m, [0] + [1] * 8, [100, 100, 100], min_stops=2, time_limit_s=1)
    assert used == 2
    assert all(len(r) >= 2 for r in stops_of(routes))


def test_min_stops_applies_to_empty_drivers(monkeypatch):
    # Regression: soft bounds were ignored on empty routes, so a driver could get 0 stops
    # whenever the balance term didn't happen to spread the work.
    monkeypatch.setattr(s, 'BALANCE_COEFFICIENT', 0)
    routes, _, _ = s.solve(line_matrix(9), [0] + [1] * 8, [100, 100, 100], min_stops=2, time_limit_s=2)
    assert all(len(r) >= 2 for r in stops_of(routes))


def test_too_little_capacity_drops_and_reports():
    m = line_matrix(5)
    routes, dropped, _ = s.solve(m, [0, 4, 4, 4, 4], [8], min_stops=0, time_limit_s=1)
    assert len(dropped) == 2
    assert sum(len(r) for r in stops_of(routes)) == 2


def test_arrival_times_increase_and_include_service():
    m = line_matrix(4, step=60)
    routes, _, _ = s.solve(m, [0, 1, 1, 1], [10], min_stops=0, service_s=300, time_limit_s=1)
    route, back = routes[0]
    times = [t for _, t, _ in route]
    assert times == sorted(times)
    assert back >= times[-1] + 300


# ---- end to end on fake data ----

def test_build_routes_end_to_end():
    families = pd.DataFrame({'code': ['T-1', 'T-2', 'T-3', 'T-4', 'T-5'], 'num_kids': [2, 3, 1, 4, 2]})
    geocoded = pd.DataFrame({
        'code': ['T-1', 'T-2', 'T-3', 'T-4', 'T-5'],
        'status': ['address_found', 'address_found', 'pick_up', 'manual', 'address_found'],
        'lat': [37.52, 37.53, '', 37.56, 37.57], 'long': [-122.28, -122.29, '', -122.31, -122.33]})
    drivers = pd.DataFrame({'driver_id': ['D-1', 'D-2'], 'capacity_bags': [8, 16]})
    routes, summary, dropped, _ = s.build_routes(families, geocoded, drivers, time_limit_s=1)
    assert dropped == []
    assert sorted(routes['code']) == ['T-1', 'T-2', 'T-4', 'T-5']   # pickup T-3 not routed
    assert summary['bags'].sum() == 2 + 3 + 4 + 2
    assert (summary['bags'] <= summary['capacity_bags']).all()
    assert set(routes['time_source']) == {'osrm'}


def test_build_routes_reports_oversized_family():
    families = pd.DataFrame({'code': ['T-1', 'T-2'], 'num_kids': [2, 20]})
    geocoded = pd.DataFrame({'code': ['T-1', 'T-2'], 'status': ['address_found'] * 2,
                             'lat': [37.52, 37.53], 'long': [-122.28, -122.29]})
    drivers = pd.DataFrame({'driver_id': ['D-1'], 'capacity_bags': [8]})
    _, _, dropped, _ = s.build_routes(families, geocoded, drivers, time_limit_s=1)
    assert dropped == [('T-2', 'needs more bags than any car holds')]


def five_families():
    families = pd.DataFrame({'code': ['T-1', 'T-2'], 'num_kids': [1, 1]})
    geocoded = pd.DataFrame({'code': ['T-1', 'T-2'], 'status': ['address_found'] * 2,
                             'lat': [37.52, 37.53], 'long': [-122.28, -122.29]})
    drivers = pd.DataFrame({'driver_id': ['D-1'], 'capacity_bags': [8]})
    return families, geocoded, drivers


def test_build_routes_osrm_down_stops(monkeypatch):
    monkeypatch.setattr(routing, '_http_get', osrm_down)
    with pytest.raises(routing.RoutingUnavailable):
        s.build_routes(*five_families(), time_limit_s=1)


def test_build_routes_estimate_is_marked(monkeypatch):
    monkeypatch.setattr(routing, '_http_get', osrm_down)
    routes, _, _, _ = s.build_routes(*five_families(), allow_estimate=True, time_limit_s=1)
    assert set(routes['time_source']) == {'estimate'}


# ---- bikes: at most one bike family per route ----

def test_one_bike_family_per_route():
    m = line_matrix(7)
    has_bike = [False, True, True, False, True, False, False]
    routes, dropped, _ = s.solve(m, [0] + [1] * 6, [20, 20, 20], min_stops=0, time_limit_s=1, has_bike=has_bike)
    assert dropped == []
    for r in stops_of(routes):
        assert sum(has_bike[n] for n in r) <= 1


def test_family_with_two_bikes_still_routes():
    # The limit counts families with a bike, not bikes (decided 2026-11-23).
    families = pd.DataFrame({'code': ['T-1', 'T-2'], 'num_kids': [2, 1], 'bikes': [2, 0]})
    geocoded = pd.DataFrame({'code': ['T-1', 'T-2'], 'status': ['address_found'] * 2,
                             'lat': [37.52, 37.53], 'long': [-122.28, -122.29]})
    drivers = pd.DataFrame({'driver_id': ['D-1'], 'capacity_bags': [8]})
    routes, summary, dropped, _ = s.build_routes(families, geocoded, drivers, time_limit_s=1)
    assert dropped == []
    assert dict(zip(routes['code'], routes['bikes'])) == {'T-1': 2, 'T-2': 0}
    assert summary.loc[0, 'bikes'] == 2


def test_more_bike_families_than_cars_reported():
    families = pd.DataFrame({'code': ['T-1', 'T-2', 'T-3'], 'num_kids': [1, 1, 1], 'bikes': [1, 1, 0]})
    geocoded = pd.DataFrame({'code': ['T-1', 'T-2', 'T-3'], 'status': ['address_found'] * 3,
                             'lat': [37.52, 37.53, 37.54], 'long': [-122.28, -122.29, -122.30]})
    drivers = pd.DataFrame({'driver_id': ['D-1'], 'capacity_bags': [8]})
    routes, _, dropped, _ = s.build_routes(families, geocoded, drivers, time_limit_s=1)
    assert len(dropped) == 1 and dropped[0][1] == 'more bike families than cars'
    assert int((routes['bikes'] > 0).sum()) == 1
