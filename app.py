"""
MapToPoster — Streamlit Web UI

Launch with:  uv run streamlit run app.py
"""

import os
import re
from datetime import datetime
from pathlib import Path

# MUST set backend before any matplotlib or create_map_poster import,
# otherwise macOS initializes the Cocoa GUI backend which crashes
# when called from Streamlit's background thread.
import matplotlib
matplotlib.use("Agg")

from PIL import Image  # noqa: E402
Image.MAX_IMAGE_PIXELS = None  # We generate these images ourselves, safe to allow large sizes

import matplotlib.pyplot as plt  # noqa: E402
import streamlit as st  # noqa: E402

from create_map_poster import (  # noqa: E402
    create_poster,
    fetch_features,
    fetch_map_data,
    generate_output_filename,
    get_available_themes,
    get_coordinates,
    load_theme,
    POI_CATEGORIES,
    POSTERS_DIR,
)
from font_management import load_fonts  # noqa: E402

PREVIEW_DPI = 72

st.set_page_config(page_title="MapToPoster", page_icon=":world_map:", layout="wide")

# ── Sidebar ──────────────────────────────────────────────────────────────────

st.sidebar.title("MapToPoster")

# — Location —
st.sidebar.subheader("Location")
city = st.sidebar.text_input("City", value="Paris")
country = st.sidebar.text_input("Country", value="France")
with st.sidebar.expander("Override coordinates"):
    override_lat = st.text_input("Latitude", value="", placeholder="e.g. 53.5511")
    override_lon = st.text_input("Longitude", value="", placeholder="e.g. 9.9937")
    if override_lat.strip() and override_lon.strip():
        try:
            float(override_lat.strip())
            float(override_lon.strip())
            st.caption("Coordinates will override geocoding.")
        except ValueError:
            st.warning("Invalid coordinates — will use city/country geocoding.")
distance = st.sidebar.slider("Distance (m)", 4000, 20000, 18000, step=1000)

# — Style —
st.sidebar.subheader("Style")
available_themes = get_available_themes()
theme_name = st.sidebar.selectbox(
    "Theme",
    available_themes,
    index=available_themes.index("terracotta") if "terracotta" in available_themes else 0,
)
theme_data = load_theme(theme_name)

# Palette preview
palette = [
    ("BG", theme_data.get("bg", "#fff")),
    ("Roads", theme_data.get("road_primary", "#000")),
    ("Water", theme_data.get("water", "#00f")),
    ("Parks", theme_data.get("parks", "#0f0")),
    ("Text", theme_data.get("text", "#000")),
]
swatches = " ".join(
    f'<span title="{l}: {c}" style="display:inline-block;width:22px;height:22px;'
    f'background:{c};border:1px solid #888;border-radius:3px;margin-right:3px"></span>'
    for l, c in palette
)
st.sidebar.markdown(swatches, unsafe_allow_html=True)

font_family = st.sidebar.text_input(
    "Font family",
    value="",
    placeholder="e.g. Noto Sans JP",
    help="Google Fonts name. Leave blank for default Roboto.",
)

# — Dimensions —
st.sidebar.subheader("Output")
col_w, col_h = st.sidebar.columns(2)
width = col_w.number_input("Width (in)", 4.0, 20.0, 12.0, step=0.1, format="%.1f")
height = col_h.number_input("Height (in)", 4.0, 20.0, 16.0, step=0.1, format="%.1f")
col_dpi, col_fmt = st.sidebar.columns(2)
dpi = col_dpi.select_slider("DPI (use post preview)", [150, 300, 450, 600], 300)
output_format = col_fmt.selectbox("Format", ["png", "svg", "pdf"])

# — POI layers —
poi_exp = st.sidebar.expander("Points of Interest")
with poi_exp:
    poi_options = {k: v["label"] for k, v in POI_CATEGORIES.items()}
    selected_pois = st.multiselect(
        "Overlay layers",
        options=list(poi_options.keys()),
        format_func=lambda k: poi_options[k],
    )
    if selected_pois:
        pc1, pc2 = poi_exp.columns(2)
        poi_color = pc1.color_picker("Color", value="#FF6600")
        poi_size = pc2.slider("Size", 1, 30, 8)
    else:
        poi_color = "#FF6600"
        poi_size = 8

