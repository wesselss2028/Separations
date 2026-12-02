# /// script
# dependencies = [
#   "numpy",
#   "plotly",
#   "scipy",
# ]
# ///

# Chlorine drying tower — interactive website (marimo notebook)
"""Interactive website for a single packed-bed chlorine drying tower.

One steady-state packed section, one explicit acid loop, one proposed
moisture target, no sensitivity analysis (version 1). The reference
model in this notebook is generated from model.py (the source of truth)
by build_notebook.py; do not edit the model cell by hand.

Sections: Simulator, Geometry, Theory, Code, References.
"""

import marimo

__generated_with = "0.26.0"
app = marimo.App(width="full")


@app.cell
def _():
    import marimo as mo
    import plotly.graph_objects as go
    return go, mo


@app.cell
def _(mo):
    # Dashboard styling, in the style of the reference site.
    # Headings use the same sans-serif family as the reference;
    # marimo renders prose headings in a serif face by default.
    # Note: marimo renders its tabs inside the shadow DOM of a
    # <marimo-tabs> element, so page CSS cannot restyle the tab
    # list (the reference site's underlined active tab stays
    # marimo's grey pill here). That is a marimo limitation, not
    # a rule this cell can fix.
    style = mo.Html(
        """
        <style>
        .prose h1, .prose h2, .prose h3 {
          font-family: ui-sans-serif, system-ui, -apple-system,
            "Segoe UI", sans-serif !important;
        }
        @media (max-width: 640px) {
          /* One KPI per row on phones: the outlet value does not
             wrap, so two cards per row would run into each other. */
          .kpi-card {
            flex: 1 1 100% !important;
            min-width: 0 !important;
          }
        }
        </style>
        """
    )
    style
    return (style,)


@app.cell
def _(mo):
    # Colour palette. Each stream and profile has one colour plus one
    # line style or marker, so the figures stay readable in grayscale.
    # No red/green pairing is used.
    PALETTE = {
        "gas": "#65ae70",        # teal: chlorine gas, moisture
        "acid": "#d85d56",       # amber: sulfuric acid
        "water": "#1D4ED8",      # blue: water, equilibrium moisture
        "shell": "#475569",      # grey: column shell, pressure
        "temperature": "#BE185D",  # magenta: temperature
        "driving": "#6D28D9",    # purple: driving force
        "comparison": "#94A3B8",  # light grey: frozen comparison case
        "accent": "#C2410C",     # muted red/orange: active tab underline
        "ink": "#1E293B",        # dark slate: headings, KPI numbers
        "muted": "#64748B",      # muted grey: captions, inactive tabs
        "callout_bg": "#EFF6FF",  # pale blue: explanatory callout
        "callout_edge": "#2563EB",  # blue: callout left edge
    }
    return (PALETTE,)


@app.cell
def _(mo):
    qp = mo.query_params()
    return (qp,)


__MODEL_CELL__


@app.cell
def _(mo):
    intro_md = mo.md(
        """
        # Chlorine drying tower

        A single packed-bed drying tower downstream of a membrane
        electrolyser and a cooling column. Wet chlorine gas flows
        upward, countercurrent to recirculated concentrated sulfuric
        acid. The tower dries the gas; the acid loop is shown in full.

        **How to use this page.** Change a control in the sidebar on
        the left and every profile, the outlet card and the stream
        table update. The Geometry tab changes the column itself while
        the stream stays fixed. Theory explains each idea in plain
        language. Code explains the program. References lists every
        source.

        **Defaults on opening.** The proposed course target is
        150 ppm by mass (about 590 ppm by mole) of water in the dried gas.
        The inlet is saturated with pure water at 15.00 deg C and
        125 kPa. Use the **Reset to defaults** link at the bottom of
        the sidebar to return to the default case. A link to the
        current case can be copied from the sidebar.
        """
    )
    return (intro_md,)


@app.cell
def _(intro_md):
    intro_md
    return


# ------------------------------------------------------------------ simulator
@app.cell
def _(mo, qp):
    def _q(key, default, lo, hi):
        try:
            v = float(qp.get(key, default))
        except (TypeError, ValueError):
            v = float(default)
        return min(max(v, lo), hi)

    gas_pct = mo.ui.slider(
        50, 150, step=5, value=int(_q("gas", 100, 50, 150)),
        label="Dry gas rate (% of 5,000 kg h-1 dry chlorine)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    T_g_in_C = mo.ui.slider(
        10, 30, step=0.5, value=_q("Tgin", 15.0, 10, 30),
        label="Inlet gas temperature (deg C)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    P_base_kPa = mo.ui.slider(
        110, 160, step=1, value=_q("Pbase", 125, 110, 160),
        label="Base pressure (kPa abs)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    phi_in = mo.ui.slider(
        0.5, 1.0, step=0.05, value=_q("phi", 1.0, 0.5, 1.0),
        label="Inlet relative saturation (1.00 = saturated)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    w_F_pct = mo.ui.slider(
        90, 98.5, step=0.5, value=_q("wF", 98, 90, 98.5),
        label="Fresh-acid strength (% by mass)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    R_LG = mo.ui.slider(
        2, 20, step=0.5, value=_q("RLG", 8, 2, 20),
        label="Liquid-to-gas ratio R_LG (kg mixed acid per kg dry gas)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    f_purge_pct = mo.ui.slider(
        0.5, 20, step=0.5, value=_q("purge", 5, 0.5, 20),
        label="Purge fraction (% of bottom acid withdrawn)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    T_M_C = mo.ui.slider(
        10, 35, step=0.5, value=_q("TM", 20, 10, 35),
        label="Mixed-acid temperature (deg C)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    T_F_C = mo.ui.slider(
        10, 30, step=0.5, value=_q("TF", 20, 10, 30),
        label="Fresh-acid temperature (deg C)",
        debounce=True, show_value=True, include_input=True, full_width=True)
    preset = mo.ui.dropdown(
        options={
            "Default case": "default",
            "Warm saturated inlet, 25 deg C": "warm",
            "Weak fresh acid, 85%": "weak",
            "Short bed, Z = 0.45 m": "short",
            "High gas rate, 150%": "highgas",
        },
        value="Default case",
        label="Preset")
    show_expl = mo.ui.checkbox(
        label="Show the explanation for the guided comparison",
        value=False)
    return (
        T_F_C,
        T_M_C,
        T_g_in_C,
        P_base_kPa,
        R_LG,
        f_purge_pct,
        gas_pct,
        phi_in,
        preset,
        show_expl,
        w_F_pct,
    )


@app.cell
def _(
    CaseInputs,
    T_F_C,
    T_M_C,
    T_g_in_C,
    P_base_kPa,
    R_LG,
    f_purge_pct,
    gas_pct,
    phi_in,
    preset,
    show_expl,
    w_F_pct,
):
    def _v(widget, default):
        # A cleared number box has value None; fall back to the
        # default instead of breaking the solve.
        return widget.value if widget.value is not None else default

    inputs = CaseInputs(
        G_dry_mass_kg_h=5000.0 * _v(gas_pct, 100) / 100.0,
        T_g_in_C=_v(T_g_in_C, 15.0),
        P_base_kPa=_v(P_base_kPa, 125),
        phi_in=_v(phi_in, 1.0),
        w_F=_v(w_F_pct, 98) / 100.0,
        R_LG=_v(R_LG, 8),
        f_purge=_v(f_purge_pct, 5) / 100.0,
        T_M_C=_v(T_M_C, 20),
        T_F_C=_v(T_F_C, 20),
        n_steps=80,
    )
    preset_key = preset.value
    show_explanation = show_expl.value
    return inputs, preset_key, show_explanation

@app.cell
def _(ModelError, inputs, solve_case):
    try:
        sim = solve_case(inputs)
        sim_error = None
    except ModelError as exc:
        sim = None
        sim_error = (type(exc).__name__, str(exc))
    return sim, sim_error


