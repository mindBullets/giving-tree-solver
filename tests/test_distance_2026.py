import pandas as pd
import pytest

import config_2026 as cfg
import distance_2026 as d
import routing
from conftest import osrm_down


def geocoded(rows):
    return pd.DataFrame(rows, columns=['code', 'status', 'lat', 'long'])


GOOD = geocoded([
    ('T-1', 'address_found', 37.52, -122.28),
    ('T-2', 'manual', 37.55, -122.30),
    ('T-3', 'pick_up', '', ''),
])


def test_depot_first_and_pickups_left_out():
    stops = d.load_stops(GOOD)
    assert list(stops['code']) == [cfg.DEPOT_LABEL, 'T-1', 'T-2']
    assert stops.at[0, 'lat'] == cfg.DEPOT['lat']


def test_missing_coordinates_stop_the_run():
    bad = geocoded([('T-1', 'address_found', 37.52, -122.28), ('T-2', 'not_found', '', ''),
                    ('T-4', 'no_address', None, None)])
    with pytest.raises(d.MissingCoordinates, match=r"\['T-2', 'T-4'\]"):
        d.load_stops(bad)


def test_travel_seconds_formula():
    # 1 degree of latitude is ~69.1 miles; x1.3 detour at 25 mph -> ~3.59 h
    s = d.travel_seconds(37.0, -122.0, 38.0, -122.0, detour=1.3, mph=25)
    assert s == pytest.approx(69.1 * 1.3 / 25 * 3600, rel=0.01)
    assert isinstance(s, int)


def test_estimate_matrix_square_symmetric_zero_diagonal():
    m = d.estimate_matrix(d.load_stops(GOOD))
    assert len(m) == 3 and all(len(r) == 3 for r in m)
    assert all(m[i][i] == 0 for i in range(3))
    assert all(m[i][j] == m[j][i] for i in range(3) for j in range(3))
    assert all(m[i][j] > 0 for i in range(3) for j in range(3) if i != j)


def test_main_writes_labeled_csv(tmp_path):
    src, dst = tmp_path / 'geo.csv', tmp_path / 'm.csv'
    GOOD.to_csv(src, index=False)
    d.main([str(src), str(dst)])
    m = pd.read_csv(dst, index_col=0)
    assert list(m.index) == list(m.columns) == [cfg.DEPOT_LABEL, 'T-1', 'T-2']


def test_main_stop_message(tmp_path):
    src = tmp_path / 'geo.csv'
    geocoded([('T-1', 'not_found', '', '')]).to_csv(src, index=False)
    with pytest.raises(SystemExit, match='STOP: deliveries with no lat/long'):
        d.main([str(src), str(tmp_path / 'm.csv')])


def test_build_matrix_uses_osrm_in_stop_order():
    seen = []

    def fake(points):
        seen.append(points)
        return [[0, 1, 2], [3, 0, 4], [5, 6, 0]]
    m, estimated = d.build_matrix(d.load_stops(GOOD), matrix_fn=fake)
    assert m == [[0, 1, 2], [3, 0, 4], [5, 6, 0]] and estimated is False
    assert seen[0][0] == (cfg.DEPOT['lat'], cfg.DEPOT['long']) and seen[0][1] == (37.52, -122.28)


def test_osrm_down_stops_without_flag(monkeypatch):
    monkeypatch.setattr(routing, '_http_get', osrm_down)
    with pytest.raises(routing.RoutingUnavailable):
        d.build_matrix(d.load_stops(GOOD))


def test_osrm_down_with_flag_falls_back_and_says_so(monkeypatch, capsys):
    monkeypatch.setattr(routing, '_http_get', osrm_down)
    stops = d.load_stops(GOOD)
    m, estimated = d.build_matrix(stops, allow_estimate=True)
    assert estimated is True and m == d.estimate_matrix(stops)
    assert 'ESTIMATES' in capsys.readouterr().out


def test_main_osrm_down_message_names_the_flag(tmp_path, monkeypatch):
    monkeypatch.setattr(routing, '_http_get', osrm_down)
    src = tmp_path / 'geo.csv'
    GOOD.to_csv(src, index=False)
    with pytest.raises(SystemExit, match='--allow-estimate'):
        d.main([str(src), str(tmp_path / 'm.csv')])
    d.main([str(src), str(tmp_path / 'm.csv'), '--allow-estimate'])
    assert (tmp_path / 'm.csv').exists()


def test_split_flag():
    assert d.split_flag(['a', '--allow-estimate', 'b']) == (['a', 'b'], True)
    assert d.split_flag(['a']) == (['a'], False)
