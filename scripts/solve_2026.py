"""Builds delivery routes with OR-Tools (capacitated vehicle routing).

- The church is the depot: every route starts and ends there.
- Each confirmed driver is one vehicle with a capacity in bags.
- Each family needs num_kids x BAGS_PER_KID bags.
- At most MAX_BIKE_FAMILIES_PER_ROUTE families with a bike per route (a second capacity, like bags).
- Every driver should get at least MIN_STOPS_PER_DRIVER stops (soft; lowered automatically
  when there are more drivers than the stops allow).
- Cost = drive time + SERVICE_MINUTES per stop, with a balance term so no route runs far longer.
- A family that can't fit is dropped and reported, never silently lost.

Drive times come from OSRM (see distance_2026). If OSRM is unreachable the run stops, unless
--allow-estimate is given; then straight-line estimates are used and every row says so.

Output (data/, codes and driver ids only): one row per stop, in driving order, with a time_source
column ('osrm' or 'estimate') so the output step can label estimated routes.

Usage: uv run python scripts/solve_2026.py [tabular workbook] [geocoded csv] [drivers file] [routes csv] [--allow-estimate]
"""
import sys

import pandas as pd
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

import config_2026 as cfg
import routing
from distance_2026 import ALLOW_ESTIMATE_FLAG, MissingCoordinates, build_matrix, load_stops, split_flag
from drivers_2026 import DriverError, load_drivers
from load_2026 import LoadError, load_families

DROP_PENALTY = 10_000_000      # far above any route cost, so dropping is a last resort
MIN_STOPS_PENALTY = 1_000_000  # per missing stop below the minimum; outranks balance and drive time
BALANCE_COEFFICIENT = 100      # weight on the longest route's time
OVER_TARGET_COEFFICIENT = 100  # per second a route runs past TARGET_ROUTE_MINUTES
HORIZON_S = 12 * 3600
ROUTE_COLUMNS = ['driver_id', 'stop', 'code', 'bags', 'bikes', 'arrive_min', 'time_source']