@app.cell
def _(CaseInputs, ModelError, preset_key, solve_case):
    # Guided comparison. This cell depends only on the preset choice,
    # never on the sliders, so the comparison case stays frozen while
    # the live case is changed. The changed inputs are stated next to
    # the comparison, so the exercise is a prediction, not a surprise.
    _presets = {
        "default": (
            "Default case",
            CaseInputs(n_steps=80),
            [],
            "Predict the outlet first, then change a control and watch "
            "the live curve move away from the grey comparison curve.",
        ),
        "warm": (
            "Warm saturated inlet, 25 deg C",
            CaseInputs(T_g_in_C=25.00, n_steps=80),
            ["Inlet gas temperature: 15.00 deg C -> 25.00 deg C"],
            "Warmer saturated gas carries more water in (saturation "
            "pressure rises with temperature), so the tower has more "
            "water to remove. Predict: does the outlet rise, and by "
            "how much?",
        ),
        "weak": (
            "Weak fresh acid, 85%",
            CaseInputs(w_F=0.85, n_steps=80),
            ["Fresh-acid strength: 98% -> 85% by mass"],
            "Weaker acid holds water less tightly, so the equilibrium "
            "moisture over the acid rises. Predict: does the outlet "
            "still pass the target?",
        ),
        "short": (
            "Short bed, Z = 0.45 m",
            CaseInputs(Z_m=0.45, n_steps=80),
            ["Packed height Z: 1.00 m -> 0.45 m"],
            "A shorter bed gives the gas less contact time with the "
            "acid. Predict: does the outlet still pass the target?",
        ),
        "highgas": (
            "High gas rate, 150%",
            CaseInputs(G_dry_mass_kg_h=7500.0, n_steps=80),
            ["Dry gas rate: 5,000 -> 7,500 kg h-1 (R_LG held fixed, "
             "so the acid rate rises with the gas rate)"],
            "More gas means more water in per hour and a faster gas "
            "velocity. Predict: does the outlet rise, and what happens "
            "to the flooding fraction?",
        ),
    }
    comp_label, comp_inputs, comp_changed, comp_question = _presets.get(
        preset_key, _presets["default"])
    try:
        comp = solve_case(comp_inputs)
        comp_error = None
    except ModelError as exc:
        comp = None
        comp_error = (type(exc).__name__, str(exc))
    return comp, comp_changed, comp_error, comp_label, comp_question


@app.cell
def _(mo, sim, sim_error):
    if sim_error is not None:
        _kind, _msg = sim_error
        outlet_md = mo.md(
            f"""
            ## Outlet

            **The case did not solve.** No outlet, profile or stream
            table is shown, because a result computed for different
            inputs would be misleading next to the current controls.

            - Failure class: `{_kind}`
            - What happened: {_msg}

            Change a control back toward the default case (for example
            restore the fresh-acid strength to 98% or the mixed-acid
            temperature to 20 deg C) and the result returns.
            """
        )
    else:
        _pass = "passes" if sim.target_pass else "does not pass"
        _dew = (
            f"{sim.dew_point_C:.1f} deg C"
            if isinstance(sim.dew_point_C, float)
            else str(sim.dew_point_C)
        )
        outlet_md = mo.md(
            f"""
            ## Outlet

            **Dried gas: {sim.ppm_mol_out:.0f} ppm by mole
            = {sim.ppm_mass_out:.1f} ppm by mass.** The proposed course
            target is 150 ppm by mass (about 590 ppm by mole); this case
            {_pass} the target by {abs(sim.margin_ppm_mass):.1f} ppm by
            mass. Dew point at the top pressure is {_dew} (secondary
            readout only).

            Transfer: N_OG = {sim.N_OG:.3f} overall gas-phase transfer
            units; effective height of a transfer unit
            H_OG,eff = {sim.H_OG_eff_m:.4f} m. Hydraulics: pressure drop
            {sim.delta_P_Pa:.1f} Pa; maximum local flooding fraction
            {sim.f_flood_max:.3f} at z = {sim.f_flood_z_m:.2f} m.
            """
        )
    return (outlet_md,)


@app.cell
def _(mo):
    show_df = mo.ui.switch(
        label="Show driving force (y_w - y_star) instead of the "
              "equilibrium curve", value=False)
    show_tp = mo.ui.switch(
        label="Show temperature and pressure profiles", value=False)
    return show_df, show_tp

@app.cell
def _(
    PALETTE,
    comp,
    comp_error,
    comp_label,
    go,
    preset_key,
    show_df,
    show_tp,
    sim,
    sim_error,
):
    # Linked figures. The moisture and tower figures are plotly
    # widgets: selecting a point on either one updates the readout
    # cell. The acid figure is a plain figure.
    moisture_fig = None
    acid_fig = None
    temp_fig = None
    press_fig = None
    tower_fig = None
    if sim is not None:
        _z = list(sim.z_m)
        _y = list(sim.y_w * 1e6)
        _ys = list(sim.y_star * 1e6)
        moisture_fig = go.Figure()
        moisture_fig.add_trace(go.Scatter(
            x=_z, y=_y, mode="lines+markers", name="Actual moisture y_w",
            line=dict(color=PALETTE["gas"], width=2.5),
            marker=dict(symbol="circle", size=5,
                        color=PALETTE["gas"])))
        if show_df.value:
            moisture_fig.add_trace(go.Scatter(
                x=_z, y=list(sim.driving_force_ppm), mode="lines+markers",
                name="Driving force y_w - y_star",
                line=dict(color=PALETTE["driving"], width=2.5),
                marker=dict(symbol="triangle-up", size=5,
                            color=PALETTE["driving"])))
        else:
            moisture_fig.add_trace(go.Scatter(
                x=_z, y=_ys, mode="lines+markers",
                name="Equilibrium moisture y_star",
                line=dict(color=PALETTE["water"], width=2.5, dash="dash"),
                marker=dict(symbol="diamond", size=5,
                            color=PALETTE["water"])))
        if preset_key != "default" and comp is not None:
            moisture_fig.add_trace(go.Scatter(
                x=list(comp.z_m), y=list(comp.y_w * 1e6),
                mode="lines", name=f"Frozen comparison: {comp_label}",
                line=dict(color=PALETTE["comparison"], width=2,
                          dash="dot")))
        moisture_fig.update_layout(
            xaxis_title="Height z (m)",
            yaxis_title="Moisture (ppm by mole)",
            yaxis_type="log",
            yaxis_range=[-1, 4.3],
            xaxis_range=[0, float(sim.inputs.Z_m)],
            legend=dict(orientation="h", y=-0.25, x=0),
            margin=dict(l=60, r=20, t=10, b=60),
            height=420)
        acid_fig = go.Figure()
        acid_fig.add_trace(go.Scatter(
            x=_z, y=list(sim.w_acid * 100.0), mode="lines+markers",
            name="Acid strength",
            line=dict(color=PALETTE["acid"], width=2.5),
            marker=dict(symbol="square", size=5, color=PALETTE["acid"])))
        acid_fig.update_layout(
            xaxis_title="Height z (m)",
            yaxis_title="Acid strength (% by mass)",
            legend=dict(orientation="h", y=-0.25, x=0),
            margin=dict(l=60, r=20, t=10, b=60),
            height=420)
        tower_fig = go.Figure()
        _Z = float(sim.inputs.Z_m)
        tower_fig.add_shape(type="rect", x0=0.35, x1=0.65, y0=0, y1=_Z,
                            line=dict(color=PALETTE["shell"], width=2),
                            fillcolor="#F1F5F9")
        tower_fig.add_annotation(
            x=0.5, y=_Z * 0.5, text="Packing", showarrow=False,
            font=dict(color=PALETTE["shell"], size=12))
        tower_fig.add_annotation(
            x=0.2, y=0.12 * _Z, text="Wet gas in", showarrow=True,
            arrowhead=2, arrowcolor=PALETTE["gas"], ax=-40, ay=30,
            font=dict(color=PALETTE["gas"], size=12))
        tower_fig.add_annotation(
            x=0.2, y=0.88 * _Z, text="Dried gas out", showarrow=True,
            arrowhead=2, arrowcolor=PALETTE["gas"], ax=-40, ay=-30,
            font=dict(color=PALETTE["gas"], size=12))
        tower_fig.add_annotation(
            x=0.8, y=0.88 * _Z, text="Mixed acid in", showarrow=True,
            arrowhead=2, arrowcolor=PALETTE["acid"], ax=40, ay=-30,
            font=dict(color=PALETTE["acid"], size=12))
        tower_fig.add_annotation(
            x=0.8, y=0.12 * _Z, text="Bottom acid out", showarrow=True,
            arrowhead=2, arrowcolor=PALETTE["acid"], ax=40, ay=30,
            font=dict(color=PALETTE["acid"], size=12))
        tower_fig.update_layout(
            xaxis=dict(range=[0, 1], showticklabels=False, title=""),
            yaxis=dict(range=[-0.05 * _Z, 1.05 * _Z],
                       title="Height z (m)"),
            margin=dict(l=60, r=20, t=10, b=40),
            height=420,
            showlegend=False)
        if show_tp.value:
            temp_fig = go.Figure()
            temp_fig.add_trace(go.Scatter(
                x=_z, y=list(sim.T_C), mode="lines+markers",
                name="Temperature",
                line=dict(color=PALETTE["temperature"], width=2.5),
                marker=dict(symbol="circle", size=5,
                            color=PALETTE["temperature"])))
            temp_fig.update_layout(
                xaxis_title="Height z (m)",
                yaxis_title="Temperature (deg C)",
                legend=dict(orientation="h", y=-0.25, x=0),
                margin=dict(l=60, r=20, t=10, b=60),
                height=420)
            press_fig = go.Figure()
            press_fig.add_trace(go.Scatter(
                x=_z, y=list(sim.P_kPa), mode="lines+markers",
                name="Pressure",
                line=dict(color=PALETTE["shell"], width=2.5,
                          dash="dashdot"),
                marker=dict(symbol="diamond", size=5,
                            color=PALETTE["shell"])))
            press_fig.update_layout(
                xaxis_title="Height z (m)",
                yaxis_title="Pressure (kPa abs)",
                legend=dict(orientation="h", y=-0.25, x=0),
                margin=dict(l=60, r=20, t=10, b=60),
                height=420)
    return (
        acid_fig,
        moisture_fig,
        press_fig,
        temp_fig,
        tower_fig,
    )