# — Heart markers —
heart_exp = st.sidebar.expander("Heart Markers")
with heart_exp:
    markers_input = st.text_area(
        "Coordinates (one per line)",
        placeholder="53.5511, 9.9937\n53.5584, 10.0090",
        help="Enter lat, lon pairs to place heart markers on the map.",
        height=100,
    )
    mc1, mc2 = heart_exp.columns(2)
    marker_color = mc1.color_picker("Heart color", value="#E03050")
    marker_size = mc2.slider("Heart size", 20, 400, 120, step=20)

    # Parse coordinates
    markers = []
    if markers_input.strip():
        for line in markers_input.strip().splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(",")
            if len(parts) == 2:
                try:
                    lat, lon = float(parts[0].strip()), float(parts[1].strip())
                    markers.append((lat, lon))
                except ValueError:
                    st.warning(f"Invalid coordinates: {line}")
    if markers:
        st.caption(f"{len(markers)} marker(s) ready")


# ── Helpers ──────────────────────────────────────────────────────────────────

def _get_fonts():
    """Load fonts based on sidebar selection."""
    if font_family.strip():
        fonts = load_fonts(font_family.strip())
        if fonts:
            return fonts
    return None  # create_poster will use its default FONTS


def _render_poster(coords, map_data, render_dpi, save_to_disk):
    """Render poster and return (fig, output_file_or_None)."""
    output_file = generate_output_filename(city, theme_name, output_format) if save_to_disk else os.devnull
    fig = create_poster(
        city=city,
        country=country,
        point=coords,
        dist=distance,
        output_file=output_file,
        output_format=output_format if save_to_disk else "png",
        width=width,
        height=height,
        theme=theme_data,
        return_figure=True,
        dpi=render_dpi,
        poi_color=poi_color,
        poi_size=poi_size,
        map_data=map_data,
        fonts=_get_fonts(),
        markers=markers if markers else None,
        marker_color=marker_color,
        marker_size=marker_size,
    )
    return fig, output_file if save_to_disk else None


# ── Main area ────────────────────────────────────────────────────────────────

tab_generate, tab_gallery = st.tabs(["Generate", "Gallery"])

# ── Generate tab ─────────────────────────────────────────────────────────────

