import json

import pytest

import config_2026 as cfg
import routing
from conftest import osrm_down, points_in

A, B, C = (37.55, -122.30), (37.56, -122.31), (37.57, -122.29)


class Recorder:
    """A fake OSRM that returns a fixed answer and remembers the URLs it was asked."""
    def __init__(self, answer):
        self.answer, self.urls = answer, []

    def __call__(self, url, timeout):
        self.urls.append(url)
        return self.answer


TABLE = {'code': 'Ok', 'durations': [[0, 61.4, 120.6], [59.5, 0, 70.2], [118.0, 72.9, 0]]}
ROUTE = {'code': 'Ok', 'routes': [{'geometry': {'coordinates': [[-122.30, 37.55], [-122.305, 37.555],
                                                                [-122.31, 37.56]]}}]}


def test_url_sends_long_lat_and_nothing_else():
    rec = Recorder(TABLE)
    routing.travel_matrix([A, B, C], get=rec)
    url = rec.urls[0]
    assert url.startswith(f'{cfg.OSRM_URL}/table/v1/{cfg.OSRM_PROFILE}/-122.300000,37.550000;')
    assert points_in(url) == [A, B, C]


def test_matrix_rounds_to_whole_seconds_and_keeps_direction():
    m = routing.travel_matrix([A, B, C], get=Recorder(TABLE))
    assert m == [[0, 61, 121], [60, 0, 70], [118, 73, 0]]
    assert m[0][1] != m[1][0]   # one-way streets: i -> j can differ from j -> i


def test_route_path_swaps_back_to_lat_long():
    assert routing.route_path([A, B], get=Recorder(ROUTE)) == [[37.55, -122.30], [37.555, -122.305], [37.56, -122.31]]


def test_second_call_uses_cache_not_server():
    rec = Recorder(TABLE)
    first = routing.travel_matrix([A, B, C], get=rec)
    second = routing.travel_matrix([A, B, C], get=rec)
    assert first == second and len(rec.urls) == 1
    cache = json.load(open(cfg.OSRM_CACHE, encoding='utf-8'))
    assert list(cache) == rec.urls   # cache is readable: request URL -> answer


def test_different_points_or_order_ask_again():
    rec = Recorder(TABLE)
    routing.travel_matrix([A, B, C], get=rec)
    routing.travel_matrix([C, B, A], get=rec)
    assert len(rec.urls) == 2


def test_server_down_raises_routing_unavailable():
    with pytest.raises(routing.RoutingUnavailable, match='could not reach OSRM'):
        routing.travel_matrix([A, B], get=osrm_down)


def test_server_refusal_raises_and_is_not_cached():
    bad = Recorder({'code': 'InvalidQuery', 'message': 'Query string malformed'})
    with pytest.raises(routing.RoutingUnavailable, match='InvalidQuery Query string malformed'):
        routing.travel_matrix([A, B], get=bad)
    with pytest.raises(routing.RoutingUnavailable):
        routing.travel_matrix([A, B], get=bad)
    assert len(bad.urls) == 2


def test_unroutable_pair_raises():
    rec = Recorder({'code': 'Ok', 'durations': [[0, None], [30, 0]]})
    with pytest.raises(routing.RoutingUnavailable, match=r'no road .*\(0, 1\)'):
        routing.travel_matrix([A, B], get=rec)


def test_too_many_points_raises_before_calling(monkeypatch):
    monkeypatch.setattr(cfg, 'OSRM_MAX_TABLE_POINTS', 2)
    rec = Recorder(TABLE)
    with pytest.raises(routing.RoutingUnavailable, match='more than OSRM_MAX_TABLE_POINTS'):
        routing.travel_matrix([A, B, C], get=rec)
    assert rec.urls == []


def test_one_point_is_a_bug_not_a_request():
    with pytest.raises(ValueError):
        routing.travel_matrix([A], get=Recorder(TABLE))


def test_snap_to_road_sends_long_lat_and_returns_lat_long():
    urls = []

    def get(url, timeout):
        urls.append(url)
        return {'code': 'Ok', 'waypoints': [{'location': [-122.3, 37.56]}]}
    assert routing.snap_to_road((37.5, -122.2), get=get) == (37.56, -122.3)
    assert '/nearest/v1/driving/-122.200000,37.500000' in urls[0]