@app.cell
def _(mo, moisture_fig, tower_fig):
    # Plotly widgets must be created in their own cell, after the
    # figures exist. Their values are read in the readout cell.
    moisture_plot = mo.ui.plotly(moisture_fig) if moisture_fig is not None else None
    tower_plot = mo.ui.plotly(tower_fig) if tower_fig is not None else None
    return moisture_plot, tower_plot

@app.cell
def _(PALETTE, go, mo, moisture_plot, np, sim, sim_error, tower_plot):
    def _pick_z(plot_widget, use_y):
        if plot_widget is None:
            return None
        val = plot_widget.value
        if not isinstance(val, dict):
            return None
        pts = val.get("points") or []
        if not pts:
            return None
        raw = pts[0].get("y" if use_y else "x")
        if raw is None:
            return None
        return float(raw)

    if sim is None:
        readout_md = mo.md(
            "Select a height on the moisture profile or the tower "
            "diagram once the case solves.")
        strip_fig = None
        mini_fig = None
    else:
        _z_sel = _pick_z(moisture_plot, False)
        if _z_sel is None:
            _z_sel = _pick_z(tower_plot, True)
        if _z_sel is None:
            _z_sel = 0.0
        _z_sel = min(max(_z_sel, 0.0), float(sim.inputs.Z_m))
        _i = int(np.argmin(np.abs(sim.z_m - _z_sel)))
        _z = float(sim.z_m[_i])
        _yw = float(sim.y_w[_i] * 1e6)
        _yst = float(sim.y_star[_i] * 1e6)
        _df = float(sim.driving_force_ppm[_i])
        _w = float(sim.w_acid[_i] * 100.0)
        _T = float(sim.T_C[_i])
        _P = float(sim.P_kPa[_i])
        _imax = int(np.argmax(sim.driving_force_ppm))
        _zmax = float(sim.z_m[_imax])
        _yw_max = float(sim.y_w[_imax] * 1e6)
        _yst_max = float(sim.y_star[_imax] * 1e6)
        readout_md = mo.md(
            f"""
            ### Answer: largest driving force

            Largest driving force at **z = {_zmax:.2f} m**: actual
            moisture y_w = {_yw_max:,.1f} ppm by mole, equilibrium
            moisture y_star = {_yst_max:.2f} ppm by mole, so the
            difference is {_yw_max - _yst_max:,.1f} ppm by mole. The
            wet gas enters at the base, where it is farthest from
            equilibrium with the acid, so the driving force is largest
            there and the moisture falls fastest near the base.

            ### Selected height: z = {_z:.2f} m

            - Actual moisture y_w: **{_yw:,.1f} ppm by mole**
            - Equilibrium moisture y_star: **{_yst:.2f} ppm by mole**
            - Driving force y_w - y_star: **{_df:,.1f} ppm by mole**
            - Acid strength: {_w:.3f}% by mass
            - Temperature: {_T:.2f} deg C
            - Pressure: {_P:.2f} kPa abs

            Select a point on the moisture profile or on the tower
            diagram to move this readout. The blue line on the tower
            strip beside this readout and the blue line on the small
            moisture profile in the grid below mark the same selected
            height.
            """
        )
        strip_fig = go.Figure()
        _Z = float(sim.inputs.Z_m)
        strip_fig.add_shape(type="rect", x0=0.35, x1=0.65, y0=0, y1=_Z,
                            line=dict(color=PALETTE["shell"], width=2),
                            fillcolor="#F1F5F9")
        strip_fig.add_shape(type="line", x0=0.3, x1=0.7, y0=_z, y1=_z,
                            line=dict(color=PALETTE["water"], width=4))
        strip_fig.add_annotation(x=0.85, y=_z, text=f"z = {_z:.2f} m",
                                 showarrow=False,
                                 font=dict(color=PALETTE["water"],
                                           size=12))
        strip_fig.update_layout(
            xaxis=dict(range=[0, 1], showticklabels=False, title=""),
            yaxis=dict(range=[-0.05 * _Z, 1.05 * _Z],
                       title="Height z (m)"),
            margin=dict(l=60, r=20, t=10, b=40),
            height=300,
            showlegend=False)
        mini_fig = go.Figure()
        mini_fig.add_trace(go.Scatter(
            x=list(sim.z_m), y=list(sim.y_w * 1e6),
            mode="lines", name="Actual moisture y_w",
            line=dict(color=PALETTE["gas"], width=2.5)))
        mini_fig.add_trace(go.Scatter(
            x=list(sim.z_m), y=list(sim.y_star * 1e6),
            mode="lines", name="Equilibrium moisture y_star",
            line=dict(color=PALETTE["water"], width=2.5, dash="dash")))
        mini_fig.add_shape(type="line", x0=_z, x1=_z, y0=0.1, y1=20000,
                           line=dict(color=PALETTE["water"], width=3))
        mini_fig.update_layout(
            xaxis=dict(range=[0, _Z], title="Height z (m)"),
            yaxis=dict(type="log", range=[-1, 4.3],
                       title="Moisture (ppm by mole)"),
            legend=dict(orientation="h", y=-0.25, x=0),
            margin=dict(l=60, r=20, t=10, b=60),
            height=300,
            showlegend=True)
    return readout_md, strip_fig, mini_fig