with tab_generate:
    # Step 1 — Fetch data
    st.markdown("#### 1. Fetch Map Data")

    if "coords" in st.session_state:
        c = st.session_state["coords"]
        st.success(
            f"**{st.session_state['data_city']}, {st.session_state['data_country']}** "
            f"({c[0]:.4f}, {c[1]:.4f}) — {st.session_state['data_distance']}m",
            icon=":material/check_circle:",
        )

    fetch_btn = st.button("Fetch Map Data", help="Download streets, water, parks (cached after first call)")

    if fetch_btn:
        if not city or not country:
            st.error("Please enter both a city and country name.")
            st.stop()

        import time as _time
        compensated_dist = distance * (max(height, width) / min(height, width)) / 4

        total_steps = 4 + len(selected_pois)  # geocode + streets + water + parks + POIs
        state = {"step": 0}
        t0 = _time.monotonic()
        progress_bar = st.progress(0)

        def _tick(label):
            state["step"] += 1
            s = state["step"]
            elapsed = _time.monotonic() - t0
            progress_bar.progress(s / total_steps, text=f"Step {s}/{total_steps} — {label}  ({elapsed:.1f}s)")

        # Step 1: Geocode / override
        has_override = override_lat.strip() and override_lon.strip()
        if has_override:
            try:
                coords = (float(override_lat.strip()), float(override_lon.strip()))
                _tick(f"Coordinates: {coords[0]:.4f}, {coords[1]:.4f}")
            except ValueError:
                progress_bar.empty()
                st.error("Invalid override coordinates.")
                st.stop()
        else:
            _tick("Geocoding...")
            try:
                coords = get_coordinates(city, country)
            except Exception as e:
                progress_bar.empty()
                st.error(f"Geocoding failed: {e}")
                st.stop()

        # Step 2: Streets
        _tick("Downloading street network...")
        from create_map_poster import fetch_graph
        g = fetch_graph(coords, compensated_dist)
        if g is None:
            progress_bar.empty()
            st.error("Failed to download street network.")
            st.stop()

        # Step 3: Water
        _tick("Downloading water features...")
        water = fetch_features(
            coords, compensated_dist,
            tags={"natural": ["water", "bay", "strait"], "waterway": "riverbank"},
            name="water",
        )

        # Step 4: Parks
        _tick("Downloading parks...")
        parks = fetch_features(
            coords, compensated_dist,
            tags={"leisure": "park", "landuse": "grass"},
            name="parks",
        )

        data = {
            "graph": g, "water": water, "parks": parks,
            "compensated_dist": compensated_dist, "pois": {},
        }

        # Steps 5+: Only selected POI layers
        if selected_pois:
            pois = {}
            for layer_key in selected_pois:
                cat = POI_CATEGORIES[layer_key]
                _tick(f"POI: {cat['label']}...")
                try:
                    poi_data = fetch_features(
                        coords, compensated_dist,
                        tags=cat["tags"], name=f"poi_{layer_key}",
                    )
                    if poi_data is not None and not poi_data.empty:
                        pois[layer_key] = poi_data
                except Exception:
                    st.toast(f"Skipped {cat['label']} (timeout)")
            data["pois"] = pois

        elapsed = _time.monotonic() - t0
        progress_bar.progress(1.0, text=f"Done in {elapsed:.1f}s")
        st.session_state["coords"] = coords
        st.session_state["map_data"] = data
        st.session_state["data_city"] = city
        st.session_state["data_country"] = country
        st.session_state["data_distance"] = distance
        st.rerun()

    if "coords" not in st.session_state:
        st.info("Fetch map data first, then preview different themes instantly.")
    else:
        st.divider()

        # Step 2 — Preview & Final
        st.markdown("#### 2. Preview & Generate")

        coords = st.session_state["coords"]
        map_data = st.session_state["map_data"]

        col1, col2, _ = st.columns([1, 1, 3])
        preview_btn = col1.button("Preview", help=f"Quick render at {PREVIEW_DPI} DPI")
        final_btn = col2.button("Generate Final", type="primary", help=f"Render at {dpi} DPI and save")

        if preview_btn:
            with st.spinner("Rendering preview..."):
                try:
                    fig, _ = _render_poster(coords, map_data, PREVIEW_DPI, save_to_disk=False)
                except Exception as e:
                    st.error(f"Preview failed: {e}")
                    fig = None
            if fig:
                st.pyplot(fig)
                plt.close(fig)
                st.caption(f"Preview ({PREVIEW_DPI} DPI). Tweak settings and preview again, or click **Generate Final**.")

        if final_btn:
            with st.spinner(f"Rendering at {dpi} DPI..."):
                try:
                    fig, output_file = _render_poster(coords, map_data, dpi, save_to_disk=True)
                except Exception as e:
                    st.error(f"Generation failed: {e}")
                    fig, output_file = None, None
            if fig:
                st.pyplot(fig)
                plt.close(fig)
                if output_file and os.path.exists(output_file):
                    file_size = os.path.getsize(output_file)
                    size_label = f"{file_size / 1_000_000:.1f} MB" if file_size > 500_000 else f"{file_size / 1_000:.0f} KB"
                    mime_map = {"png": "image/png", "svg": "image/svg+xml", "pdf": "application/pdf"}
                    with open(output_file, "rb") as f:
                        file_bytes = f.read()
                    st.download_button(
                        f"Download {output_format.upper()} ({dpi} DPI, {size_label})",
                        data=file_bytes,
                        file_name=os.path.basename(output_file),
                        mime=mime_map.get(output_format, "application/octet-stream"),
                    )

# ── Gallery tab ──────────────────────────────────────────────────────────────


def _parse_poster_filename(stem, themes):
    """Parse city, theme, and timestamp from a poster filename stem."""
    m = re.match(r"^(.+?)_(\d{8}_\d{6})$", stem)
    if not m:
        return stem.replace("_", " ").title(), None, None
    name_part, ts_raw = m.group(1), m.group(2)
    try:
        ts_display = datetime.strptime(ts_raw, "%Y%m%d_%H%M%S").strftime("%b %d, %Y %H:%M")
    except ValueError:
        ts_display = ts_raw
    matched_theme = None
    for t in sorted(themes, key=len, reverse=True):
        if name_part.endswith(f"_{t}"):
            matched_theme = t
            break
    city_name = name_part[: -(len(matched_theme) + 1)].replace("_", " ").title() if matched_theme else name_part.replace("_", " ").title()
    return city_name, matched_theme, ts_display


with tab_gallery:
    posters_path = Path(POSTERS_DIR)
    if not posters_path.exists() or not any(posters_path.iterdir()):
        st.info("No posters yet. Generate one first!")
    else:
        image_files = sorted(
            [f for f in posters_path.iterdir() if f.suffix.lower() in (".png", ".jpg", ".jpeg")],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if not image_files:
            st.info("No image posters found. (SVG/PDF not shown as previews.)")
        else:
            cols = st.columns(3)
            for idx, img_path in enumerate(image_files):
                with cols[idx % 3]:
                    cn, mt, ts = _parse_poster_filename(img_path.stem, available_themes)
                    st.image(str(img_path), width="stretch")
                    parts = [f"**{cn}**"]
                    if mt:
                        parts.append(f"`{mt}`")
                    if ts:
                        parts.append(ts)
                    st.caption(" · ".join(parts))
