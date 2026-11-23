import functools
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config_2026 as cfg
import run_2026 as run
import solve_2026

ROOT = Path(__file__).parents[1]
DEMO = ROOT / 'demo' / 'output'


@pytest.fixture
def quick_solver(monkeypatch):
    monkeypatch.setattr(solve_2026, 'solve', functools.partial(solve_2026.solve, time_limit_s=1))


def demo_paths(tmp_path):
    geocoded = tmp_path / 'geocoded.csv'
    shutil.copy(DEMO / 'demo-geocoded.csv', geocoded)
    return run.Paths(workbook=str(DEMO / 'demo-families.xlsx'), cars=str(DEMO / 'demo-cars.csv'),
                     geocoded=str(geocoded), routes=str(tmp_path / 'routes.csv'),
                     packets=str(tmp_path / 'routes.xlsx'), map=str(tmp_path / 'map.html'),
                     pictures=str(tmp_path / 'pictures'))


def test_solve_and_output_on_the_fake_season(tmp_path, quick_solver):
    paths = demo_paths(tmp_path)
    results = list(run.run_steps(paths, steps=('solve', 'output')))
    assert [r.step for r in results] == ['solve', 'output'] and all(r.ok for r in results)
    assert 'every delivery family is routed' in results[0].printed
    assert Path(paths.packets).exists() and Path(paths.map).exists()
    assert len(list(Path(paths.pictures).glob('*.png'))) == 12          # one per car


def test_stops_at_first_failure_and_keeps_the_message(tmp_path):
    paths = demo_paths(tmp_path)
    paths.cars = str(tmp_path / 'missing.csv')
    called = []
    results = list(run.run_steps(paths, mains={'geocode': lambda: print('looked up: 0'),
                                               'output': lambda: called.append('output')}))
    assert [r.ok for r in results] == [True, False] and results[0].printed.strip() == 'looked up: 0'
    assert results[1].step == 'solve' and 'missing.csv' in results[1].problem
    assert not called                                                     # output never ran


def test_stop_message_from_a_step_is_reported(tmp_path):
    def stops():
        raise SystemExit('STOP: no confirmed drivers')
    [r] = run.run_steps(demo_paths(tmp_path), steps=('solve',), mains={'solve': stops})
    assert not r.ok and r.problem == 'STOP: no confirmed drivers'


def test_save_pictures_replaces_old_ones(tmp_path):
    import output_2026
    (tmp_path / 'R-99.png').write_bytes(b'old')
    output_2026.save_pictures(tmp_path, {'R-01': b'png'})
    assert sorted(p.name for p in tmp_path.glob('*.png')) == ['R-01.png']


def page(tmp_path, monkeypatch, with_season):
    """The web page run against a temporary folder (never the real data/)."""
    data = tmp_path / 'data'
    data.mkdir()
    if with_season:
        shutil.copy(DEMO / 'demo-families.xlsx', data / Path(cfg.LOADER_INPUT).name)
        shutil.copy(DEMO / 'demo-cars.csv', data / 'cars-2026.csv')
        shutil.copy(DEMO / 'demo-geocoded.csv', data / 'families-2026-geocoded.csv')
        shutil.copy(DEMO / 'demo-routes.xlsx', data / 'routes-2026.xlsx')
        shutil.copytree(DEMO / 'pictures', data / 'route-pictures')
    monkeypatch.setenv('GIVING_TREE_WORKDIR', str(tmp_path))
    return AppTest.from_file(str(ROOT / 'scripts' / 'app_2026.py'), default_timeout=30).run()


def test_web_page_with_nothing_yet(tmp_path, monkeypatch):
    at = page(tmp_path, monkeypatch, with_season=False)
    assert not at.exception
    assert [t.label for t in at.tabs] == ['Make routes', 'Route pictures', 'Address problems']
    assert any('No workbook found' in w.value for w in at.warning)


def test_web_page_shows_a_finished_season(tmp_path, monkeypatch):
    at = page(tmp_path, monkeypatch, with_season=True)
    assert not at.exception
    assert at.selectbox[0].value == cfg.LOADER_INPUT
    assert at.selectbox[1].value == 'data/cars-2026.csv'
    table = at.dataframe[0].value
    assert len(table) == 12                                               # one row per route
    assert table['Google Maps'].str.startswith('https://www.google.com/maps/dir/').all()   # clickable links
    assert any('Every delivery family has a location' in s.value for s in at.success)