@app.cell
def _(mo, sim, sim_error):
    if sim is None:
        boundary_table = None
        internal_table = None
        residual_md = mo.md("")
    else:
        _w_out = sim.ppm_mass_out * sim.inputs.G_dry_mass_kg_h / 1e6
        _w_in = sim.W_trans_kg_h + _w_out
        _G_in = sim.inputs.G_dry_mass_kg_h + _w_in
        _G_out = sim.inputs.G_dry_mass_kg_h + _w_out
        boundary_table = mo.ui.table({
            "Stream": ["Wet gas in", "Dry gas out", "Fresh acid F in",
                       "Purge acid Q out"],
            "Class": ["boundary", "boundary", "boundary", "boundary"],
            "Total (kg h-1)": [
                f"{_G_in:,.1f}", f"{_G_out:,.1f}",
                f"{sim.F_kg_h:,.1f}", f"{sim.Q_kg_h:,.1f}"],
            "Water (kg h-1)": [
                f"{_w_in:,.3f}", f"{_w_out:,.4f}",
                f"{sim.F_kg_h * (1 - sim.inputs.w_F):,.1f}",
                f"{sim.Q_kg_h * (1 - sim.w_B):,.1f}"],
            "Acid strength (% by mass)": [
                "—", "—", f"{sim.inputs.w_F * 100:.2f}",
                f"{sim.w_B * 100:.3f}"],
            "Temperature / pressure": [
                f"{sim.inputs.T_g_in_C:.2f} deg C, "
                f"{sim.inputs.P_base_kPa:.0f} kPa",
                f"{sim.T_C[-1]:.2f} deg C, {sim.P_top_kPa:.2f} kPa",
                f"{sim.inputs.T_F_C:.2f} deg C",
                f"{sim.T_B_C:.2f} deg C"],
        })
        internal_table = mo.ui.table({
            "Stream": ["Mixed acid M (top)", "Bottom acid B",
                       "Return acid R"],
            "Class": ["internal", "internal", "internal"],
            "Total (kg h-1)": [
                f"{sim.M_kg_h:,.1f}", f"{sim.B_kg_h:,.1f}",
                f"{sim.R_kg_h:,.1f}"],
            "Water (kg h-1)": [
                f"{sim.M_kg_h * (1 - sim.w_M):,.1f}",
                f"{sim.B_kg_h * (1 - sim.w_B):,.1f}",
                f"{sim.R_kg_h * (1 - sim.w_B):,.1f}"],
            "Acid strength (% by mass)": [
                f"{sim.w_M * 100:.3f}", f"{sim.w_B * 100:.3f}",
                f"{sim.w_B * 100:.3f}"],
            "Temperature / pressure": [
                f"{sim.inputs.T_M_C:.2f} deg C",
                f"{sim.T_B_C:.2f} deg C",
                f"{sim.T_cool_out_C:.2f} deg C (cooler out)"],
        })
        residual_md = mo.md(
            f"""
            Water balance residual:
            {sim.residuals["water_balance_kg_h"]:.2e} kg h-1
            (relative {sim.residuals["water_balance_rel"]:.2e}).
            Acid balance residual:
            {sim.residuals["acid_balance_kg_h"]:.2e} kg h-1. Mixer mass
            residual: {sim.residuals["mixer_mass_kg_h"]:.2e} kg h-1.
            A residual is the difference between two sides of a balance
            that must be equal; a value near zero means the balance
            closes.
            """
        )
    return boundary_table, internal_table, residual_md

@app.cell
def _(
    comp,
    comp_changed,
    comp_error,
    comp_label,
    comp_question,
    mo,
    preset_key,
    show_explanation,
    sim,
    sim_error,
):
    if preset_key == "default":
        comp_md = mo.md(
            f"""
            ## Guided comparison

            {comp_question}

            Choose a case from the dropdown above. The comparison case
            is frozen: its grey dashed curve stays fixed while the live
            case moves.
            """
        )
    elif comp is None or sim is None:
        comp_md = mo.md(
            "## Guided comparison\n\nThe comparison case did not solve; "
            "no comparison is shown.")
    else:
        _changed = "\n".join(f"- {c}" for c in comp_changed)
        _expl = ""
        if show_explanation:
            _reasons = {
                "warm": (
                    "Saturation pressure rises steeply with temperature, "
                    "so the inlet carries far more water, and the "
                    "equilibrium moisture over the acid also rises. The "
                    "tower removes a similar fraction of the water, but "
                    "the outlet is higher because the inlet is higher."),
                "weak": (
                    "Weaker acid holds water less tightly, so the "
                    "equilibrium moisture y_star over the acid is much "
                    "higher along the whole bed. The driving force "
                    "y_w - y_star shrinks, fewer transfer units are "
                    "achieved, and the outlet rises."),
                "short": (
                    "Fewer transfer units fit in a shorter bed "
                    "(N_OG scales with height at fixed transfer rate), "
                    "so the outlet rises roughly exponentially with the "
                    "lost height."),
                "highgas": (
                    "The acid rate rises with the gas rate (R_LG is "
                    "held fixed), so the transfer rate per unit volume "
                    "is roughly unchanged, but the gas spends less time "
                    "in the bed and the flooding fraction rises. The "
                    "outlet rises modestly."),
            }
            _expl = (
                "\n\n**Explanation.** "
                + _reasons.get(preset_key, "")
                + f" Comparison outlet: {comp.ppm_mol_out:.0f} ppm by "
                f"mole = {comp.ppm_mass_out:.1f} ppm by mass; live "
                f"outlet: {sim.ppm_mol_out:.0f} ppm by mole = "
                f"{sim.ppm_mass_out:.1f} ppm by mass."
            )
        comp_md = mo.md(
            f"""
            ## Guided comparison: {comp_label}

            {comp_question}

            Changed inputs (live case unchanged unless you move a
            control):

            {_changed}

            Comparison outlet: **{comp.ppm_mol_out:.0f} ppm by mole
            = {comp.ppm_mass_out:.1f} ppm by mass**; N_OG =
            {comp.N_OG:.2f}. The frozen comparison is the grey dashed
            curve on the moisture profile.{_expl}
            """
        )
    return (comp_md,)


@app.cell
def _(inputs, mo):
    _link = (
        "?gas="
        f"{inputs.G_dry_mass_kg_h / 50.0:.0f}"
        f"&Tgin={inputs.T_g_in_C:.1f}"
        f"&Pbase={inputs.P_base_kPa:.0f}"
        f"&phi={inputs.phi_in:.2f}"
        f"&wF={inputs.w_F * 100:.1f}"
        f"&RLG={inputs.R_LG:.1f}"
        f"&purge={inputs.f_purge * 100:.1f}"
        f"&TM={inputs.T_M_C:.1f}"
        f"&TF={inputs.T_F_C:.1f}"
    )
    case_link_md = mo.md(
        f"[Link to this case]({_link}) — opens this page with the "
        "current controls. [Reset to defaults](?) — reloads the page "
        "with the default case."
    )
    return (case_link_md,)


@app.cell
def _(mo):
    question_md = mo.md(
        """
        ## First question

        **At what height is the difference between actual gas moisture
        and equilibrium moisture largest? Select that height and use
        the two moisture readings to explain your answer.**
        """
    )
    return (question_md,)


