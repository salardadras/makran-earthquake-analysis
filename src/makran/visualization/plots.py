"""Render provisional research figures from validated analytical products."""
from io import BytesIO
from cycler import cycler
from matplotlib import rc_context
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.colors import Normalize

FIGURE_STYLE = {
    'font.family': 'DejaVu Sans',
    'font.size': 10,
    'axes.titlesize': 12,
    'axes.labelsize': 10,
    'legend.fontsize': 9,
    'lines.linewidth': 1.5,
    'lines.markersize': 4,
    'axes.axisbelow': True,
    'grid.color': '#666666',
    'grid.linewidth': 0.6,
    'axes.prop_cycle': cycler(color=['#0072B2', '#D55E00', '#009E73', '#CC79A7', '#E69F00', '#56B4E9']),
}


def render(figure: Figure) -> bytes:
    """Return a PNG without writing to a research directory."""
    FigureCanvasAgg(figure)
    output = BytesIO()
    figure.savefig(output, format='png', dpi=150, bbox_inches='tight')
    return output.getvalue()


@rc_context(FIGURE_STYLE)
def week2_figures(final: list[dict], annual: list[dict]) -> dict[str, bytes]:
    """Plot annual class counts and the operational-rectangle epicentres."""
    figure = Figure(figsize=(11, 5), layout='constrained')
    axes = figure.subplots()
    years = [row['year'] for row in annual]
    other = [row['other_earthquake_types'] for row in annual]
    other_bars = axes.bar(years, other, label='ke/fe/de')
    suspected_bars = axes.bar(years, [row['suspected_earthquakes'] for row in annual], bottom=other, label='se')
    if str(annual[-1]['is_partial_year']).lower() == 'true':
        other_bars[-1].set_hatch('///')
        suspected_bars[-1].set_hatch('///')
    axes.set(title='Annual earthquake counts in the study rectangle\nHatching indicates a partial final year', xlabel='Origin year', ylabel='Events')
    axes.legend()
    axes.grid(axis='y', alpha=.25)
    annual_png = render(figure)
    figure = Figure(figsize=(9, 6), layout='constrained')
    axes = figure.subplots()
    present = [row for row in final if row['selected_magnitude']]
    missing = [row for row in final if not row['selected_magnitude']]
    norm = Normalize(vmin=0, vmax=max(float(row['depth_km']) for row in final) or 1)
    if present:
        points = axes.scatter([float(row['longitude']) for row in present], [float(row['latitude']) for row in present],
                              c=[float(row['depth_km']) for row in present],
                              s=[8 + 2.25 * max(float(row['selected_magnitude']), 0) ** 2 for row in present],
                              cmap='viridis', norm=norm, alpha=.7, label='Reported magnitude')
        figure.colorbar(points, ax=axes, label='Reported focal depth (km)')
    if missing:
        axes.scatter([float(row['longitude']) for row in missing], [float(row['latitude']) for row in missing],
                     marker='x', s=12, c=[float(row['depth_km']) for row in missing], cmap='viridis', norm=norm,
                     label='No numeric magnitude')
    for magnitude in (2, 4, 6):
        axes.scatter([], [], s=8 + 2.25 * magnitude ** 2, color='grey', label=f'Magnitude {magnitude}')
    axes.set(xlim=(56, 66), ylim=(23, 29), xlabel='Longitude (°E)', ylabel='Latitude (°N)',
             title='Epicentres: depth colour and reported magnitude size')
    axes.legend()
    axes.grid(alpha=.25)
    return {'week2_annual.png': annual_png, 'week2_epicentres.png': render(figure)}


