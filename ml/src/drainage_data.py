"""
Drainage dataset - Bengaluru storm-water drain (SWD) network.

Builds a SEGMENT-LEVEL drainage dataset and turns it into per-cell features for the flood model.

  data/drainage/drain_segments.csv   one row per ~250 m stretch of drain (the drainage dataset)
  data/drainage/cell_drainage.csv    the network aggregated to the ~1 km grid cells (model features)

Network (3 levels, like BBMP's SWD hierarchy):
  * primary   - rajakaluves along the city's valleys (K&C, Hebbal, Vrishabhavathi, Madiwala,
                Bellandur-Varthur, Yelahanka-Jakkur, Hennur-Nagawara ...). Alignments are traced
                approximately from BBMP valley maps (~300-500 m accuracy).
  * secondary - branch drains that collect a ward's runoff and join a primary drain
  * tertiary  - roadside / minor drains feeding the secondaries
  Secondary and tertiary drains are SIMULATED (BBMP has not published them openly at this detail).

Each segment carries hydraulic attributes: width, depth, lining, Manning's n, bed slope,
silt level, years since desilting, encroachment, culverts/choke points, and its carrying
capacity from Manning's equation:  Q = (1/n) * A * R^(2/3) * S^(1/2).

Real data:
  * python src/fetch_drainage_osm.py  downloads real drains/canals/streams from OpenStreetMap
    (needs internet) into data/raw/osm_drainage.csv. If that file (or data/raw/drain_segments.csv
    in this file's format) exists, build_dataset.py uses it instead of the simulated network.
"""
import os

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRAIN_DIR = os.path.join(ROOT, "data", "drainage")
RAW = os.path.join(ROOT, "data", "raw")
LAT0, LON0 = 12.9716, 77.5946
KX, KY = 111.32 * np.cos(np.radians(LAT0)), 110.57          # km per degree lon / lat
SEG_KM = 0.25                                                # segment length of the dataset
CELL_AREA_KM2 = 1.0                                          # grid cells are ~1 km x 1 km

# ---------------------------------------------------------------------------------------------
# Primary storm-water drains (rajakaluves). (lat, lon) vertices, upstream -> downstream.
# Approximate alignments from BBMP valley maps + the backend's SWD layer.
# ---------------------------------------------------------------------------------------------
PRIMARY_DRAINS = {
    "SWD-KC-01 Koramangala-Challaghatta valley": [(12.982, 77.620), (12.960, 77.625), (12.935, 77.620),
                                                    (12.922, 77.642), (12.935, 77.665), (12.940, 77.705),
                                                    (12.945, 77.745), (12.950, 77.775)],
    "SWD-KC-02 Madiwala - Silk Board link":       [(12.877, 77.610), (12.885, 77.600), (12.908, 77.617),
                                                    (12.917, 77.623), (12.922, 77.642)],
    "SWD-KC-03 Ulsoor - Ejipura branch":          [(12.982, 77.620), (12.965, 77.615), (12.950, 77.610),
                                                    (12.942, 77.630), (12.935, 77.640)],
    "SWD-KC-04 Agara - Kaikondrahalli feeder":    [(12.885, 77.680), (12.912, 77.678), (12.926, 77.676),
                                                    (12.935, 77.665)],
    "SWD-HB-01 Hebbal valley":                     [(13.010, 77.575), (13.045, 77.590), (13.040, 77.612),
                                                    (13.056, 77.625), (13.070, 77.640), (13.080, 77.680)],
    "SWD-HB-02 Yelahanka - Jakkur":                [(13.095, 77.590), (13.085, 77.597), (13.075, 77.605),
                                                    (13.056, 77.625)],
    "SWD-HB-03 Nagawara - Hennur - KR Puram":      [(13.040, 77.612), (13.035, 77.640), (13.030, 77.660),
                                                    (13.020, 77.680), (13.000, 77.700), (12.985, 77.720)],
    "SWD-VR-01 Vrishabhavathi valley":             [(12.995, 77.555), (12.975, 77.562), (12.965, 77.540),
                                                    (12.945, 77.525), (12.940, 77.515), (12.915, 77.490),
                                                    (12.890, 77.470)],
    "SWD-VR-02 Peenya - Rajajinagar branch":       [(13.035, 77.520), (13.010, 77.535), (12.990, 77.550),
                                                    (12.975, 77.562)],
    "SWD-ML-01 Mahadevapura inter-lake drain":     [(12.990, 77.695), (12.978, 77.695), (12.955, 77.685),
                                                    (12.926, 77.676)],
    "SWD-ML-02 Varthur - Kadugodi":                [(12.998, 77.760), (12.975, 77.752), (12.945, 77.745)],
    "SWD-HU-01 Hulimavu - Bommanahalli":           [(12.860, 77.600), (12.877, 77.610), (12.900, 77.630),
                                                    (12.910, 77.645), (12.922, 77.642)],
}