@app.cell
def _(
    T_F_C,
    T_M_C,
    T_g_in_C,
    P_base_kPa,
    R_LG,
    case_link_md,
    f_purge_pct,
    gas_pct,
    mo,
    phi_in,
    preset,
    show_expl,
    w_F_pct,
):
    # Sidebar, in the style of the reference site: the preset at the
    # top, then the controls in labelled groups, then the case link
    # at the bottom. The sidebar stays visible on every tab.
    def _group(title):
        return mo.Html(
            '<p style="font-size:12px;font-weight:700;color:#64748B;'
            'text-transform:uppercase;letter-spacing:0.04em;'
            f'margin:14px 0 2px;">{title}</p>'
        )

    sidebar = mo.sidebar(
        [
            mo.md("### Controls"),
            preset,
            _group("Operating conditions"),
            gas_pct,
            T_g_in_C,
            P_base_kPa,
            phi_in,
            _group("Acid loop"),
            w_F_pct,
            R_LG,
            f_purge_pct,
            T_M_C,
            T_F_C,
            show_expl,
            case_link_md,
        ],
        footer=mo.md(
            "Steady-state packed-bed model: one packed section, one "
            "acid loop. Python runs in your browser."
        ),
        width="300px",
    )
    sidebar
    return


@app.cell
def _(
    acid_fig,
    boundary_table,
    comp_md,
    internal_table,
    mini_fig,
    mo,
    moisture_plot,
    outlet_md,
    press_fig,
    question_md,
    readout_md,
    residual_md,
    show_df,
    show_tp,
    sim,
    strip_fig,
    temp_fig,
    tower_plot,
):
    # Controls live in the sidebar now, so this tab shows the result
    # only. The four profile plots sit in a 2 x 2 grid; the linked
    # tower and moisture figures stay side by side above it.
    # Two separate placeholders: the same output object used twice
    # renders only once, which would leave one grid cell blank.
    _tp_off_temp = mo.md(
        "Turn on **Show temperature and pressure profiles** above "
        "to see this panel.")
    _tp_off_press = mo.md(
        "Turn on **Show temperature and pressure profiles** above "
        "to see this panel.")
    if sim is None:
        # No result: show the failure card only. A stale curve next
        # to new inputs would be misleading.
        sim_tab = mo.vstack([
            mo.md("## Simulator"),
            question_md,
            outlet_md,
            comp_md,
        ])
    else:
        sim_tab = mo.vstack([
            mo.md("## Simulator"),
            question_md,
            outlet_md,
            comp_md,
            show_df,
            show_tp,
            mo.md("### Tower and moisture profile"),
            mo.hstack([moisture_plot, tower_plot], widths=[3, 1]),
            mo.md(
                "Fig. 1 | Moisture falls from the saturated inlet at the "
                "base to the dried outlet at the top. Teal solid circles: "
                "actual moisture y_w. Blue dashed diamonds: equilibrium "
                "moisture y_star over the local acid. Grey dotted: frozen "
                "comparison case. The tower diagram is on the right; "
                "select a point on either figure to move the readout below."
            ),
            mo.hstack([readout_md, strip_fig], widths=[1.6, 1],
                      align="start"),
            mo.md("### Profiles"),
            mo.hstack([
                acid_fig,
                temp_fig if temp_fig is not None else _tp_off_temp,
            ], widths=[1, 1]),
            mo.hstack([
                press_fig if press_fig is not None else _tp_off_press,
                mini_fig,
            ], widths=[1, 1]),
            mo.md(
                "Fig. 2 | Acid strength rises upward: the acid is weakest "
                "at the base, where it has picked up the water, and "
                "strongest at the top, where mixed acid enters. Amber "
                "solid squares. The change across the bed is small "
                "because the recirculation is large; the main strength "
                "effect is mixed acid (97.18%) against fresh acid (98%). "
                "The other panels are the temperature and pressure "
                "profiles (shown when the switch above is on) and the "
                "small moisture profile, whose blue line marks the "
                "selected height."
            ),
            mo.md("### Stream table"),
            mo.md("**Boundary-crossing streams** (what enters and leaves "
                  "the tower and loop from outside):"),
            boundary_table,
            mo.md("**Internal streams** (acid circulating inside the loop):"),
            internal_table,
            residual_md,
            mo.Html(
                '<div style="background:#EFF6FF;border-left:4px solid '
                '#2563EB;padding:12px 16px;border-radius:4px;'
                'margin-top:8px;">'
                "<strong>What to notice.</strong> The gas dries fastest "
                "near the base, where the driving force is largest, and "
                "slowest near the top, where the driving force is only a "
                "few ppm by mole — so the last few ppm take most of the "
                "bed.</div>"
            ),
        ])
    return (sim_tab,)


# ------------------------------------------------------------------- geometry
@app.cell
def _(mo):
    geo_Z = mo.ui.slider(
        0.4, 3.0, step=0.05, value=1.0,
        label="Packed height Z (m)", debounce=True, show_value=True, include_input=True, full_width=True)
    geo_D = mo.ui.slider(
        0.4, 1.2, step=0.05, value=0.8,
        label="Column diameter D (m)", debounce=True, show_value=True, include_input=True, full_width=True)
    geo_packing = mo.ui.dropdown(
        options={
            "25 mm ceramic Raschig rings (default)": "raschig_25_ceramic",
            "25 mm polypropylene Pall rings": "pall_25_pp",
            "38 mm polypropylene Pall rings": "pall_38_pp",
            "50 mm polypropylene Pall rings": "pall_50_pp",
        },
        value="25 mm ceramic Raschig rings (default)",
        label="Packing type")
    return geo_D, geo_Z, geo_packing


@app.cell
def _(CaseInputs, ModelError, geo_D, geo_Z, geo_packing, solve_case):
    # The default stream is held fixed on this page, so the geometry
    # effect is isolated. Only Z, D and the packing change.
    geo_inputs = CaseInputs(
        Z_m=geo_Z.value if geo_Z.value is not None else 1.0,
        D_m=geo_D.value if geo_D.value is not None else 0.8,
        packing=geo_packing.value, n_steps=80)
    try:
        geo = solve_case(geo_inputs)
        geo_error = None
    except ModelError as exc:
        geo = None
        geo_error = (type(exc).__name__, str(exc))
    geo_default = solve_case(CaseInputs(n_steps=80))
    return geo, geo_default, geo_error, geo_inputs


@app.cell
def _(PALETTE, PACKINGS, geo, geo_default, geo_error, geo_inputs, go, mo):
    if geo_error is not None:
        _kind, _msg = geo_error
        geo_md = mo.md(
            f"""
            ## Geometry result

            **The case did not solve.** No result is shown.

            - Failure class: `{_kind}`
            - What happened: {_msg}
            """
        )
        geo_fig = None
    else:
        _pass = "passes" if geo.target_pass else "does not pass"
        geo_md = mo.md(
            f"""
            ## Geometry result

            Packed height Z = {geo_inputs.Z_m:.2f} m, diameter
            D = {geo_inputs.D_m:.2f} m, packing
            {PACKINGS[geo.inputs.packing]["label"]}. The default stream is fixed
            (5,000 kg h-1 dry chlorine, 15.00 deg C saturated inlet,
            125 kPa, fresh acid 98%, R_LG = 8.0, purge 5%).

            - Outlet moisture: **{geo.ppm_mol_out:.0f} ppm by mole
              = {geo.ppm_mass_out:.1f} ppm by mass** — {_pass} the
              150 ppm by mass target.
            - Transfer units N_OG = {geo.N_OG:.3f} (default
              {geo_default.N_OG:.3f}); effective height of a transfer
              unit H_OG,eff = {geo.H_OG_eff_m:.4f} m (default
              {geo_default.H_OG_eff_m:.4f} m).
            - Maximum local flooding fraction
              {geo.f_flood_max:.3f} at z = {geo.f_flood_z_m:.2f} m
              (default {geo_default.f_flood_max:.3f}).
            - Pressure drop {geo.delta_P_Pa:.1f} Pa (default
              {geo_default.delta_P_Pa:.1f} Pa).
            - Wetting: effective wetted area
              {geo.a_eff_m2_m3:.1f} m2 m-3, wetting fraction
              {geo.wetting_fraction:.3f} of the geometric area
              (default {geo_default.wetting_fraction:.3f});
              K_y a = {geo.K_y_a_mol_m3_s:.0f} mol m-3 s-1 (default
              {geo_default.K_y_a_mol_m3_s:.0f}).
            """
        )
        geo_fig = go.Figure()
        geo_fig.add_trace(go.Scatter(
            x=list(geo_default.z_m),
            y=list(geo_default.y_w * 1e6),
            mode="lines", name="Default geometry (Z = 1.00 m, "
            "D = 0.80 m, Raschig rings)",
            line=dict(color=PALETTE["comparison"], width=2, dash="dot")))
        geo_fig.add_trace(go.Scatter(
            x=list(geo.z_m), y=list(geo.y_w * 1e6),
            mode="lines+markers", name="This geometry",
            line=dict(color=PALETTE["gas"], width=2.5),
            marker=dict(symbol="circle", size=5,
                        color=PALETTE["gas"])))
        geo_fig.update_layout(
            xaxis_title="Height z (m)",
            yaxis_title="Moisture (ppm by mole)",
            yaxis_type="log",
            yaxis_range=[-1, 4.3],
            legend=dict(orientation="h", y=-0.25, x=0),
            margin=dict(l=60, r=20, t=10, b=60),
            height=420)
    return geo_fig, geo_md


