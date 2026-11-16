"""Runs the whole season in order: geocode -> solve -> output. Used by the web page (app_2026.py)
and from the command line.

Each step is the same script you'd run by hand; this only calls their main() in order, keeps what
they print, and stops at the first step that fails (a STOP message or an error), so later steps
never run on stale or missing input.

Usage: uv run python scripts/run_2026.py [family workbook] [cars list] [--allow-estimate]
"""
import io
import sys
import traceback
from contextlib import redirect_stdout
from dataclasses import dataclass

import config_2026 as cfg
import geocode_2026
import output_2026
import solve_2026
from distance_2026 import ALLOW_ESTIMATE_FLAG, split_flag

CARS_INPUT = 'data/cars-2026.csv'
STEPS = ('geocode', 'solve', 'output')
STEP_TITLES = {'geocode': 'Find families on the map', 'solve': 'Make routes', 'output': 'Write packets and map'}


@dataclass
class Paths:
    """Where each step reads and writes. Defaults are the data/ files from config."""
    workbook: str = cfg.LOADER_INPUT
    cars: str = CARS_INPUT
    geocoded: str = cfg.GEOCODED_OUTPUT
    routes: str = cfg.ROUTES_OUTPUT
    packets: str = cfg.OUTPUT_WORKBOOK
    map: str = cfg.OUTPUT_MAP
    pictures: str = cfg.OUTPUT_PICTURES


@dataclass
class StepResult:
    step: str
    ok: bool
    printed: str      # what the step printed (counts and codes only)
    problem: str = ''  # STOP message or error, when not ok


def run_steps(paths, allow_estimate=False, steps=STEPS, mains=None):
    """Yields a StepResult per step as it finishes; stops after the first failure.
    mains: {step: function()} to replace a step (tests)."""
    flag = [ALLOW_ESTIMATE_FLAG] if allow_estimate else []
    calls = {
        'geocode': lambda: geocode_2026.main([paths.workbook, paths.geocoded]),
        'solve': lambda: solve_2026.main([paths.workbook, paths.geocoded, paths.cars, paths.routes] + flag),
        'output': lambda: output_2026.main([paths.workbook, paths.geocoded, paths.cars, paths.routes] + flag,
                                           out_workbook=paths.packets, out_map=paths.map,
                                           out_pictures=paths.pictures),
    }
    for step in steps:
        call = (lambda s=step: mains[s]()) if mains and step in mains else calls[step]
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                call()
        except SystemExit as e:          # the scripts stop with sys.exit('STOP: ...')
            if e.code not in (None, 0):
                yield StepResult(step, False, buf.getvalue(), str(e.code))
                return
        except Exception as e:           # a bug or a file problem: show it, don't hide it
            yield StepResult(step, False, buf.getvalue(),
                             f'{type(e).__name__}: {e}\n\n{traceback.format_exc(limit=3)}')
            return
        yield StepResult(step, True, buf.getvalue())


def main(argv=None):
    argv, allow_estimate = split_flag(sys.argv[1:] if argv is None else argv)
    paths = Paths(**{k: v for k, v in zip(('workbook', 'cars'), argv)})
    for r in run_steps(paths, allow_estimate):
        print(f'== {STEP_TITLES[r.step]} ==')
        print(r.printed.rstrip())
        if not r.ok:
            sys.exit(r.problem)
    print('done')


if __name__ == '__main__':
    main()
