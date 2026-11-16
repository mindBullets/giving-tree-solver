"""Giving Tree routes: a web page on this computer, so the season runs without typing commands.

Start it with "Giving Tree Routes.bat" (double-click) or:  uv run streamlit run scripts/app_2026.py
It opens in the browser at http://localhost:8501 and only this computer can reach it
(.streamlit/config.toml: address localhost, no usage stats sent). Files stay in data/.

Three tabs:
  Make routes      pick the family workbook and cars list, run geocode -> solve -> output,
                   see the summary, download the packets, view the check map
  Route pictures   each route's printed picture with its heading line
  Address problems families the geocoder couldn't place well, and how to fix them

Streamlit reruns this whole script on every click; anything that must survive a click is kept
in st.session_state.
"""
import os
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
# data/ paths in config are relative to solver/. Tests point this at a folder of fake data instead.
os.chdir(os.environ.get('GIVING_TREE_WORKDIR', ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))

import config_2026 as cfg                        # noqa: E402
from run_2026 import CARS_INPUT, STEP_TITLES, Paths, run_steps   # noqa: E402

DATA = Path('data')
FAKE_CARS = 'fixtures/cars-2026-fake.csv'
OUTPUTS = {Path(cfg.OUTPUT_WORKBOOK).name}


def choices(patterns, keep=lambda p: True):
    files = sorted({p for pat in patterns for p in DATA.glob(pat)} if DATA.is_dir() else [])
    return [str(p).replace('\\', '/') for p in files
            if not p.name.startswith('~$') and p.name not in OUTPUTS and keep(p)]


def pick(label, options, default, help_text):
    index = options.index(default) if default in options else 0
    return st.selectbox(label, options, index=index, help=help_text) if options else None


def modified(path):
    p = Path(path)
    return datetime.fromtimestamp(p.stat().st_mtime).strftime('%b %d, %I:%M %p') if p.exists() else None


def summary_table(packets):
    """Summary tab of the packets workbook without the note row. The Google Maps columns hold the
    link addresses (the workbook cells show 'Open route' and keep the address as a hyperlink)."""
    s = pd.read_excel(packets, sheet_name='Summary')
    links = [c for c in s.columns if str(c).startswith('Google Maps')]
    ws = load_workbook(packets, read_only=False)['Summary']
    for c in links:
        col = list(s.columns).index(c) + 1
        s[c] = [(ws.cell(row=r + 2, column=col).hyperlink.target if ws.cell(row=r + 2, column=col).hyperlink else '')
                for r in range(len(s))]
    s = s[pd.to_numeric(s['Stops'], errors='coerce').notna()]
    s = s[['Route'] + links + [c for c in s.columns if c != 'Route' and c not in links]]   # links next to the route
    return s.astype(object).where(s.notna(), '')     # blank Driver/Phone (written in on the night), not 'None'


def link_columns(table):
    """Shows Google Maps columns as clickable 'Open route' links (open in a new tab)."""
    return {c: st.column_config.LinkColumn(c, display_text='Open route')
            for c in table.columns if str(c).startswith('Google Maps')}


st.set_page_config(page_title='Giving Tree Routes', page_icon='🎄', layout='wide')
st.title('Giving Tree Routes')
paths = Paths()
make_tab, pictures_tab, problems_tab = st.tabs(['Make routes', 'Route pictures', 'Address problems'])