@app.cell
def _(geo_D, geo_Z, geo_fig, geo_md, geo_packing, mo):
    _geo_fig = geo_fig if geo_fig is not None else mo.md(
        "No figure: the geometry case did not solve.")
    geo_tab = mo.vstack([
        mo.md(
            """
            ## Geometry

            Change the physical structure of the column while the
            stream stays fixed, and see how the outlet, the transfer
            units, the flooding fraction, the pressure drop and the
            wetting change. Z, D and the packing are adjustable here;
            the Simulator main view keeps the default geometry and
            links here.
            """
        ),
        mo.md("### Column"),
        mo.hstack([geo_Z, geo_D]),
        geo_packing,
        geo_md,
        _geo_fig,
        mo.md(
            "Fig. 3 | Moisture profile for this geometry (teal solid "
            "circles) against the default geometry (grey dotted). The "
            "axis range is fixed, so the two curves can be compared "
            "directly."
        ),
    ])
    return (geo_tab,)

# --------------------------------------------------------------------- theory
@app.cell
def _(mo):
    theory_1 = mo.md(
        """
        ## Theory

        Plain-language explanations. Each idea follows the same six
        parts: what it is, why it matters here, the equation, what
        changes it, what it does not do, and how to check it.

        ### 1. Equilibrium moisture over acid

        - **What it is.** Above any sulfuric-acid solution, the gas
          holds a certain amount of water vapour when the gas and the
          liquid have had time to settle. That amount is the
          equilibrium moisture, y_star. It is set by the acid strength
          and the temperature, not by how much gas flows.
        - **Why it matters.** y_star is the floor. The gas leaving the
          tower can never be drier than the equilibrium moisture over
          the acid entering at the top, however tall the tower is.
        - **Equation.** y_star = p_star / P, where p_star is the
          equilibrium water vapour pressure over acid of strength w at
          temperature T, and P is the total pressure.
        - **What changes it.** Stronger acid lowers p_star sharply;
          warmer acid raises it. At 20 deg C, p_star is 0.0121 Pa over
          98% acid and 11.5 Pa over 80% acid.
        - **What it does not do.** Equilibrium says nothing about how
          fast the gas dries. A tower can be far from equilibrium at
          the outlet even when the equilibrium floor is very low.
        - **Check.** In the default case the equilibrium moisture at
          the top is 0.13 ppm by mole, while the outlet is 3.94 ppm by
          mole: the outlet is set by the transfer rate, not by the
          equilibrium floor.

        ### 2. Driving force

        - **What it is.** The difference y_w - y_star between the
          moisture the gas actually carries and the equilibrium
          moisture over the acid at the same height. Water moves from
          gas to acid only while this difference is positive.
        - **Why it matters.** The local transfer rate is proportional
          to the driving force. Where the difference is large, the gas
          dries fast; where it is small, the gas dries slowly.
        - **Equation.** Local transfer rate per unit bed volume is
          K_y a (y_w - y_star), with K_y a the volumetric overall
          gas-phase coefficient.
        - **What changes it.** Wet gas at the base gives the largest
          driving force. As the gas dries upward, the difference
          shrinks; near the top it is a few ppm by mole.
        - **What it does not do.** A large driving force at the base
          does not guarantee a dry outlet: the top of the bed, where
          the driving force is small, still has to finish the job.
        - **Check.** The first question on the Simulator tab asks for
          the height of the largest driving force. In the default case
          it is at the base, z = 0.00 m.
        """
    )
    return (theory_1,)


@app.cell
def _(mo):
    theory_2 = mo.md(
        """
        ### 3. Transfer units N_OG and effective HTU

        - **What it is.** N_OG counts how many times the driving force
          has been "used up" along the bed. H_OG,eff is the height of
          bed that provides one transfer unit.
        - **Why it matters.** They turn the profile into two numbers:
          a taller bed, or a faster transfer rate, gives more transfer
          units and a drier outlet.
        - **Equation.** N_OG is the integral from y_out to y_in of
          dy / (y - y_star). H_OG,eff = Z / N_OG.
        - **What changes it.** N_OG rises with packed height and with
          K_y a (better wetting, better packing), and falls when the
          equilibrium moisture rises (weaker or warmer acid).
        - **What it does not do.** N_OG is not a count of packing
          pieces or of trays. It is a continuous measure along the bed.
        - **Check.** Default case: N_OG = 8.19, H_OG,eff = 0.122 m.
          Halving the height to 0.45 m gives N_OG = 3.67.

        ### 4. Flooding and pressure drop

        - **What it is.** Flooding is the point where the gas pushes so
          hard against the falling liquid that the liquid cannot drain
          and the tower fills. The flooding fraction is the actual gas
          load divided by the flooding load. Pressure drop is the
          pressure lost across the bed.
        - **Why it matters.** A tower must run below flooding, with a
          margin. Both the flooding fraction and the pressure drop
          rise with gas rate and fall with a wider column.
        - **Equation.** Flooding load from the Leva/Eckert generalised
          pressure-drop correlation; pressure drop from the Ergun
          equation with an irrigated-bed factor.
        - **What changes it.** Smaller diameter raises gas velocity
          and the flooding fraction. A taller bed raises pressure drop
          roughly in proportion to height.
        - **What it does not do.** Flooding does not change the
          equilibrium moisture. It limits how hard the tower can be
          pushed, not how dry the gas can get.
        - **Check.** Default case: maximum flooding fraction 0.637 at
          the base; pressure drop 164.5 Pa. At D = 0.65 m the flooding
          fraction reaches 0.964.
        """
    )
    return (theory_2,)


