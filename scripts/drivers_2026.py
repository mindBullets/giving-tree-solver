"""Loads the driver list (CSV or .xlsx) and keeps confirmed drivers with a capacity in bags.

Columns: driver_id, name, phone, vehicle, capacity_boxes, confirmed (header case and spaces ignored).
Blank capacity -> STANDARD_CAPACITY_BOXES. Only confirmed = yes/y/x/true drivers are kept.
"""
import re
from pathlib import Path

import pandas as pd

import config_2026 as cfg

REQUIRED = ['driver_id', 'capacity_boxes', 'confirmed']
YES = {'yes', 'y', 'x', 'true', '1'}


class DriverError(Exception):
    pass


def load_drivers(path):
    """Returns (drivers DataFrame with capacity_bags, warnings list)."""
    p = Path(path)
    df = pd.read_excel(p, dtype=object) if p.suffix.lower() in ('.xlsx', '.xls') else \
        pd.read_csv(p, dtype=object, keep_default_na=False, encoding='utf-8-sig')
    df.columns = [re.sub(r'\s+', '_', str(c).strip().lower()) for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise DriverError(f'driver list is missing column(s) {missing}; found {list(df.columns)}')
    df = df.fillna('').astype(str).apply(lambda c: c.str.strip())
    df = df[df.ne('').any(axis=1)]
    if (df['driver_id'] == '').any():
        raise DriverError('a driver row has no driver_id')
    dupes = sorted(df.loc[df['driver_id'].duplicated(), 'driver_id'].unique())
    if dupes:
        raise DriverError(f'duplicate driver ids: {dupes}')

    warnings = []
    df = df[df['confirmed'].str.lower().isin(YES)].copy()
    boxes = pd.to_numeric(df['capacity_boxes'].replace('', None), errors='coerce')
    for d in df.loc[df['capacity_boxes'] == '', 'driver_id']:
        warnings.append((d, f'blank capacity; using standard {cfg.STANDARD_CAPACITY_BOXES} boxes'))
    bad = df.loc[(df['capacity_boxes'] != '') & (boxes.isna() | (boxes <= 0)), 'driver_id'].tolist()
    if bad:
        raise DriverError(f'capacity_boxes is not a positive number for: {bad}')
    df['capacity_boxes'] = boxes.fillna(cfg.STANDARD_CAPACITY_BOXES)
    df['capacity_bags'] = (df['capacity_boxes'] * cfg.BAGS_PER_BOX).round().astype(int)
    if df.empty:
        raise DriverError('no confirmed drivers')
    return df.reset_index(drop=True), warnings