# ---- Make routes ----
with make_tab:
    workbooks = choices(['*.xlsx'])
    cars_lists = choices(['*.csv', '*.xlsx'], keep=lambda p: 'car' in p.name.lower() or 'driver' in p.name.lower())
    cars_lists.append(FAKE_CARS)
    left, right = st.columns(2)
    with left:
        workbook = pick('Family workbook', workbooks, cfg.LOADER_INPUT,
                        'The tabular workbook with Families and Kids sheets, in data/.')
    with right:
        cars = pick('Cars list', cars_lists, CARS_INPUT,
                    'One row per car: driver_id (R-01...), name, phone, vehicle, capacity_bags, confirmed. '
                    'Blank capacity = 20 bags.')
        if cars == FAKE_CARS:
            st.caption('Fake cars list (11 cars) for trying things out.')
    with st.expander('Advanced'):
        allow_estimate = st.checkbox(
            'If the road-time server is down, use straight-line estimates instead of stopping',
            help='Routes made this way are labeled ESTIMATED in the packets and on the map.')

    if not workbook:
        st.warning('No workbook found in data/. Put the family workbook there first.')
    elif st.button('Make routes', type='primary'):
        paths.workbook, paths.cars = workbook, cars
        results = []
        with st.status('Making routes...', expanded=True) as status:
            for r in run_steps(paths, allow_estimate):
                results.append(r)
                st.write(('✅ ' if r.ok else '❌ ') + STEP_TITLES[r.step])
            ok = all(r.ok for r in results)
            status.update(label='Routes ready' if ok else 'Stopped: see the problem below',
                          state='complete' if ok else 'error', expanded=not ok)
        st.session_state['results'] = results

    for r in st.session_state.get('results', []):
        if not r.ok:
            st.error(f'**{STEP_TITLES[r.step]}** stopped:\n\n{r.problem}')
        with st.expander(f'{STEP_TITLES[r.step]}: details', expanded=not r.ok):
            st.code(r.printed or '(nothing printed)', language=None)

    if Path(paths.packets).exists():
        st.subheader('Routes')
        st.caption(f'Last made {modified(paths.packets)}')
        table = summary_table(paths.packets)
        st.dataframe(table, hide_index=True, use_container_width=True, column_config=link_columns(table))
        st.download_button('Download packets (Excel)', Path(paths.packets).read_bytes(),
                           file_name=Path(paths.packets).name, type='primary')
        if Path(paths.map).exists():
            st.subheader('Check map')
            components.html(Path(paths.map).read_text(encoding='utf-8'), height=650)

# ---- Route pictures ----
with pictures_tab:
    pictures = sorted(Path(paths.pictures).glob('*.png')) if Path(paths.pictures).is_dir() else []
    if not pictures:
        st.info('No route pictures yet. Make routes first.')
    else:
        st.caption(f'Made {modified(pictures[0])}. Same pictures as in the printed packets.')
        heading, maps = {}, {}
        if Path(paths.packets).exists():
            s = summary_table(paths.packets)
            link_cols = [c for c in s.columns if str(c).startswith('Google Maps')]
            for _, r in s.iterrows():
                heading[str(r['Route'])] = (f'{int(r["Stops"])} stops · {int(r["Bags"])} bags · '
                                            f'about {int(r["Route minutes (est.)"])} min')
                maps[str(r['Route'])] = [r[c] for c in link_cols if r[c]]
        cols = st.columns(3)
        for i, png in enumerate(pictures):
            with cols[i % 3]:
                st.markdown(f'**Route {png.stem}**  \n{heading.get(png.stem, "")}')
                links = maps.get(png.stem, [])
                if links:
                    st.markdown(' · '.join(f'[Open in Google Maps{f" (part {k})" if len(links) > 1 else ""}]({url})'
                                           for k, url in enumerate(links, start=1)))
                st.image(str(png), use_container_width=True)

# ---- Address problems ----
with problems_tab:
    geocoded = Path(paths.geocoded)
    if not geocoded.exists():
        st.info('No address check yet. Make routes first.')
    else:
        g = pd.read_csv(geocoded, dtype={'code': str}, keep_default_na=False)
        review = g[g['needs_review'].astype(str).str.lower() == 'true']
        deliveries = g[g['status'] != 'pick_up']
        st.caption(f'Checked {modified(geocoded)}: {len(deliveries)} deliveries, '
                   f'{(g["status"] == "pick_up").sum()} pickups.')
        if review.empty:
            st.success('Every delivery family has a location.')
        else:
            st.warning(f'{len(review)} families need a look before routes can be trusted.')
            st.dataframe(review[['code', 'status', 'review_reason', 'miles_from_depot']].rename(columns={
                'code': 'Code', 'status': 'Status', 'review_reason': 'Why', 'miles_from_depot': 'Miles from church'}),
                hide_index=True, use_container_width=True)
        with st.expander('How to fix an address'):
            st.markdown(
                f'1. Check the address in the family workbook first; fix typos there and make routes again.\n'
                f'2. If it is right but still not found: look it up in Google Maps, right-click the house, '
                f'copy the numbers (latitude, longitude).\n'
                f'3. Open `{paths.geocoded}`, find the code, type the numbers in **lat** and **long**, '
                f'and set **status** to `manual`.\n'
                f'4. Make routes again. Hand fixes are kept as long as the address in the workbook doesn\'t change.')