TYPE_PARAMS = {   # typical cross-sections (BBMP SWD design ranges)
    "primary":   dict(width=(8.0, 20.0), depth=(2.0, 3.5), lined_p=0.75, slope=(0.0008, 0.002)),
    "secondary": dict(width=(2.5, 6.0),  depth=(1.2, 2.2), lined_p=0.55, slope=(0.0015, 0.004)),
    "tertiary":  dict(width=(0.6, 1.5),  depth=(0.5, 1.0), lined_p=0.40, slope=(0.003, 0.008)),
}


def to_xy(lat, lon):
    return (np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY


def to_latlon(x, y):
    return np.asarray(y) / KY + LAT0, np.asarray(x) / KX + LON0


def _split(xs, ys, step=SEG_KM):
    """Densify a polyline into ~step-km pieces. Returns arrays of start/end x,y."""
    sx, sy, ex, ey = [], [], [], []
    for i in range(len(xs) - 1):
        L = np.hypot(xs[i + 1] - xs[i], ys[i + 1] - ys[i])
        n = max(1, int(np.ceil(L / step)))
        t = np.linspace(0, 1, n + 1)
        px, py = xs[i] + t * (xs[i + 1] - xs[i]), ys[i] + t * (ys[i + 1] - ys[i])
        sx += list(px[:-1]); sy += list(py[:-1]); ex += list(px[1:]); ey += list(py[1:])
    return np.array(sx), np.array(sy), np.array(ex), np.array(ey)


def manning_capacity(width, depth, silt_frac, slope, n):
    """Full-flow capacity (m3/s) of a rectangular open drain whose depth is reduced by silt."""
    d = depth * (1 - silt_frac)
    area, perim = width * d, width + 2 * d
    return (1 / n) * area * (area / perim) ** (2 / 3) * np.sqrt(slope)


def _attributes(df, rng, core_r_km=8.0):
    """Physical / condition attributes for each segment (simulated where no public record exists)."""
    n = len(df)
    r = np.hypot(df.mx, df.my)
    width, depth, lined, slope = np.zeros(n), np.zeros(n), np.zeros(n, bool), np.zeros(n)
    for t, p in TYPE_PARAMS.items():
        m = (df.drain_type == t).values
        # one cross-section per drain, small variation per segment
        ids = df.loc[m, "drain_id"].values
        uid, inv = np.unique(ids, return_inverse=True)
        w = rng.uniform(*p["width"], len(uid))[inv] * rng.uniform(0.9, 1.1, m.sum())
        d = rng.uniform(*p["depth"], len(uid))[inv] * rng.uniform(0.92, 1.08, m.sum())
        width[m], depth[m] = w, d
        lined[m] = rng.random(m.sum()) < p["lined_p"] + np.where(r[m] < core_r_km, 0.15, -0.15)
        slope[m] = rng.uniform(*p["slope"], m.sum())
    manning_n = np.where(lined, 0.017, 0.030) + rng.normal(0, 0.002, n).clip(-0.004, 0.004)
    # older core drains are desilted more regularly; outer (110 villages) ones less so
    years_since_desilt = np.clip(rng.gamma(2.0, np.where(r < core_r_km, 0.7, 1.4)), 0, 8).round(1)
    silt = np.clip(0.08 + 0.07 * years_since_desilt + rng.normal(0, 0.06, n)
                   + np.where(lined, -0.05, 0.05), 0.0, 0.75)
    encroached = rng.random(n) < np.clip(0.06 + 0.012 * r + np.where(df.drain_type == "primary", 0.06, 0), 0, 0.5)
    width = np.where(encroached, width * rng.uniform(0.55, 0.8, n), width)   # encroachment narrows the drain
    culverts = rng.poisson(np.where(df.drain_type == "primary", 0.35, np.where(df.drain_type == "secondary", 0.2, 0.08)))
    # undersized culverts / choke points: a culvert with < 60% of drain capacity
    choke = (culverts > 0) & (rng.random(n) < 0.35 + 0.25 * encroached)
    cap = manning_capacity(width, depth, silt, slope, manning_n)
    cap_clean = manning_capacity(width, depth, 0.0, slope, manning_n)
    df = df.assign(width_m=width.round(2), depth_m=depth.round(2), lined=lined.astype(int),
                   manning_n=manning_n.round(4), bed_slope=slope.round(5), silt_fraction=silt.round(3),
                   years_since_desilting=years_since_desilt, encroached=encroached.astype(int),
                   culverts=culverts, choke_point=choke.astype(int),
                   capacity_m3s=np.where(choke, cap * 0.6, cap).round(3),
                   design_capacity_m3s=cap_clean.round(3))
    return df


def _segments_from_lines(lines, dtype):
    """lines: dict drain_id -> (xs, ys). Returns segment DataFrame (no attributes)."""
    rows = []
    for did, (xs, ys) in lines.items():
        sx, sy, ex, ey = _split(np.asarray(xs), np.asarray(ys))
        rows.append(pd.DataFrame({"drain_id": did, "drain_type": dtype, "seq": np.arange(len(sx)),
                                  "sx": sx, "sy": sy, "ex": ex, "ey": ey}))
    return pd.concat(rows, ignore_index=True)


def simulate_network(rng, extent=(17.0, 16.5)):
    """Primary drains from PRIMARY_DRAINS; secondary and tertiary drains simulated as a tree."""
    prim = {k: to_xy([p[0] for p in v], [p[1] for p in v]) for k, v in PRIMARY_DRAINS.items()}
    P = _segments_from_lines(prim, "primary")
    ptree = cKDTree(np.c_[(P.sx + P.ex) / 2, (P.sy + P.ey) / 2])

    def inside(x, y):
        return (x / extent[0]) ** 2 + (y / extent[1]) ** 2 <= 1.0

    # secondary drains: start at random points, run (with a bend) to the nearest primary drain.
    # The older core has a denser network than the newly added peri-urban areas.
    sec = {}
    k = 0
    while len(sec) < 260:
        x, y = rng.uniform(-extent[0], extent[0]), rng.uniform(-extent[1], extent[1])
        if not inside(x, y) or rng.random() > (0.95 if np.hypot(x, y) < 8 else 0.45):
            continue
        _, j = ptree.query([x, y])
        tx, ty = (P.sx[j] + P.ex[j]) / 2, (P.sy[j] + P.ey[j]) / 2
        L = np.hypot(tx - x, ty - y)
        if L > 4.5:     # too far from any primary: drains to a local lake / ends (shorter stub)
            tx, ty = x + (tx - x) * 1.8 / L, y + (ty - y) * 1.8 / L
        mx, my = (x + tx) / 2 + rng.normal(0, 0.25), (y + ty) / 2 + rng.normal(0, 0.25)
        sec[f"SWD-S{k:03d}"] = ([x, mx, tx], [y, my, ty]); k += 1
    S = _segments_from_lines(sec, "secondary")
    stree = cKDTree(np.c_[(S.sx + S.ex) / 2, (S.sy + S.ey) / 2])

    # tertiary drains: short feeders (0.3-1.2 km) into the nearest secondary drain
    ter = {}
    k = 0
    while len(ter) < 1100:
        x, y = rng.uniform(-extent[0], extent[0]), rng.uniform(-extent[1], extent[1])
        if not inside(x, y) or rng.random() > (0.9 if np.hypot(x, y) < 8 else 0.4):
            continue
        d, j = stree.query([x, y])
        tx, ty = (S.sx[j] + S.ex[j]) / 2, (S.sy[j] + S.ey[j]) / 2
        L = max(d, 1e-6)
        if L > 1.2:
            tx, ty = x + (tx - x) * 1.0 / L, y + (ty - y) * 1.0 / L
        ter[f"SWD-T{k:04d}"] = ([x, tx], [y, ty]); k += 1
    T = _segments_from_lines(ter, "tertiary")

    seg = pd.concat([P, S, T], ignore_index=True)
    seg["mx"], seg["my"] = (seg.sx + seg.ex) / 2, (seg.sy + seg.ey) / 2
    seg = seg[inside(seg.mx, seg.my)].reset_index(drop=True)
    seg = _attributes(seg, rng)
    seg["source"] = np.where(seg.drain_type == "primary", "BBMP valley map (approx. alignment)", "simulated")
    return _finish(seg)


def _finish(seg):
    seg["length_km"] = np.hypot(seg.ex - seg.sx, seg.ey - seg.sy).round(4)
    seg = seg[seg.length_km > 0.005].reset_index(drop=True)
    slat, slon = to_latlon(seg.sx, seg.sy)
    elat, elon = to_latlon(seg.ex, seg.ey)
    seg["segment_id"] = [f"{d.split()[0]}-{s:03d}" for d, s in zip(seg.drain_id, seg.seq)]
    seg = seg.assign(start_lat=slat.round(5), start_lon=slon.round(5), end_lat=elat.round(5), end_lon=elon.round(5))
    cols = ["segment_id", "drain_id", "drain_type", "seq", "start_lat", "start_lon", "end_lat", "end_lon",
            "length_km", "width_m", "depth_m", "lined", "manning_n", "bed_slope", "silt_fraction",
            "years_since_desilting", "encroached", "culverts", "choke_point", "capacity_m3s",
            "design_capacity_m3s", "source"]
    return seg[cols]


def load_real_network(rng):
    """Use real drainage files from data/raw/ if present (None otherwise).

    data/raw/drain_segments.csv - same columns as data/drainage/drain_segments.csv (e.g. from BBMP)
    data/raw/osm_drainage.csv   - output of fetch_drainage_osm.py (way_id, waterway, name, seq, lat, lon)
    Missing hydraulic attributes are filled with typical values for the drain type.
    """
    f = os.path.join(RAW, "drain_segments.csv")
    if os.path.exists(f):
        return pd.read_csv(f), "data/raw/drain_segments.csv"
    f = os.path.join(RAW, "osm_drainage.csv")
    if not os.path.exists(f):
        return None, None
    osm = pd.read_csv(f).sort_values(["way_id", "seq"])
    type_map = {"canal": "primary", "river": "primary", "stream": "secondary", "drain": "secondary",
                "ditch": "tertiary"}
    lines, types = {}, {}
    for wid, g in osm.groupby("way_id"):
        if len(g) < 2:
            continue
        x, y = to_xy(g.lat.values, g.lon.values)
        did = f"OSM-{wid}"
        lines[did] = (x, y)
        types[did] = type_map.get(str(g.waterway.iloc[0]), "tertiary")
    segs = []
    for t in ("primary", "secondary", "tertiary"):
        sub = {k: v for k, v in lines.items() if types[k] == t}
        if sub:
            segs.append(_segments_from_lines(sub, t))
    seg = pd.concat(segs, ignore_index=True)
    seg["mx"], seg["my"] = (seg.sx + seg.ex) / 2, (seg.sy + seg.ey) / 2
    seg = _attributes(seg, rng)        # geometry is real; condition attributes are still estimated
    seg["source"] = "OpenStreetMap (geometry) + estimated condition"
    return _finish(seg), "data/raw/osm_drainage.csv"


# ---------------------------------------------------------------------------------------------
# Network -> grid-cell features
# ---------------------------------------------------------------------------------------------
def _upstream_load(seg):
    """For every primary segment: upstream catchment (km2) draining into it vs its capacity.

    Each secondary drain is assumed to serve ~0.8 km2 per km of length; its flow joins the primary
    at the nearest primary segment and then travels downstream (increasing seq)."""
    seg = seg.copy()
    seg["load_index"] = 0.0
    prim = seg[seg.drain_type == "primary"]
    if prim.empty:
        return seg
    px, py = to_xy((prim.start_lat + prim.end_lat) / 2, (prim.start_lon + prim.end_lon) / 2)
    tree = cKDTree(np.c_[px, py])
    sec = seg[seg.drain_type == "secondary"].groupby("drain_id").agg(
        L=("length_km", "sum"), lat=("end_lat", "last"), lon=("end_lon", "last"))
    sx, sy = to_xy(sec.lat, sec.lon)
    d, j = tree.query(np.c_[sx, sy])
    inflow = pd.Series(0.0, index=prim.index)
    for dist, jj, L in zip(d, j, sec.L):
        if dist < 1.5:
            inflow.iloc[jj] += 0.8 * L
    for did, g in prim.groupby("drain_id"):
        g = g.sort_values("seq")
        catch = (inflow[g.index].cumsum() + 1.0 + 0.6 * g.length_km.cumsum())       # km2 upstream
        # design runoff 25 mm/hr over that catchment -> m3/s ; load = demand / capacity
        demand = catch * 1e6 * 0.025 / 3600 * 0.7
        seg.loc[g.index, "load_index"] = (demand / g.capacity_m3s.clip(lower=1.0)).values
    return seg


def aggregate_to_grid(grid, seg):
    """Per-cell drainage features from the segment dataset."""
    seg = _upstream_load(seg)
    gx, gy = to_xy(grid.lat.values, grid.lon.values)
    mx, my = to_xy((seg.start_lat + seg.end_lat) / 2, (seg.start_lon + seg.end_lon) / 2)
    dcell, cell = cKDTree(np.c_[gx, gy]).query(np.c_[mx, my])
    seg = seg.assign(cell=cell)[dcell <= 0.8].reset_index(drop=True)     # drop drains outside the grid
    n = len(grid)
    out = pd.DataFrame({"cell_id": grid.cell_id.values})

    def per_cell(values, how="sum", mask=None, weights=None, fill=0.0):
        s = seg if mask is None else seg[mask]
        v = s[values] if isinstance(values, str) else values[mask] if mask is not None else values
        if how == "sum":
            r = pd.Series(np.asarray(v), index=s.index).groupby(s.cell).sum()
        elif how == "wmean":
            w = s[weights]
            r = (pd.Series(np.asarray(v) * w.values, index=s.index).groupby(s.cell).sum()
                 / w.groupby(s.cell).sum())
        elif how == "max":
            r = pd.Series(np.asarray(v), index=s.index).groupby(s.cell).max()
        return r.reindex(range(n)).fillna(fill).values

    for t in ("primary", "secondary", "tertiary"):
        out[f"drain_len_{t}_km"] = per_cell("length_km", mask=(seg.drain_type == t).values).round(3)
    total = out[[f"drain_len_{t}_km" for t in ("primary", "secondary", "tertiary")]].sum(axis=1)
    out["drain_density_km_per_km2"] = (total / CELL_AREA_KM2).round(3)

    # local carrying capacity: each distinct drain through the cell counts once (its median capacity);
    # primaries carry upstream water, so only ~30% of their capacity is free for local runoff
    dc = seg.groupby(["cell", "drain_id", "drain_type"]).capacity_m3s.median().reset_index()
    dc["free"] = np.where(dc.drain_type == "primary", 0.3, 1.0) * dc.capacity_m3s
    cap = dc.groupby("cell").free.sum().reindex(range(n)).fillna(0).values
    # m3/s over 1 km2 -> mm/hr ; plus a small base for road surface / soak-away drainage
    out["drain_capacity_mm_hr"] = np.clip(6 + cap * 3600 / (CELL_AREA_KM2 * 1e6) * 1000 * 0.55, 6, 75).round(1)
    out["drain_silt_index"] = per_cell("silt_fraction", "wmean", weights="length_km", fill=0.5).round(3)
    out["drain_lined_frac"] = per_cell("lined", "wmean", weights="length_km", fill=0.0).round(3)
    out["drain_encroached_frac"] = per_cell("encroached", "wmean", weights="length_km", fill=0.0).round(3)
    out["years_since_desilting"] = per_cell("years_since_desilting", "wmean", weights="length_km", fill=4.0).round(2)
    out["culvert_choke_points"] = per_cell("choke_point").astype(int)
    out["primary_load_index"] = per_cell("load_index", "max", mask=(seg.drain_type == "primary").values).clip(0, 10).round(3)

    # distances (km) from cell centre to the nearest drain of each kind
    for name, m in [("dist_primary_drain_km", seg.drain_type == "primary"), ("dist_any_drain_km", None)]:
        s = seg if m is None else seg[m.values]
        sxm, sym = to_xy((s.start_lat + s.end_lat) / 2, (s.start_lon + s.end_lon) / 2)
        d, _ = cKDTree(np.c_[sxm, sym]).query(np.c_[gx, gy])
        out[name] = d.round(3)
    return out


def build(grid, rng, save=True):
    """Build (or load real) drainage network, save it, and return per-cell features."""
    seg, src = load_real_network(rng)
    if seg is None:
        seg, src = simulate_network(rng), "simulated network + approximate real primary drains"
    feats = aggregate_to_grid(grid, seg)
    if save:
        os.makedirs(DRAIN_DIR, exist_ok=True)
        seg.to_csv(os.path.join(DRAIN_DIR, "drain_segments.csv"), index=False)
        feats.to_csv(os.path.join(DRAIN_DIR, "cell_drainage.csv"), index=False)
    print(f"drainage: {len(seg)} segments, {seg.drain_id.nunique()} drains, "
          f"{seg.length_km.sum():.0f} km  ({src})")
    return seg, feats