@app.cell
def _(mo):
    theory_3 = mo.md(
        """
        ### 5. Heat, mixer and cooler

        - **What it is.** Water dissolving in acid releases heat, and
          mixing strong acid with weaker acid releases heat too. The
          mixer blends fresh acid with cooled return acid; the cooler
          removes the heat so the mixed acid enters the packing at
          T_M.
        - **Why it matters.** Warmer acid holds water less tightly, so
          the heat balance sets the temperature profile and, through
          it, the equilibrium moisture.
        - **Equation.** Mixer balance: M h(T_M, w_M) =
          R h(T_cool_out, w_B) + F h(T_F, w_F), with h the specific
          enthalpy of the solution including the heat of mixing.
          Cooler duty: Q_cool = R (h_B - h_R,out).
        - **What changes it.** More water transferred means more heat
          released; a colder fresh feed or a larger cooler duty lowers
          the loop temperature.
        - **What it does not do.** The cooler cannot make the acid
          colder than the cooling medium, and if the required cooler
          outlet temperature is above the bottom temperature, the loop
          needs heating instead of cooling.
        - **Check.** Default case: cooler outlet 19.91 deg C, cooler
          duty 24.12 kW, heating not required.

        ### 6. The acid loop and the purge

        - **What it is.** Acid circulates: mixed acid enters the top,
          picks up water, leaves the base as bottom acid; a small
          purge Q is withdrawn and fresh acid F replaces it, so the
          acid inventory and strength stay steady.
        - **Why it matters.** The purge is the only way water leaves
          with the acid. Without it, the loop would dilute until the
          acid could no longer dry the gas.
        - **Equation.** Water balance: water in with F plus water
          transferred from the gas equals water out with Q. Acid
          balance: acid in with F equals acid out with Q.
        - **What changes it.** A larger purge keeps the loop stronger
          but uses more fresh acid. A smaller purge lets the loop
          dilute.
        - **What it does not do.** The purge does not dry the gas
          directly; it keeps the acid strong enough to dry the gas.
        - **Check.** Default case: F = 1,983 kg h-1, Q = 2,001 kg h-1,
          R = 38,017 kg h-1; water balance residual -9.2e-05 kg h-1.

        ### Column control: which control moves which output

        | Control | Main effect |
        |---|---|
        | Inlet gas temperature (saturated) | Sets the inlet moisture; warmer inlet means more water to remove |
        | Fresh-acid strength | Sets the equilibrium floor; weaker acid raises the outlet |
        | Liquid-to-gas ratio R_LG | More acid per gas raises wetting and transfer, and steadies the strength |
        | Mixed-acid temperature | Warmer acid raises the equilibrium moisture and the outlet |
        | Packed height Z | More height gives more transfer units and a drier outlet |
        | Column diameter D | Wider column lowers gas velocity, flooding fraction and pressure drop |
        | Packing type | Changes wetted area and transfer rate; Pall rings give a lower K_y a here |
        | Purge fraction | Sets the steady loop strength; too small a purge lets the loop dilute |
        """
    )
    return (theory_3,)


@app.cell
def _(mo):
    theory_4 = mo.md(
        """
        ### 7. Two minimums: separation and wetting

        The liquid rate is bounded from below twice, by two different
        limits. They are taught separately because they come from
        different physics, even though both say "do not run the acid
        too low".

        **Separation minimum, R_LG,min,sep.**

        - **What it is.** The smallest liquid-to-gas ratio that can
          still do the separation. It is set by the pinch: the point
          where the operating line (what the streams actually do)
          touches the equilibrium line (what the acid can do). Below
          this ratio, no tower, however tall, reaches the target.
        - **Why it matters.** It is the floor for the acid rate from
          the separation's point of view. Running below it wastes the
          packing entirely.
        - **Equation.** At the pinch, the operating line meets the
          equilibrium curve; the minimum L/G follows from the material
          balance between the inlet gas and the equilibrium moisture
          over the entering acid.
        - **What changes it.** A higher equilibrium moisture (weaker or
          warmer acid) raises the minimum; a drier target raises it too.
        - **What it does not do.** It says nothing about whether the
          packing is wet. A tower can be above the separation minimum
          and still dry out in patches.
        - **Check.** In the default case the equilibrium moisture at
          the top is 0.13 ppm by mole against an inlet of 13,641 ppm by
          mole: the equilibrium floor sits far below the inlet, so the
          separation minimum is far below the operating R_LG = 8.0.
          The separation is equilibrium-easy here; the minimum does
          not bind.

        **Wetting minimum, L_wet,min.**

        - **What it is.** The smallest liquid load that wets the
          packing properly. Below it, dry patches appear, the effective
          wetted area falls, and the transfer rate drops even though
          the acid is strong enough.
        - **Why it matters.** It is the floor for the acid rate from
          the packing's point of view, and in this tower it binds
          before the separation minimum does.
        - **Equation.** Liquid load = M / S, with M the mixed-acid
          mass flow and S the column cross-section; the load must stay
          above the minimum wetting rate for the packing (order
          1 m3 m-2 h-1 for random packings).
        - **What changes it.** A smaller column, a larger acid rate, or
          a packing that wets easily all raise the load or lower the
          minimum.
        - **What it does not do.** Wetting more than the minimum does
          not keep improving the transfer rate without limit: once the
          packing is fully wet, extra liquid adds little.
        - **Check.** Default case: M = 40,000 kg h-1 over
          S = 0.503 m2 gives about 43 m3 m-2 h-1, far above the
          minimum wetting rate. Lowering R_LG toward about 0.2 would
          bring the load down to about 1 m3 m-2 h-1, where wetting
          becomes the binding minimum.
        """
    )
    return (theory_4,)


@app.cell
def _(mo, theory_1, theory_2, theory_3, theory_4):
    theory_tab = mo.vstack([theory_1, theory_2, theory_3, theory_4])
    return (theory_tab,)


# ----------------------------------------------------------------------- code
@app.cell
def _(CaseInputs, mo, solve_case):
    _default = solve_case(CaseInputs(n_steps=80))
    code_md = mo.md(
        f"""
        ## Code

        The model is one Python module, `model.py`, inlined into this
        notebook by `build_notebook.py` (the notebook is the generated
        variant; `model.py` is the source of truth). Every function is
        listed below with what it does. The notebook itself is
        `chlorine-drying-tower.py`; the exported site is
        `export/chlorine-drying-tower.html`.

        | Function | What it does |
        |---|---|
        | `p_sat_water_Pa(T)` | Saturation pressure of pure water (Buck 1981), checked against NIST |
        | `p_star_water_Pa(w, T)` | Equilibrium water pressure over acid, EPA Table 1a, bilinear in log10(p) |
        | `acid_density_kg_m3`, `acid_viscosity_Pa_s`, `acid_cp_J_kg_K` | Acid properties by strength |
        | `acid_enthalpy_J_kg(w, T)` | Solution enthalpy including the heat of mixing (illustrative fit) |
        | `onda_wetted_area`, `onda_kG_m_s` | Onda (1968) wetted area and gas coefficient; wetting enters once, through the wetted area |
        | `gpdc_flooding` | Leva/Eckert flooding load |
        | `ergun_dp_per_m` | Ergun pressure drop per metre, irrigated-bed factor |
        | `_column_once` | One upward integration of moisture, strength and temperature along z |
        | `solve` | Loop solver: successive substitution on w_B with an inner shooting solve on T_B |
        | `solve_case` | `solve` plus the inlet flooding velocity for display |
        | `fill_flooding` | Inlet flooding velocity from the inlet state |

        **Failure classes.** `InfeasibleStreamBalance` (a stream
        balance cannot close, for example a negative purge),
        `PropertyOutsideRange` (a property is requested outside its
        supported range, for example acid below 60% or above 98%, or
        temperature outside 0–40 deg C), `SolverDidNotConverge` (the
        loop iteration did not settle). On a failure the page shows
        the failure class and message and no result.

        ### Worked trace (default case, 80 steps)

        1. Inlet: saturation pressure at 15.00 deg C is 1,705.2 Pa;
           y_w,in = 1,705.2 / 125,000 = 13,641 ppm by mole.
        2. Loop: mixed acid w_M = {_default.w_M * 100:.3f}%, bottom
           acid w_B = {_default.w_B * 100:.3f}%; fresh acid
           F = {_default.F_kg_h:,.0f} kg h-1, return
           R = {_default.R_kg_h:,.0f} kg h-1, mixed
           M = {_default.M_kg_h:,.0f} kg h-1.
        3. Column: water transferred
           {_default.W_trans_kg_h:.2f} kg h-1; outlet
           {_default.ppm_mol_out:.2f} ppm by mole =
           {_default.ppm_mass_out:.2f} ppm by mass.
        4. Transfer: N_OG = {_default.N_OG:.3f},
           H_OG,eff = {_default.H_OG_eff_m:.4f} m; mean wetted area
           {_default.a_eff_m2_m3:.1f} m2 m-3, mean K_y a =
           {_default.K_y_a_mol_m3_s:.0f} mol m-3 s-1.
        5. Hydraulics: pressure drop {_default.delta_P_Pa:.1f} Pa;
           maximum flooding fraction {_default.f_flood_max:.3f} at
           z = {_default.f_flood_z_m:.2f} m.
        6. Energy: bottom acid {_default.T_B_C:.2f} deg C, cooler
           outlet {_default.T_cool_out_C:.2f} deg C, cooler duty
           {_default.Q_cool_W / 1000:.2f} kW.
        7. Residuals: water balance
           {_default.residuals["water_balance_kg_h"]:.2e} kg h-1,
           acid balance
           {_default.residuals["acid_balance_kg_h"]:.2e} kg h-1,
           mixer mass
           {_default.residuals["mixer_mass_kg_h"]:.2e} kg h-1.

        The full hand-checkable worked case is
        `worked_reference_case.pdf` in the project folder.
        """
    )
    return (code_md,)


