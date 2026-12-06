"""Design system tokens shared by every page: typography for charts.

Page text (titles, headings, body, widgets) is styled in .streamlit/config.toml. Charts are
drawn by Vega-Lite (Altair) and Plotly, which don't read that file, so the same choices are
applied to them here. enable() is called once in app.py, before any page runs.
"""
import altair as alt

# Same stack as config.toml: the brand face first, then system fonts while it loads.
FONT = "PP Mori, system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"

# Chart text sizes in px. Charts are dense, so they sit one step below body text (16px)
# but never under 11px, the floor for legible tick labels.
CHART_TITLE = 16      # SemiBold: names the chart
CHART_LABEL = 13      # Regular: axis titles, legend titles, annotations
CHART_TICK = 12       # Regular: tick labels, legend entries, data labels
INK = "#262730"       # primary text (Streamlit's default text color)
INK_MUTED = "#555867" # axis titles and secondary text


def altair_theme():
    return {
        "config": {
            "font": FONT,
            "title": {"font": FONT, "fontSize": CHART_TITLE, "fontWeight": 600, "color": INK,
                      "subtitleFont": FONT, "subtitleFontSize": CHART_LABEL,
                      "subtitleColor": INK_MUTED, "anchor": "start"},
            "axis": {"labelFont": FONT, "labelFontSize": CHART_TICK, "labelColor": INK_MUTED,
                     "titleFont": FONT, "titleFontSize": CHART_LABEL, "titleFontWeight": 400,
                     "titleColor": INK_MUTED},
            "legend": {"labelFont": FONT, "labelFontSize": CHART_TICK, "labelColor": INK,
                       "titleFont": FONT, "titleFontSize": CHART_LABEL, "titleFontWeight": 600,
                       "titleColor": INK},
            "header": {"labelFont": FONT, "titleFont": FONT},
            "text": {"font": FONT, "fontSize": CHART_TICK},
        }
    }


def enable():
    try:  # Altair >= 5.5
        alt.theme.register("project", enable=True)(altair_theme)
    except AttributeError:  # older Altair 5.x
        alt.themes.register("project", altair_theme)
        alt.themes.enable("project")