@rc_context(FIGURE_STYLE)
def week3_figures(summary: dict) -> dict[str, bytes]:
    """Plot W31 depth, W32 frequency-magnitude, GFT and annual diagnostics."""
    products = {}
    histogram = summary['depth_histogram']
    figure = Figure(figsize=(13, 5), layout='constrained')
    axes = figure.subplots(1, 2, sharey=True)
    for axis, column, title in ((axes[0], 'primary_count', 'Primary sample'), (axes[1], 'sensitivity_count', 'Excluding explicit DEPFIX TRUE')):
        axis.bar([row['depth_bin_start_km'] for row in histogram], [row[column] for row in histogram], width=1)
        axis.set(title=f'{title} (n={sum(row[column] for row in histogram)})', xlabel='Depth (km)', ylabel='Events per 1 km')
        axis.grid(axis='y', alpha=.2)
    products['w31_depth.png'] = render(figure)
    for name, title, x_label, y_label, data_key, x_key, y_key in (
        ('w32_fmd.png', 'Cumulative frequency–magnitude distribution', 'Magnitude (mb)', 'Cumulative events', 'fmd', 'magnitude', 'cumulative_count'),
        ('w32_gft.png', 'Goodness of fit by candidate Mc', 'Candidate Mc (mb)', 'Goodness of fit (%)', 'gft', 'Mc', 'GFT_percent')):
        figure = Figure(figsize=(9, 5), layout='constrained')
        axis = figure.subplots()
        for key, label in (('primary', 'P'), ('excluding_se', 'P−SE')):
            rows = summary[key][data_key]
            if rows:
                axis.plot([row[x_key] for row in rows], [row[y_key] for row in rows], marker='.', label=label)
        if data_key == 'fmd':
            axis.set_yscale('log')
            for key, style, label in (('gft90', '--', 'P GFT 90% Mc'), ('gft95', ':', 'P GFT 95% Mc')):
                candidate = (summary['primary'].get('candidates') or {}).get(key)
                if candidate is not None:
                    axis.axvline(candidate, linestyle=style, color='grey', label=f'{label} = {candidate:g}')
        else:
            axis.axhline(90, linestyle='--', color='grey', label='90%')
            axis.axhline(95, linestyle=':', color='black', label='95%')
        axis.set(title=title, xlabel=x_label, ylabel=y_label)
        axis.grid(alpha=.25)
        if axis.get_legend_handles_labels()[0]:
            axis.legend()
        products[name] = render(figure)
    annual = summary['annual_primary']
    figure = Figure(figsize=(10, 5), layout='constrained')
    axis = figure.subplots()
    axis.bar([row['year'] for row in annual], [row['n_events'] for row in annual])
    axis.set(title='Annual selected ISC mb events', xlabel='Origin year', ylabel='Events')
    axis.grid(axis='y', alpha=.25)
    products['w32_annual.png'] = render(figure)
    figure = Figure(figsize=(10, 5), layout='constrained')
    axis = figure.subplots()
    for field, label in (('minimum_magnitude', 'Minimum'), ('median_magnitude', 'Median'), ('maximum_magnitude', 'Maximum')):
        axis.plot([row['year'] for row in annual], [row[field] for row in annual], label=label)
    axis.set(title='Annual magnitude range and median', xlabel='Origin year', ylabel='Magnitude (mb)')
    axis.legend()
    axis.grid(alpha=.25)
    products['w32_magnitude_time.png'] = render(figure)
    return products


@rc_context(FIGURE_STYLE)
def w33_figure(tables: dict) -> bytes:
    """Plot annual counts, medians, transition fractions and magnitude tails."""
    annual = tables['w33_annual_comparison.csv']
    figure = Figure(figsize=(13, 9), layout='constrained')
    (left, right), (transition, tails) = figure.subplots(2, 2)
    primary = [row for row in annual if row['sample'] == 'P']
    years = [int(row['year']) for row in primary]
    nonse = [row['n'] - row['se'] for row in primary]
    left.bar(years, nonse, label='Non-se')
    left.bar(years, [row['se'] for row in primary], bottom=nonse, label='se')
    left.set(title='P annual selected events', xlabel='Origin year', ylabel='Events')
    left.legend()
    for sample in ('P', 'P-SE'):
        rows = [row for row in annual if row['sample'] == sample]
        right.plot([int(row['year']) for row in rows],
                   [float(row['median_mb']) if row['median_mb'] != '' else float('nan') for row in rows], label=sample)
    right.set(title='Annual median selected magnitude\nSparse annual samples require caution', xlabel='Origin year', ylabel='Magnitude (mb)')
    right.legend()
    periods = {row['period']: row for row in tables['w33_period_comparison.csv'] if row['sample'] == 'P'}
    labels, fractions, counts = [], [], []
    for label, key in (('Version A pre', 'pre_24m'), ('Version A post', 'post_24m'),
                       ('P pre', 'pre_24m'), ('P post', 'post_24m')):
        row = periods[key]
        total = row['catalog_n'] if label.startswith('Version A') else row['n']
        suspected = row['catalog_se'] if label.startswith('Version A') else row['se']
        labels.append(label)
        fractions.append(100 * suspected / total if total else 0)
        counts.append(f'{suspected}/{total}' if total else 'no events')
    transition.barh(labels, fractions)
    transition.invert_yaxis()
    transition.set(title='Suspected events across October 2019', xlabel='Suspected events (%)', xlim=(0, 115))
    for index, (fraction, count) in enumerate(zip(fractions, counts)):
        transition.text(fraction + 1, index, count, va='center', fontsize=8)
    full = next(row for row in tables['w33_temporal_summary.csv'] if row['interval'] == 'full' and row['sample'] == 'P')
    cutoffs = ('ge4_6', 'ge4_7', 'ge5_0')
    selected = [full[key] for key in cutoffs]
    unselected = [full['unselected_' + key] for key in cutoffs]
    tails.barh(('≥ 4.6', '≥ 4.7', '≥ 5.0'), selected, label='Selected ISC mb')
    tails.barh(('≥ 4.6', '≥ 4.7', '≥ 5.0'), unselected, left=selected, label='Available, not selected')
    tails.invert_yaxis()
    tails.set(title='Available ISC mb: nested thresholds', xlabel='Events', ylabel='Magnitude threshold (mb)')
    tails.legend()
    for axis in (left, right, transition, tails):
        axis.grid(axis='y', alpha=.25)
    return render(figure)