@app.cell
def _(mo):
    # Link shown at the very bottom of the Code tab, below the
    # listings. Same target as the links at the end of each listing.
    back_to_top_md = mo.md(
        """
        [Back to top ↑](#tabs-top)
        """
    )
    return (back_to_top_md,)


# -------------------------------------------- code listings (generated)
__CODE_JUMP__
__CODE_JUMP_DISPLAY__
__CODE_LISTINGS__


@app.cell
def _(back_to_top_md, code_jump_box, code_jump_display, code_listings,
      code_md, mo):
    code_tab = mo.vstack([code_md, code_jump_box, code_jump_display])
    return (code_tab,)


# ----------------------------------------------------------------- references
@app.cell
def _(mo):
    refs_md = mo.md(
        """
        ## References

        Every number the model uses traces to one of these sources.
        Status is stated per source; nothing is fitted to the outlet
        target.

        1. **Buck, A. L. (1981).** New equations for computing vapor
           pressure and enhancement factor. *Journal of Applied
           Meteorology*, 20(12), 1527–1532. Saturation pressure of
           pure water; checked against the NIST WebBook value 1.704 kPa
           at 288.15 K.
        2. **National Institute of Standards and Technology, Chemistry
           WebBook.** Water saturation pressure. Value used:
           1.704 kPa at 288.15 K (15.00 deg C).
           https://webbook.nist.gov/
        3. **US Environmental Protection Agency, EPA-745-R-97-007,
           Appendix 1, Table 1a.** Total vapour pressure over aqueous
           sulfuric acid, 20–100 wt%, 32–572 deg F; values used at
           0–40 deg C. https://www.epa.gov/sites/default/files/2016-02/documents/1998_sulfuric.pdf
        4. **Onda, K., Takeuchi, H., and Okumoto, Y. (1968).** Mass
           transfer coefficients between gas and liquid phases in
           packed columns. *Journal of Chemical Engineering of Japan*,
           1(1), 56–62. Gas coefficient and wetted area for random
           packings. Status: sourced but extrapolated — the correlation
           was fitted for water and organic liquids, and concentrated
           acid at about 24 mPa s lies outside its correlated viscosity
           range, so the coefficient and the outlet are labelled
           illustrative for the mass-transfer rate.
        5. **Leva, M., and Eckert, J. S.** Generalised pressure drop
           correlation (GPDC) for packed towers; flooding capacity fit
           ln Y_flood = -2.25 - 0.65 ln F_LV - 0.06 (ln F_LV)^2, as in
           Perry's Chemical Engineers' Handbook, Section 14.
        6. **Ergun, S. (1952).** Fluid flow through packed columns.
           *Chemical Engineering Progress*, 48(2), 89–94. Pressure-drop
           equation used for the pressure profile.
        7. **Felder, R. M., and Rousseau, R. W.** *Elementary
           Principles of Chemical Processes*, enthalpy–concentration
           data for aqueous sulfuric acid (Fig. 8.5-1 / B.11). Context
           for the enthalpy model; the model itself is fitted to two
           secondary anchors and is labelled illustrative.
        8. **Krebs Swiss.** Chlorine gas drying (process context
           only), not as a check on a single-tower case.
           http://krebs-swiss.com/cl2drpi.htm
        9. **Hagbarth, P. O. (1967).** Method of drying moisture
           bearing chlorine gas, US Patent 3,308,606. Three-tower
           battery, about one twentieth of bottom acid withdrawn,
           nineteen twentieths returned. Context for the purge-fraction
           order of magnitude.
        """
    )
    return (refs_md,)


@app.cell
def _(mo, refs_md):
    refs_tab = mo.vstack([refs_md])
    return (refs_tab,)


@app.cell
def _(mo, sim, sim_error):
    # KPI row, in the style of the reference site: four large live
    # numbers above the tabs. It stays visible on every tab, like the
    # sidebar.
    if sim is None:
        _kpi = [
            ("—", "Outlet moisture"),
            ("—", "Transfer units N_OG"),
            ("—", "Maximum flooding fraction"),
            ("—", "Pressure drop"),
        ]
        _kpi_note = "The case did not solve; no KPI values are shown."
    else:
        _pass = "passes" if sim.target_pass else "does not pass"
        _kpi = [
            (f"{sim.ppm_mol_out:.0f} ppm by mole",
             f"Outlet moisture — {sim.ppm_mass_out:.1f} ppm by mass; "
             f"{_pass} the 150 ppm by mass target"),
            (f"{sim.N_OG:.3f}",
             "Overall gas-phase transfer units N_OG"),
            (f"{sim.f_flood_max:.3f}",
             "Maximum flooding fraction, "
             f"at z = {sim.f_flood_z_m:.2f} m"),
            (f"{sim.delta_P_Pa:.0f} Pa", "Pressure drop across the bed"),
        ]
        _kpi_note = ""
    _cards = "".join(
        '<div class="kpi-card" style="flex:1 1 160px;min-width:140px;">'
        f'<div style="font-size:26px;font-weight:700;color:#1E293B;'
        f'line-height:1.15;white-space:nowrap;">{value}</div>'
        f'<div style="font-size:12px;color:#64748B;">{caption}</div>'
        "</div>"
        for value, caption in _kpi
    )
    kpi_html = mo.Html(
        '<div style="display:flex;flex-wrap:wrap;gap:16px 24px;'
        'padding:4px 0 14px;border-bottom:1px solid #E2E8F0;">'
        f"{_cards}</div>"
        + (f'<p style="font-size:12px;color:#64748B;">{_kpi_note}</p>'
           if _kpi_note else "")
    )
    kpi_html
    return (kpi_html,)


# ----------------------------------------------------------------------- tabs
@app.cell
def _(code_tab, geo_tab, mo, refs_tab, sim_tab, theory_tab):
    tabs = mo.ui.tabs({
        "Simulator": sim_tab,
        "Geometry": geo_tab,
        "Theory": theory_tab,
        "Code": code_tab,
        "References": refs_tab,
    })
    return (tabs,)


@app.cell
def _(mo):
    # Anchor for the Code tab's "Back to top" links. Fragment links
    # cannot target anything inside the tabs widget (the tab panels
    # live in the shadow DOM of <marimo-tabs>, which fragment
    # navigation cannot reach), so the target must be an element in
    # the light DOM. This span sits immediately before the tabs
    # widget, so clicking a "Back to top" link lands with the tab
    # bar in view and the Simulator tab one click away. (An earlier
    # version pointed at a span at the top of the page; in the
    # exported page the tab bar sits far below that point — below
    # the KPI row and the long run of visible code cells — so that
    # target did not bring the tab bar into view.) The span is empty
    # and renders nothing.
    tabs_top = mo.Html('<span id="tabs-top"></span>')
    tabs_top
    return (tabs_top,)


@app.cell
def _(tabs):
    tabs
    return


if __name__ == "__main__":
    app.run()