def effective_min_stops(n_stops, n_drivers, wanted=cfg.MIN_STOPS_PER_DRIVER):
    return max(0, min(wanted, n_stops // n_drivers)) if n_drivers else 0


def solve(matrix, demands, capacities, min_stops=cfg.MIN_STOPS_PER_DRIVER,
          service_s=cfg.SERVICE_MINUTES * 60, time_limit_s=cfg.SOLVER_TIME_LIMIT_S,
          target_route_s=cfg.TARGET_ROUTE_MINUTES * 60, has_bike=None,
          max_bike_families=cfg.MAX_BIKE_FAMILIES_PER_ROUTE):
    """matrix: seconds, node 0 = depot. demands: bags per node (0 for depot).
    has_bike: True per node for a family with a bike (None = no bikes); each route takes at most
    max_bike_families of them.
    Returns (routes: list per vehicle of [(node, arrival_s, load_after)], dropped nodes, min_stops used)."""
    n, v = len(matrix), len(capacities)
    manager = pywrapcp.RoutingIndexManager(n, v, 0)
    routing = pywrapcp.RoutingModel(manager)

    def time_cb(i, j):
        a, b = manager.IndexToNode(i), manager.IndexToNode(j)
        return matrix[a][b] + (service_s if a != 0 else 0)
    time_idx = routing.RegisterTransitCallback(time_cb)
    routing.SetArcCostEvaluatorOfAllVehicles(time_idx)
    routing.AddDimension(time_idx, 0, HORIZON_S, True, 'Time')
    time_dim = routing.GetDimensionOrDie('Time')
    time_dim.SetGlobalSpanCostCoefficient(BALANCE_COEFFICIENT)
    # Every route over the target pays per extra second, so each long route is pushed down
    # (the global span term alone only sees the single longest route).
    for k in range(v):
        time_dim.SetCumulVarSoftUpperBound(routing.End(k), target_route_s, OVER_TARGET_COEFFICIENT)

    demand_idx = routing.RegisterUnaryTransitCallback(lambda i: demands[manager.IndexToNode(i)])
    routing.AddDimensionWithVehicleCapacity(demand_idx, 0, list(capacities), True, 'Bags')
    bags_dim = routing.GetDimensionOrDie('Bags')

    if has_bike and any(has_bike):
        bike_idx = routing.RegisterUnaryTransitCallback(lambda i: int(bool(has_bike[manager.IndexToNode(i)])))
        routing.AddDimension(bike_idx, 0, max_bike_families, True, 'Bikes')

    used_min = effective_min_stops(n - 1, v, min_stops)
    if used_min:
        count_idx = routing.RegisterUnaryTransitCallback(lambda i: 0 if manager.IndexToNode(i) == 0 else 1)
        routing.AddDimension(count_idx, 0, n, True, 'Stops')
        stops_dim = routing.GetDimensionOrDie('Stops')
        for k in range(v):
            # OR-Tools skips soft bounds on empty routes unless the vehicle counts as used when empty.
            routing.SetVehicleUsedWhenEmpty(True, k)
            stops_dim.SetCumulVarSoftLowerBound(routing.End(k), used_min, MIN_STOPS_PENALTY)

    for node in range(1, n):
        routing.AddDisjunction([manager.NodeToIndex(node)], DROP_PENALTY)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromSeconds(int(time_limit_s))
    solution = routing.SolveWithParameters(params)
    if solution is None:
        raise RuntimeError('OR-Tools found no solution')

    routes, visited = [], set()
    for k in range(v):
        idx, route = routing.Start(k), []
        idx = solution.Value(routing.NextVar(idx))
        while not routing.IsEnd(idx):
            node = manager.IndexToNode(idx)
            route.append((node, solution.Value(time_dim.CumulVar(idx)), solution.Value(bags_dim.CumulVar(idx))))
            visited.add(node)
            idx = solution.Value(routing.NextVar(idx))
        back = solution.Value(time_dim.CumulVar(idx))
        routes.append((route, back))
    dropped = [node for node in range(1, n) if node not in visited]
    return routes, dropped, used_min


def build_routes(families, geocoded, drivers, allow_estimate=False, matrix_fn=None, **solve_kw):
    """Returns (routes DataFrame, per-driver summary DataFrame, dropped list of (code, reason), min_stops)."""
    stops = load_stops(geocoded)
    bags_by_code = dict(zip(families['code'], families['num_kids'] * cfg.BAGS_PER_KID))
    codes = list(stops['code'])
    unknown = [c for c in codes[1:] if c not in bags_by_code]
    if unknown:
        raise LoadError(f'geocoded codes not in the workbook: {unknown}')
    demands = [0] + [int(bags_by_code[c]) for c in codes[1:]]
    bikes_by_code = dict(zip(families['code'], families['bikes'])) if 'bikes' in families else {}
    bikes = [0] + [int(bikes_by_code.get(c, 0)) for c in codes[1:]]
    capacities = list(drivers['capacity_bags'])

    matrix, estimated = build_matrix(stops, allow_estimate, matrix_fn)
    source = 'estimate' if estimated else 'osrm'
    routes, dropped, used_min = solve(matrix, demands, capacities, has_bike=[b > 0 for b in bikes], **solve_kw)

    rows, summary = [], []
    for k, (route, back_s) in enumerate(routes):
        did = drivers.at[k, 'driver_id']
        for order, (node, arrive_s, load_after) in enumerate(route, start=1):
            rows.append({'driver_id': did, 'stop': order, 'code': codes[node], 'bags': demands[node],
                         'bikes': bikes[node], 'arrive_min': round(arrive_s / 60), 'time_source': source})
        summary.append({'driver_id': did, 'stops': len(route), 'bags': sum(demands[n] for n, _, _ in route),
                        'bikes': sum(bikes[n] for n, _, _ in route),
                        'capacity_bags': capacities[k], 'route_min': round(back_s / 60)})
    max_cap = max(capacities)
    too_many_bikes = sum(b > 0 for b in bikes) > len(capacities) * cfg.MAX_BIKE_FAMILIES_PER_ROUTE

    def reason(n):
        if demands[n] > max_cap:
            return 'needs more bags than any car holds'
        if bikes[n] and too_many_bikes:
            return 'more bike families than cars'
        return 'did not fit in the available cars'
    dropped_out = [(codes[n], reason(n)) for n in dropped]
    return (pd.DataFrame(rows, columns=ROUTE_COLUMNS),
            pd.DataFrame(summary), dropped_out, used_min)


def main(argv=None):
    argv, allow_estimate = split_flag(sys.argv[1:] if argv is None else argv)
    paths = argv + [None] * (4 - len(argv))
    workbook = paths[0] or cfg.LOADER_INPUT
    geocoded_path = paths[1] or cfg.GEOCODED_OUTPUT
    drivers_path = paths[2] or cfg.DRIVERS_INPUT
    out_path = paths[3] or cfg.ROUTES_OUTPUT
    try:
        families, _ = load_families(workbook)
        drivers, dwarn = load_drivers(drivers_path)
        geocoded = pd.read_csv(geocoded_path, dtype={'code': str}, keep_default_na=False)
        routes, summary, dropped, used_min = build_routes(families, geocoded, drivers, allow_estimate)
    except (LoadError, DriverError, MissingCoordinates) as e:
        sys.exit(f'STOP: {e}')
    except routing.RoutingUnavailable as e:
        sys.exit(f'STOP: {e}. Try again later, or rerun with {ALLOW_ESTIMATE_FLAG} for straight-line estimates.')
    for d, w in dwarn:
        print(f'driver {d}: {w}')
    routes.to_csv(out_path, index=False)

    total_bags = int(summary['bags'].sum())
    print(f'drivers: {len(summary)}  stops routed: {len(routes)}  bags: {total_bags} of '
          f'{int(summary["capacity_bags"].sum())} capacity  min stops per driver: {used_min}')
    bike_families = int((routes['bikes'] > 0).sum())
    print(f'bike families routed: {bike_families} (max {cfg.MAX_BIKE_FAMILIES_PER_ROUTE} per route)')
    if (routes['time_source'] == 'estimate').any():
        print('TIMES ARE ESTIMATED (straight line), not OSRM road times')
    print(summary.to_string(index=False))
    short = summary.loc[summary['stops'] < used_min, 'driver_id'].tolist()
    if short:
        print(f'BELOW MIN STOPS ({used_min}): {", ".join(short)}')
    if dropped:
        print(f'NOT ROUTED ({len(dropped)}): ' + ', '.join(f'{c} ({r})' for c, r in dropped))
    else:
        print('every delivery family is routed')
    print(f'wrote {out_path}')


if __name__ == '__main__':
    main()
