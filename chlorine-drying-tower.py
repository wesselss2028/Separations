# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "marimo>=0.26.0",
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
        "gas": "#0F766E",        # teal: chlorine gas, moisture
        "acid": "#B45309",       # amber: sulfuric acid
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


@app.cell
def _():
    # Reference model, inlined from model.py by build_notebook.py.
    # model.py is the source of truth; do not edit this cell by hand.
    # Chlorine drying tower — reference model (Python only)


    import math
    from dataclasses import dataclass, field

    import numpy as np
    from scipy.optimize import brentq

    # ---------------------------------------------------------------- constants
    R_GAS = 8.314462618  # J mol-1 K-1, gas constant
    M_CL2 = 70.906e-3  # kg mol-1, molar mass of chlorine
    M_H2O = 18.015e-3  # kg mol-1, molar mass of water
    M_H2SO4 = 98.079e-3  # kg mol-1, molar mass of sulfuric acid
    G_GRAV = 9.80665  # m s-2
    T_REF = 298.15  # K, enthalpy reference temperature (25.00 deg C)

    # Proposed course target (confirmed): 12.5 ppm by mass.
    TARGET_PPM_MASS = 12.5
    # 12.5 ppm by mass corresponds to 49.2 ppm by mole for trace water in
    # chlorine; the conversion is computed in code, not asserted.
    TARGET_PPM_MOL = 49.2


    class ModelError(Exception):
        """Base class for model failures. No result is returned."""


    class InfeasibleStreamBalance(ModelError):
        """A calculated stream flow is non-positive, a composition leaves
        [0, 1], or the mixer/loop balances cannot be satisfied."""


    class PropertyOutsideRange(ModelError):
        """A temperature, pressure or composition lies outside a property
        correlation's stated supported range."""


    class SolverDidNotConverge(ModelError):
        """Residuals stayed above tolerance after the maximum iterations,
        or a shooting bracket produced no sign change."""


    # ---------------------------------------------------------------- packings
    # Typical packing data (Perry's Chemical Engineers' Handbook, packing
    # vendor tables). Status: assumed/typical; verify against a vendor sheet
    # before plant use. a_p is geometric area, d_p is nominal size,
    # eps is void fraction, Fp is the packing factor, sigma_c is the
    # critical surface tension of the packing material.
    PACKINGS = {
        "raschig_25_ceramic": {
            "label": "25 mm ceramic Raschig rings",
            "a_p": 190.0, "d_p": 0.025, "eps": 0.73, "Fp": 480.0,
            "sigma_c": 0.061, "status": "assumed/typical",
        },
        "pall_25_pp": {
            "label": "25 mm polypropylene Pall rings",
            "a_p": 205.0, "d_p": 0.025, "eps": 0.90, "Fp": 195.0,
            "sigma_c": 0.033, "status": "assumed/typical",
        },
    }


    @dataclass
    class CaseInputs:
        """One independent set of inputs. Every field is a user-set input,
        a fixed assumption, or a value with a stated status; no field is
        calculated from another input in this dataclass."""

        G_dry_mass_kg_h: float = 5000.0  # assumed nominal stream
        T_g_in_C: float = 15.00  # input in deg C, converted to 288.15 K
        P_base_kPa: float = 125.0
        phi_in: float = 1.00
        w_F: float = 0.98
        R_LG: float = 8.0  # M_mass / G_dry_mass, kg kg-1, single definition
        f_purge: float = 0.05
        T_M_C: float = 20.00  # input in deg C, converted to 293.15 K
        T_F_C: float = 20.00
        Z_m: float = 1.00  # assumed teaching value; adjustable on Geometry page
        D_m: float = 0.80  # assumed teaching value; adjustable on Geometry page
        packing: str = "raschig_25_ceramic"
        n_steps: int = 200


    @dataclass
    class CaseResult:
        """Calculated quantities for one case. Flows are in kg h-1 unless
        stated; mole fractions are dimensionless."""

        inputs: CaseInputs
        y_w_in: float
        y_w_out: float
        ppm_mol_out: float
        ppm_mass_out: float
        dew_point_C: object  # float, or the string "below 0 deg C"
        target_pass: bool
        margin_ppm_mass: float
        w_M: float
        w_B: float
        F_kg_h: float
        R_kg_h: float
        M_kg_h: float
        B_kg_h: float
        Q_kg_h: float
        W_trans_kg_h: float
        T_B_C: float
        T_cool_out_C: float
        Q_cool_W: float
        heating_required: bool
        N_OG: float
        H_OG_eff_m: float
        delta_P_Pa: float
        P_top_kPa: float
        f_flood_max: float
        f_flood_z_m: float
        u_g_m_s: float
        u_flood_m_s: float
        a_eff_m2_m3: float
        K_y_a_mol_m3_s: float
        wetting_fraction: float
        z_m: np.ndarray
        y_w: np.ndarray
        y_star: np.ndarray
        w_acid: np.ndarray
        T_C: np.ndarray
        P_kPa: np.ndarray
        driving_force_ppm: np.ndarray
        residuals: dict = field(default_factory=dict)
        status: dict = field(default_factory=dict)


    # ---------------------------------------------------------------- properties
    def p_sat_water_Pa(T_K: float) -> float:
        """Saturation pressure of pure water, Pa, from the Buck (1981)
        equation. Verified against the NIST WebBook value 1.704 kPa at
        288.15 K (15.00 deg C); agreement is within 0.5% (see tests)."""
        T_C = T_K - 273.15
        if T_C < -20.0 or T_C > 60.0:
            raise PropertyOutsideRange(
                f"Buck equation used outside -20 to 60 deg C: {T_C:.2f} deg C")
        # Buck 1981, over liquid water, T_C > 0 deg C form; result in hPa.
        p_hPa = 6.1121 * math.exp(
            (18.678 - T_C / 234.5) * (T_C / (257.14 + T_C)))
        return p_hPa * 100.0


    def ppm_mol_to_mass(y_ppm_mol: float) -> float:
        """Convert a trace water mole fraction (ppm by mole) to ppm by mass
        in an otherwise chlorine stream."""
        y = y_ppm_mol * 1e-6
        w_mass = y * M_H2O / (y * M_H2O + (1.0 - y) * M_CL2)
        return w_mass * 1e6


    def ppm_mass_to_mol(w_ppm_mass: float) -> float:
        """Convert a trace water mass fraction (ppm by mass) to ppm by mole
        in an otherwise chlorine stream."""
        w = w_ppm_mass * 1e-6
        y = w * M_CL2 / (M_H2O + w * (M_CL2 - M_H2O))
        return y * 1e6


    # EPA Table 1a total vapour pressure (bar) over aqueous sulfuric acid.
    # Source: US EPA, EPA-745-R-97-007 (Nov 1997, updated Mar 1998),
    # Appendix 1, Table 1a. Rows are temperature in deg F; the parenthesised
    # values are total vapour pressure. Total pressure is used as the water
    # partial pressure: below 80% acid the vapour is essentially water
    # (EPA text), and at 98% the acid partial pressure is about 18% of the
    # total, so using the total overestimates p_star by at most about 20%
    # at 98% (conservative for drying). Temperatures: 32/68/104/140 deg F
    # = 0/20/40/60 deg C.
    _EPA_T_C = np.array([0.0, 20.0, 40.0, 60.0])
    _EPA_W = np.array([0.20, 0.40, 0.60, 0.80, 0.98])
    _EPA_P_BAR = np.array([
        [0.534e-2, 0.326e-2, 0.836e-3, 0.197e-4, 0.117e-7],
        [0.205e-1, 0.130e-1, 0.367e-2, 0.115e-3, 0.121e-6],
        [0.649e-1, 0.427e-1, 0.131e-1, 0.531e-3, 0.914e-6],
        [0.175, 0.119, 0.395e-1, 0.204e-2, 0.538e-5],
    ])
    _EPA_LOG10_P_BAR = np.log10(_EPA_P_BAR)


    def p_star_water_Pa(w: float, T_K: float) -> float:
        """Equilibrium partial pressure of water over sulfuric acid, Pa.

        Bilinear interpolation of log10(total pressure) in (w, T) on the
        EPA Table 1a grid. Supported range: w in [0.60, 0.98],
        T in [273.15, 313.15] K (0 to 40 deg C). Outside the range the
        function raises PropertyOutsideRange; it never extrapolates."""
        if not (0.60 <= w <= 0.98):
            raise PropertyOutsideRange(
                f"acid mass fraction {w:.4f} outside EPA Table 1a range "
                "0.60 to 0.98")
        T_C = T_K - 273.15
        if not (0.0 <= T_C <= 40.0):
            raise PropertyOutsideRange(
                f"temperature {T_C:.2f} deg C outside EPA Table 1a range "
                "0 to 40 deg C")
        # Bilinear interpolation on log10(p/bar).
        iw = int(np.searchsorted(_EPA_W, w) - 1)
        iw = min(max(iw, 0), len(_EPA_W) - 2)
        it = int(np.searchsorted(_EPA_T_C, T_C) - 1)
        it = min(max(it, 0), len(_EPA_T_C) - 2)
        fw = (w - _EPA_W[iw]) / (_EPA_W[iw + 1] - _EPA_W[iw])
        ft = (T_C - _EPA_T_C[it]) / (_EPA_T_C[it + 1] - _EPA_T_C[it])
        logp = ((1 - fw) * (1 - ft) * _EPA_LOG10_P_BAR[it, iw]
                + fw * (1 - ft) * _EPA_LOG10_P_BAR[it, iw + 1]
                + (1 - fw) * ft * _EPA_LOG10_P_BAR[it + 1, iw]
                + fw * ft * _EPA_LOG10_P_BAR[it + 1, iw + 1])
        return (10.0 ** logp) * 1e5  # bar -> Pa


    def acid_density_kg_m3(w: float) -> float:
        """Approximate density of sulfuric-acid solution, kg m-3.
        Linear fit, status assumed; 1833 kg m-3 at w = 0.98."""
        return 1020.0 + 830.0 * w


    def acid_viscosity_Pa_s(w: float) -> float:
        """Approximate dynamic viscosity of sulfuric-acid solution, Pa s.
        Status assumed; 0.023 Pa s at w = 0.98, 20 deg C."""
        return 1.0e-3 * math.exp(3.2 * w)


    def acid_cp_J_kg_K(w: float) -> float:
        """Approximate specific heat capacity of solution, J kg-1 K-1.
        Status assumed; 1436 J kg-1 K-1 at w = 0.98."""
        return (4.18 - 2.80 * w) * 1000.0


    def acid_sigma_N_m() -> float:
        """Surface tension of concentrated sulfuric acid, N m-1.
        Status assumed, constant over the teaching range."""
        return 0.055


    def h_mix_kJ_kg(w: float) -> float:
        """Enthalpy of mixing of sulfuric-acid solution, kJ kg-1 of
        solution, relative to pure liquid H2SO4 and pure liquid water at
        298.15 K. Form h_mix = -1110 * w * (1-w)**0.5. Anchors (secondary
        sources, status illustrative): diluting 98% acid to 93% releases
        about 120 kJ kg-1 of solution; this model gives 105 kJ kg-1.
        Diluting 98% acid to 50% releases about 334 kJ kg-1; this model
        gives 239 kJ kg-1. The model is used identically in the column
        and in the mixer, so heat is counted once."""
        return -1110.0 * w * math.sqrt(max(0.0, 1.0 - w))


    def acid_enthalpy_J_kg(w: float, T_K: float) -> float:
        """Specific enthalpy of an acid solution, J kg-1, reference pure
        liquid H2SO4 and pure liquid water at 298.15 K."""
        return (acid_cp_J_kg_K(w) * (T_K - T_REF)
                + h_mix_kJ_kg(w) * 1000.0)


    def h_fg_water_J_kg(T_K: float) -> float:
        """Latent heat of vaporisation of water, J kg-1."""
        return (2501.0 - 2.43 * (T_K - 273.15)) * 1000.0


    def gas_molar_mass_kg_mol(y_w: float) -> float:
        """Mean molar mass of the wet gas, kg mol-1."""
        return (1.0 - y_w) * M_CL2 + y_w * M_H2O


    def gas_cp_molar_J_mol_K(y_w: float) -> float:
        """Molar heat capacity of the wet gas, J mol-1 K-1. Chlorine
        33.9 J mol-1 K-1, water vapour 33.6 J mol-1 K-1 (approx., constant)."""
        return (1.0 - y_w) * 33.9 + y_w * 33.6


    # ---------------------------------------------------------------- Onda (1968)
    def onda_wetted_area(a_p: float, d_p: float, sigma_c: float,
                         rho_L: float, mu_L: float, u_L: float) -> float:
        """Effective wetted area per packed volume, m2 m-3 (Onda et al. 1968,
        as given in Kooijman and Taylor, The ChemSep Book, ch. 18).
        a_w/a_p = 1 - exp[-1.45 (sigma_c/sigma)^0.75 Re_L^0.1 Fr_L^-0.05
        We_L^0.2]. Wetting enters the model once, here. u_L is the
        superficial liquid velocity, m s-1."""
        sigma_L = acid_sigma_N_m()
        Re_L = rho_L * u_L / (mu_L * a_p) if u_L > 0 else 0.0
        Fr_L = a_p * u_L ** 2 / G_GRAV if u_L > 0 else 0.0
        We_L = rho_L * u_L ** 2 / (a_p * sigma_L) if u_L > 0 else 0.0
        if Re_L <= 0 or Fr_L <= 0 or We_L <= 0:
            return 0.0
        exponent = (-1.45 * (sigma_c / sigma_L) ** 0.75
                    * Re_L ** 0.1 * Fr_L ** -0.05 * We_L ** 0.2)
        frac = 1.0 - math.exp(exponent)
        return min(max(frac, 0.0), 0.99) * a_p


    def onda_kG_m_s(a_p: float, d_p: float, rho_G: float, mu_G: float,
                    u_G: float, D_G: float) -> float:
        """Gas-phase mass-transfer coefficient, m s-1 (Onda et al. 1968).
        k_G = A Re_G^0.7 Sc_G^(1/3) (a_p D_G) (a_p d_p)^-2, A = 5.23 for
        d_p >= 0.012 m. Re_G = rho_G u_G / (mu_G a_p),
        Sc_G = mu_G / (rho_G D_G). u_G is the superficial gas velocity."""
        A = 5.23 if d_p >= 0.012 else 2.00
        Re_G = rho_G * u_G / (mu_G * a_p)
        Sc_G = mu_G / (rho_G * D_G)
        return (A * Re_G ** 0.7 * Sc_G ** (1.0 / 3.0)
                * (a_p * D_G) * (a_p * d_p) ** -2.0)


    # ---------------------------------------------------------------- hydraulics
    def gpdc_flooding(inp: CaseInputs, rho_G: float, rho_L: float,
                      mu_L: float, G_mass_kg_s: float,
                      L_mass_kg_s: float) -> tuple[float, float]:
        """Flooding velocity from the Leva/Eckert generalised pressure
        drop correlation (GPDC). Flow parameter
        F_LV = (L/G) * sqrt(rho_G / (rho_L - rho_G)); flooding capacity
        ln Y_flood = -2.25 - 0.65 ln F_LV - 0.06 (ln F_LV)^2;
        u_flood = sqrt(Y_flood g (rho_L - rho_G) /
        (Fp (mu_L,cP)^0.1 rho_G)). The viscosity term uses mu_L in
        centipoise (numerical value), i.e. (mu_L / 1 mPa s)^0.1, the
        Perry GPDC form; this choice is stated so the test is
        reproducible. Returns (u_flood, F_LV)."""
        pack = PACKINGS[inp.packing]
        Fp = pack["Fp"]
        if L_mass_kg_s <= 0 or G_mass_kg_s <= 0:
            raise InfeasibleStreamBalance("gas or liquid mass flow is not positive")
        F_LV = (L_mass_kg_s / G_mass_kg_s) * math.sqrt(
            rho_G / max(rho_L - rho_G, 1.0))
        ln_flv = math.log(F_LV)
        ln_Y = -2.25 - 0.65 * ln_flv - 0.06 * ln_flv ** 2
        Y_flood = math.exp(ln_Y)
        mu_cP = mu_L / 1.0e-3
        u_flood = math.sqrt(Y_flood * G_GRAV * (rho_L - rho_G)
                            / (Fp * mu_cP ** 0.1 * rho_G))
        return u_flood, F_LV


    def ergun_dp_per_m(u_G: float, rho_G: float, mu_G: float,
                       eps: float, d_p: float, holdup: float) -> float:
        """Pressure drop per metre, Pa m-1, Ergun equation for the dry bed
        multiplied by an irrigated-bed factor (1 + 10 * holdup). The factor
        is a simplified teaching estimate, status assumed; the flooding
        fraction (GPDC) is the hydraulic indicator used for assessment,
        not this pressure drop. holdup is the liquid holdup fraction."""
        if u_G <= 0:
            return 0.0
        viscous = (150.0 * (1 - eps) ** 2 / eps ** 3
                   * mu_G * u_G / d_p ** 2)
        inertial = (1.75 * (1 - eps) / eps ** 3
                    * rho_G * u_G ** 2 / d_p)
        return (viscous + inertial) * (1.0 + 10.0 * holdup)


    # ---------------------------------------------------------------- solver
    def _validate(inp: CaseInputs) -> None:
        if inp.G_dry_mass_kg_h <= 0:
            raise InfeasibleStreamBalance("dry chlorine flow must be positive")
        if not (0.0 < inp.phi_in <= 1.0):
            raise PropertyOutsideRange("relative saturation must lie in (0, 1]")
        if not (0.60 <= inp.w_F <= 0.99):
            raise PropertyOutsideRange("fresh-acid mass fraction outside 0.60-0.99")
        if not (0.0 < inp.f_purge < 0.5):
            raise InfeasibleStreamBalance("purge fraction must lie in (0, 0.5)")
        if inp.R_LG <= 0:
            raise InfeasibleStreamBalance("liquid-to-gas ratio must be positive")
        if inp.Z_m <= 0 or inp.D_m <= 0:
            raise InfeasibleStreamBalance("packed height and diameter must be positive")
        if inp.packing not in PACKINGS:
            raise PropertyOutsideRange(f"unknown packing {inp.packing!r}")
        if inp.n_steps < 20:
            raise InfeasibleStreamBalance("at least 20 integration steps are required")
        T_g_in_K = inp.T_g_in_C + 273.15
        T_M_K = inp.T_M_C + 273.15
        if not (273.15 <= T_g_in_K <= 313.15):
            raise PropertyOutsideRange("inlet gas temperature outside 0-40 deg C")
        if not (273.15 <= T_M_K <= 313.15):
            raise PropertyOutsideRange("mixed-acid temperature outside 0-40 deg C")


    def _column_once(inp: CaseInputs, w_B: float, T_B_K: float, w_M: float,
                     M_kg_h: float, N_w_in_mol_s: float, G_dry_mol_s: float,
                     P_base_Pa: float, T_g_in_K: float,
                     force_y_star_zero: bool = False) -> dict:
        """Integrate the column once, bottom (z = 0) to top (z = Z).

        Given bottom acid (w_B, T_B) and mixed acid (w_M, T_M is checked
        at the top, not imposed here), integrate gas water flow, liquid
        water flow, single temperature T(z) and pressure P(z). Temperature
        at each step follows from the adiabatic combined-enthalpy invariant
        F(z) = gas enthalpy flow upward - liquid enthalpy flow downward,
        which is constant along the adiabatic packing. The caller shoots
        on T_B so that the computed T(Z) equals T_M.

        Returns profiles and the top state. Raises PropertyOutsideRange
        if a local (w, T) leaves the EPA table range."""
        pack = PACKINGS[inp.packing]
        a_p, d_p, eps = pack["a_p"], pack["d_p"], pack["eps"]
        S = math.pi * inp.D_m ** 2 / 4.0
        dz = inp.Z_m / inp.n_steps
        M_kg_s = M_kg_h / 3600.0
        # Acid mass flow is constant along the bed (no acid transfer).
        A_kg_s = M_kg_h * w_M / 3600.0
        # Liquid water flow at the bottom, kg s-1, from w_B.
        B_kg_s = A_kg_s / w_B
        L_w_bottom_kg_s = B_kg_s - A_kg_s
        # Gas inlet.
        N_w = N_w_in_mol_s  # mol s-1 of water in the gas, at height z
        # Combined enthalpy invariant at the bottom, W (J s-1). Gas
        # enthalpy is per mole of wet gas; liquid enthalpy is per kg.
        # Reference states: liquid water and liquid H2SO4 at 298.15 K;
        # water vapour enthalpy includes h_fg at the local temperature.
        def gas_enthalpy_flow(N_w_v: float, T_K: float, P_Pa: float) -> float:
            y = N_w_v / (G_dry_mol_s + N_w_v)
            h_cl2 = 33.9 * (T_K - T_REF)  # J mol-1
            h_wvap = (h_fg_water_J_kg(T_K) * M_H2O
                      + 33.6 * (T_K - T_REF))  # J mol-1
            return (G_dry_mol_s * h_cl2 + N_w_v * h_wvap)

        def liquid_enthalpy_flow(L_w_kg_s: float, T_K: float) -> float:
            L_tot = A_kg_s + L_w_kg_s
            w_loc = A_kg_s / L_tot if L_tot > 0 else w_B
            return L_tot * acid_enthalpy_J_kg(w_loc, T_K)

        # Bottom invariant: F = gas up - liquid down.
        F_invariant = (gas_enthalpy_flow(N_w, T_g_in_K, P_base_Pa)
                       - liquid_enthalpy_flow(L_w_bottom_kg_s, T_B_K))
        # Profiles.
        z = np.zeros(inp.n_steps + 1)
        y_w_arr = np.zeros(inp.n_steps + 1)
        y_star_arr = np.zeros(inp.n_steps + 1)
        w_arr = np.zeros(inp.n_steps + 1)
        T_arr = np.zeros(inp.n_steps + 1)
        P_arr = np.zeros(inp.n_steps + 1)
        drive_arr = np.zeros(inp.n_steps + 1)
        Kya_arr = np.zeros(inp.n_steps + 1)
        aeff_arr = np.zeros(inp.n_steps + 1)
        P_Pa = P_base_Pa
        T_K = T_B_K
        N_OG = 0.0
        delta_P_total = 0.0
        f_flood_max = 0.0
        f_flood_z = 0.0
        for i in range(inp.n_steps + 1):
            z[i] = i * dz
            y = N_w / (G_dry_mol_s + N_w)
            L_w_kg_s = L_w_bottom_kg_s - (N_w_in_mol_s - N_w) * M_H2O
            L_tot_kg_s = A_kg_s + L_w_kg_s
            w_loc = A_kg_s / L_tot_kg_s
            if not (0.60 <= w_loc <= 0.99):
                raise PropertyOutsideRange(
                    f"local acid mass fraction {w_loc:.4f} outside 0.60-0.99 "
                    f"at z = {z[i]:.2f} m")
            if force_y_star_zero:
                y_star = 0.0
            else:
                p_star = p_star_water_Pa(w_loc, T_K)
                y_star = p_star / P_Pa
            # Local gas properties and Onda coefficient.
            M_avg = gas_molar_mass_kg_mol(y)
            rho_G = P_Pa * M_avg / (R_GAS * T_K)
            mu_G = 1.37e-5
            G_total_mol_s = G_dry_mol_s + N_w
            V_dot = G_total_mol_s * R_GAS * T_K / P_Pa
            u_G = V_dot / S
            D_G = 1.2e-5 * (T_K / 293.15) ** 1.75 * (125000.0 / P_Pa)
            rho_L = acid_density_kg_m3(w_loc)
            mu_L = acid_viscosity_Pa_s(w_loc)
            # Liquid superficial velocity from the local total liquid flow.
            u_L = (L_tot_kg_s / rho_L) / S
            a_eff = onda_wetted_area(a_p, d_p, pack["sigma_c"],
                                     rho_L, mu_L, u_L)
            k_G = onda_kG_m_s(a_p, d_p, rho_G, mu_G, u_G, D_G)
            K_y = k_G * P_Pa / (R_GAS * T_K)  # mol m-2 s-1
            K_y_a = K_y * a_eff  # mol m-3 s-1
            # Flooding (GPDC) at this height.
            G_mass_kg_s = G_total_mol_s * M_avg
            L_mass_kg_s = L_tot_kg_s
            u_flood, _ = gpdc_flooding(inp, rho_G, rho_L, mu_L,
                                       G_mass_kg_s, L_mass_kg_s)
            f_flood = u_G / u_flood if u_flood > 0 else float("inf")
            if f_flood > f_flood_max:
                f_flood_max, f_flood_z = f_flood, z[i]
            y_w_arr[i] = y
            y_star_arr[i] = y_star
            w_arr[i] = w_loc
            T_arr[i] = T_K
            P_arr[i] = P_Pa
            drive_arr[i] = max(y - y_star, 0.0)
            Kya_arr[i] = K_y_a
            aeff_arr[i] = a_eff
            if i == inp.n_steps:
                break
            # Transfer over the next step. The step is integrated exactly
            # for constant local coefficient and equilibrium value:
            # dN_w/dz = -K_y a S (y - y_star) with N_w = G_dry y/(1-y)
            # gives dy/dz = -(K_y a S/G_dry)(1-y)^2 (y - y_star), hence
            # y_new = y_star + (y - y_star) exp(-alpha) with
            # alpha = K_y a S dz (1-y)^2 / G_dry. An explicit Euler step
            # was tested and rejected: it gave a 42% spread in outlet
            # moisture between 80 and 400 steps at fixed N_OG. The
            # exponential step makes the outlet grid-converged (see tests).
            # The NTU increment for the step is alpha itself.
            drive = y - y_star
            if drive <= 0.0:
                # No transfer; pinched at this height.
                N_w_new = N_w
            else:
                alpha = (K_y_a * S * dz / G_dry_mol_s) * (1.0 - y) ** 2
                y_new = y_star + drive * math.exp(-alpha)
                N_w_new = G_dry_mol_s * y_new / (1.0 - y_new)
                N_OG += alpha
            # Pressure drop over the step (Ergun, irrigated).
            holdup = 0.06  # assumed liquid holdup fraction, teaching estimate
            dp = ergun_dp_per_m(u_G, rho_G, mu_G, eps, d_p, holdup) * dz
            P_new = P_Pa - dp
            delta_P_total += dp
            # Temperature at the next height from the adiabatic invariant:
            # find T such that gas enthalpy up - liquid enthalpy down
            # equals F_invariant, at the new flows. Solve by bisection on
            # [T_K - 5, T_K + 5] K (temperature changes by ~0.01 K per step).
            L_w_new = L_w_bottom_kg_s - (N_w_in_mol_s - N_w_new) * M_H2O

            def _f_of_T(T_try: float) -> float:
                return (gas_enthalpy_flow(N_w_new, T_try, P_new)
                        - liquid_enthalpy_flow(L_w_new, T_try) - F_invariant)

            lo, hi = T_K - 5.0, T_K + 5.0
            flo, fhi = _f_of_T(lo), _f_of_T(hi)
            if flo * fhi > 0:
                # Invariant cannot be met in the bracket: widen once.
                lo, hi = T_K - 20.0, T_K + 20.0
                flo, fhi = _f_of_T(lo), _f_of_T(hi)
                if flo * fhi > 0:
                    raise SolverDidNotConverge(
                        "adiabatic temperature solve failed at "
                        f"z = {z[i]:.2f} m")
            for _ in range(40):
                mid = 0.5 * (lo + hi)
                fmid = _f_of_T(mid)
                if fmid * flo <= 0:
                    hi = mid
                else:
                    lo, flo = mid, fmid
                if hi - lo < 1e-7:
                    break
            T_K = 0.5 * (lo + hi)
            N_w = N_w_new
            P_Pa = P_new
        return {
            "z": z, "y_w": y_w_arr, "y_star": y_star_arr, "w": w_arr,
            "T_K": T_arr, "P_Pa": P_arr, "drive": drive_arr,
            "K_y_a": Kya_arr, "a_eff": aeff_arr, "N_OG": N_OG,
            "N_w_out": N_w, "delta_P_Pa": delta_P_total,
            "f_flood_max": f_flood_max, "f_flood_z": f_flood_z,
            "T_top_K": T_arr[-1],
        }


    def solve(inp: CaseInputs, force_y_star_zero: bool = False) -> CaseResult:
        """Solve one case. Returns a CaseResult, or raises one of the
        three failure classes. The loop is solved by successive
        substitution on bottom-acid mass fraction w_B (damped), with an
        inner shooting solve on bottom temperature T_B so that the
        computed top temperature equals T_M."""
        _validate(inp)
        pack = PACKINGS[inp.packing]
        T_g_in_K = inp.T_g_in_C + 273.15
        T_M_K = inp.T_M_C + 273.15
        T_F_K = inp.T_F_C + 273.15
        P_base_Pa = inp.P_base_kPa * 1000.0
        # Inlet moisture from pure-water saturation (confirmed basis).
        p_sat = p_sat_water_Pa(T_g_in_K)
        y_w_in = inp.phi_in * p_sat / P_base_Pa
        G_dry_mol_s = (inp.G_dry_mass_kg_h / 3600.0) / M_CL2
        G_dry_mass_kg_s = inp.G_dry_mass_kg_h / 3600.0
        N_w_in = y_w_in / (1.0 - y_w_in) * G_dry_mol_s
        M_kg_h = inp.R_LG * inp.G_dry_mass_kg_h
        # Outer iteration on w_B. Start from fresh acid diluted slightly.
        w_B = inp.w_F - 0.01
        W_kg_h = (N_w_in * M_H2O * 3600.0) * 0.99  # initial guess: ~all water
        prof = None
        T_B_K = T_M_K + 1.0
        for outer in range(60):
            # Loop flows from the current w_B and W.
            B_kg_h = M_kg_h + W_kg_h
            Q_kg_h = inp.f_purge * B_kg_h
            F_kg_h = Q_kg_h * w_B / inp.w_F
            if F_kg_h <= 0:
                raise InfeasibleStreamBalance(
                    "calculated fresh-acid flow is not positive")
            R_kg_h = B_kg_h - Q_kg_h
            if R_kg_h <= 0:
                raise InfeasibleStreamBalance(
                    "calculated return-acid flow is not positive")
            # Note: R + F equals M only at the converged loop state (the
            # difference is the outer-loop residual, driven to zero below);
            # it is checked as a residual after convergence, not here.
            w_M = (R_kg_h * w_B + F_kg_h * inp.w_F) / M_kg_h
            if not (0.60 <= w_M <= 0.99):
                raise PropertyOutsideRange(
                    f"mixed-acid mass fraction {w_M:.4f} outside 0.60-0.99")
            # Inner shooting: find T_B so that T(Z) = T_M.
            def _top_minus_TM(T_B_try: float) -> float:
                p = _column_once(inp, w_B, T_B_try, w_M, M_kg_h,
                                 N_w_in, G_dry_mol_s, P_base_Pa, T_g_in_K,
                                 force_y_star_zero=force_y_star_zero)
                return p["T_top_K"] - T_M_K

            def _top_minus_TM_safe(T_B_try: float) -> float:
                # Shooting trials may step above the EPA table range; for
                # bracketing, a trial above the range counts as "top
                # temperature above T_M" (the function increases with
                # T_B). The final integration below is unwrapped, so a
                # genuinely out-of-range case still raises
                # PropertyOutsideRange.
                try:
                    return _top_minus_TM(T_B_try)
                except PropertyOutsideRange:
                    return 1.0e3

            # Bracket capped at 313.15 K (40.00 deg C), the top of the
            # EPA Table 1a range.
            lo, hi = T_M_K, min(T_M_K + 15.0, 313.15)
            flo, fhi = _top_minus_TM_safe(lo), _top_minus_TM_safe(hi)
            if flo * fhi > 0:
                raise SolverDidNotConverge(
                    "temperature shooting bracket has no sign change: "
                    f"g(T_M) = {flo:.3f} K, g(T_M + 15 K) = {fhi:.3f} K")
            T_B_K = brentq(_top_minus_TM_safe, lo, hi, xtol=1e-6, rtol=1e-8,
                            maxiter=60)
            prof = _column_once(inp, w_B, T_B_K, w_M, M_kg_h,
                                N_w_in, G_dry_mol_s, P_base_Pa, T_g_in_K,
                                force_y_star_zero=force_y_star_zero)
            # Water transferred in this column pass.
            W_new = (N_w_in - prof["N_w_out"]) * M_H2O * 3600.0
            B_new = M_kg_h + W_new
            Q_new = inp.f_purge * B_new
            if Q_new <= 0:
                raise InfeasibleStreamBalance("purge flow is not positive")
            # Loop water balance gives the updated w_B:
            # w_B = w_F * (1 - W / Q). See the worked reference case.
            w_B_new = inp.w_F * (1.0 - W_new / Q_new)
            if not (0.0 < w_B_new < 1.0):
                raise InfeasibleStreamBalance(
                    f"loop balance gives bottom-acid mass fraction "
                    f"{w_B_new:.4f}, outside (0, 1)")
            if not (w_B_new < inp.w_F):
                raise InfeasibleStreamBalance(
                    "bottom acid is not more dilute than fresh acid")
            dw = w_B_new - w_B
            dW = W_new - W_kg_h
            # Damped update.
            w_B = w_B + 0.5 * dw
            W_kg_h = W_kg_h + 0.5 * dW
            if abs(dw) < 1e-7 and abs(dW) < 1e-4:
                break
        else:
            raise SolverDidNotConverge(
                "outer loop on bottom-acid mass fraction did not converge "
                "in 60 iterations")
        # Recompute loop flows at the converged state, then the mixer and
        # cooler. The mixer balance determines the cooler outlet
        # temperature: M h(T_M, w_M) = R h(T_cool_out, w_B) + F h(T_F, w_F).
        B_kg_h = M_kg_h + W_kg_h
        Q_kg_h = inp.f_purge * B_kg_h
        F_kg_h = Q_kg_h * w_B / inp.w_F
        R_kg_h = B_kg_h - Q_kg_h
        w_M = (R_kg_h * w_B + F_kg_h * inp.w_F) / M_kg_h
        if abs((R_kg_h + F_kg_h) - M_kg_h) > 1.0:
            raise SolverDidNotConverge(
                "mixer mass balance does not close at convergence: "
                f"R + F - M = {(R_kg_h + F_kg_h) - M_kg_h:.2f} kg h-1")

        def _mixer_residual(T_cool_K: float) -> float:
            return (R_kg_h * acid_enthalpy_J_kg(w_B, T_cool_K)
                    + F_kg_h * acid_enthalpy_J_kg(inp.w_F, T_F_K)
                    - M_kg_h * acid_enthalpy_J_kg(w_M, T_M_K))

        # h increases with T, so the residual increases with T_cool_out.
        lo, hi = T_M_K - 30.0, T_B_K + 5.0
        flo, fhi = _mixer_residual(lo), _mixer_residual(hi)
        heating_required = False
        if flo * fhi > 0:
            raise SolverDidNotConverge(
                "mixer balance has no solution in the searched range")
        T_cool_K = brentq(_mixer_residual, lo, hi, xtol=1e-7, rtol=1e-9,
                          maxiter=80)
        if T_cool_K > T_B_K:
            # The return acid would have to be heated, not cooled, to
            # reach the specified mixed-acid temperature.
            heating_required = True
        # Cooler duty: heat removed from the return stream, W. Positive
        # means cooling. If heating is required, no cooler duty as cooling
        # is reported (Q_cool is set to 0 and the flag carries the outcome).
        h_B = acid_enthalpy_J_kg(w_B, T_B_K)
        h_R_out = acid_enthalpy_J_kg(w_B, T_cool_K)
        Q_cool_W = (R_kg_h / 3600.0) * (h_B - h_R_out) if not heating_required else 0.0
        # Outlet state.
        y_out = prof["y_w"][-1]
        ppm_mol_out = y_out * 1e6
        ppm_mass_out = ppm_mol_to_mass(ppm_mol_out)
        target_pass = ppm_mass_out <= TARGET_PPM_MASS
        # Dew point at top pressure: invert p_sat(T) = y_out * P_top.
        # Only within the supported range; near the target the result is
        # below 0 deg C and is reported as such in the secondary readout.
        P_top_Pa = P_base_Pa - prof["delta_P_Pa"]
        p_needed = y_out * P_top_Pa
        dew: object
        if p_needed <= p_sat_water_Pa(273.15):
            dew = "below 0 deg C"
        elif p_needed >= p_sat_water_Pa(313.15):
            dew = "above 40 deg C"
        else:
            dew = brentq(lambda T: p_sat_water_Pa(T) - p_needed,
                         273.15, 313.15, xtol=1e-6) - 273.15
        # Residuals (whole-loop balances, unrounded).
        water_in = F_kg_h * (1 - inp.w_F) + W_kg_h
        water_out = Q_kg_h * (1 - w_B)
        acid_in = F_kg_h * inp.w_F
        acid_out = Q_kg_h * w_B
        residuals = {
            "water_balance_kg_h": water_in - water_out,
            "water_balance_rel": ((water_in - water_out)
                                  / max(water_out, 1e-12)),
            "acid_balance_kg_h": acid_in - acid_out,
            "acid_balance_rel": ((acid_in - acid_out)
                                 / max(acid_out, 1e-12)),
            "mixer_mass_kg_h": (R_kg_h + F_kg_h) - M_kg_h,
            "loop_wB_residual": w_B - inp.w_F * (1.0 - W_kg_h / Q_kg_h),
            "top_temperature_residual_K": prof["T_top_K"] - T_M_K,
        }
        status = {
            "vapour_pressure": "sourced: EPA Table 1a, interpolated",
            "mass_transfer": "sourced: Onda et al. 1968; extrapolated to "
                             "concentrated acid (viscosity outside the "
                             "correlated range) — outlet is illustrative "
                             "for the mass-transfer rate",
            "enthalpy": "illustrative: h_mix fitted to two secondary "
                        "anchors (see model docstring)",
            "packing": PACKINGS[inp.packing]["status"],
            "geometry": "assumed teaching values (Z, D) / typical packing",
            "target": "proposed course target, confirmed",
            "inlet_basis": "pure-water saturation, confirmed",
        }
        return CaseResult(
            inputs=inp, y_w_in=float(y_w_in), y_w_out=float(y_out),
            ppm_mol_out=float(ppm_mol_out), ppm_mass_out=float(ppm_mass_out),
            dew_point_C=dew, target_pass=bool(target_pass),
            margin_ppm_mass=float(TARGET_PPM_MASS - ppm_mass_out),
            w_M=w_M, w_B=w_B, F_kg_h=F_kg_h, R_kg_h=R_kg_h,
            M_kg_h=M_kg_h, B_kg_h=B_kg_h, Q_kg_h=Q_kg_h,
            W_trans_kg_h=W_kg_h, T_B_C=T_B_K - 273.15,
            T_cool_out_C=T_cool_K - 273.15, Q_cool_W=Q_cool_W,
            heating_required=heating_required,
            N_OG=float(prof["N_OG"]),
            H_OG_eff_m=float(inp.Z_m / prof["N_OG"]) if prof["N_OG"] > 0 else float("inf"),
            delta_P_Pa=float(prof["delta_P_Pa"]),
            P_top_kPa=P_top_Pa / 1000.0,
            f_flood_max=float(prof["f_flood_max"]),
            f_flood_z_m=float(prof["f_flood_z"]),
            u_g_m_s=float((G_dry_mol_s + N_w_in) * R_GAS * T_g_in_K
                          / P_base_Pa / (math.pi * inp.D_m ** 2 / 4.0)),
            u_flood_m_s=0.0,  # filled below
            a_eff_m2_m3=float(np.mean(prof["a_eff"])),
            K_y_a_mol_m3_s=float(np.mean(prof["K_y_a"])),
            wetting_fraction=float(np.mean(prof["a_eff"]) / pack["a_p"]),
            z_m=prof["z"], y_w=prof["y_w"], y_star=prof["y_star"],
            w_acid=prof["w"], T_C=prof["T_K"] - 273.15,
            P_kPa=prof["P_Pa"] / 1000.0,
            driving_force_ppm=(prof["y_w"] - prof["y_star"]) * 1e6,
            residuals=residuals, status=status,
        )


    def fill_flooding(result: CaseResult) -> CaseResult:
        """Fill the inlet flooding velocity (for display) from the inlet
        state. Kept separate so solve() stays readable."""
        inp = result.inputs
        w = result.w_B
        rho_L = acid_density_kg_m3(w)
        mu_L = acid_viscosity_Pa_s(w)
        y = result.y_w_in
        M_avg = gas_molar_mass_kg_mol(y)
        rho_G = inp.P_base_kPa * 1000.0 * M_avg / (R_GAS * (inp.T_g_in_C + 273.15))
        # Total gas mass flow: dry chlorine plus inlet water.
        N_w_in = result.y_w_in / (1.0 - result.y_w_in) * (
            inp.G_dry_mass_kg_h / 3600.0 / M_CL2)
        G_mass = (inp.G_dry_mass_kg_h / 3600.0
                  + N_w_in * M_H2O)
        u_flood, _ = gpdc_flooding(inp, rho_G, rho_L, mu_L, G_mass,
                                   result.M_kg_h / 3600.0)
        result.u_flood_m_s = float(u_flood)
        return result


    def solve_case(inp: CaseInputs, **kw) -> CaseResult:
        """Solve and fill display fields."""
        return fill_flooding(solve(inp, **kw))
    return (math, dataclass, field, np, brentq, R_GAS, M_CL2, M_H2O, M_H2SO4, G_GRAV, T_REF, TARGET_PPM_MASS, TARGET_PPM_MOL, ModelError, InfeasibleStreamBalance, PropertyOutsideRange, SolverDidNotConverge, PACKINGS, CaseInputs, CaseResult, p_sat_water_Pa, ppm_mol_to_mass, ppm_mass_to_mol, _EPA_T_C, _EPA_W, _EPA_P_BAR, _EPA_LOG10_P_BAR, p_star_water_Pa, acid_density_kg_m3, acid_viscosity_Pa_s, acid_cp_J_kg_K, acid_sigma_N_m, h_mix_kJ_kg, acid_enthalpy_J_kg, h_fg_water_J_kg, gas_molar_mass_kg_mol, gas_cp_molar_J_mol_K, onda_wetted_area, onda_kG_m_s, gpdc_flooding, ergun_dp_per_m, _validate, _column_once, solve, fill_flooding, solve_case,)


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
        12.5 ppm by mass (49.2 ppm by mole) of water in the dried gas.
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

    gas_pct = mo.ui.number(
        50, 150, step=5, value=int(_q("gas", 100, 50, 150)),
        label="Dry gas rate (% of 5,000 kg h-1 dry chlorine)",
        debounce=True, full_width=True)
    T_g_in_C = mo.ui.number(
        10, 30, step=0.5, value=_q("Tgin", 15.0, 10, 30),
        label="Inlet gas temperature (deg C)",
        debounce=True, full_width=True)
    P_base_kPa = mo.ui.number(
        110, 160, step=1, value=_q("Pbase", 125, 110, 160),
        label="Base pressure (kPa abs)",
        debounce=True, full_width=True)
    phi_in = mo.ui.number(
        0.5, 1.0, step=0.05, value=_q("phi", 1.0, 0.5, 1.0),
        label="Inlet relative saturation (1.00 = saturated)",
        debounce=True, full_width=True)
    w_F_pct = mo.ui.number(
        90, 98.5, step=0.5, value=_q("wF", 98, 90, 98.5),
        label="Fresh-acid strength (% by mass)",
        debounce=True, full_width=True)
    R_LG = mo.ui.number(
        2, 20, step=0.5, value=_q("RLG", 8, 2, 20),
        label="Liquid-to-gas ratio R_LG (kg mixed acid per kg dry gas)",
        debounce=True, full_width=True)
    f_purge_pct = mo.ui.number(
        0.5, 20, step=0.5, value=_q("purge", 5, 0.5, 20),
        label="Purge fraction (% of bottom acid withdrawn)",
        debounce=True, full_width=True)
    T_M_C = mo.ui.number(
        10, 35, step=0.5, value=_q("TM", 20, 10, 35),
        label="Mixed-acid temperature (deg C)",
        debounce=True, full_width=True)
    T_F_C = mo.ui.number(
        10, 30, step=0.5, value=_q("TF", 20, 10, 30),
        label="Fresh-acid temperature (deg C)",
        debounce=True, full_width=True)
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
            target is 12.5 ppm by mass (49.2 ppm by mole); this case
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
    geo_Z = mo.ui.number(
        0.4, 3.0, step=0.05, value=1.0,
        label="Packed height Z (m)", debounce=True, full_width=True)
    geo_D = mo.ui.number(
        0.4, 1.2, step=0.05, value=0.8,
        label="Column diameter D (m)", debounce=True, full_width=True)
    geo_packing = mo.ui.dropdown(
        options={
            "25 mm ceramic Raschig rings (default)": "raschig_25_ceramic",
            "25 mm polypropylene Pall rings": "pall_25_pp",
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
              12.5 ppm by mass target.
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
def _(code_md, mo):
    code_tab = mo.vstack([code_md])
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
             f"{_pass} the 12.5 ppm by mass target"),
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
def _(tabs):
    tabs
    return


if __name__ == "__main__":
    app.run()
