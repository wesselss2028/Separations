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

    # Course outlet criterion, mg water per kg of outlet mixture.
    TARGET_PPM_MASS = 150.0
    TARGET_PPM_MOL = 1e6 * (TARGET_PPM_MASS * 1e-6 / M_H2O) / (
        TARGET_PPM_MASS * 1e-6 / M_H2O + (1 - TARGET_PPM_MASS * 1e-6) / M_CL2)


    def meets_target(ppm_mass):
        """Compare unrounded outlet moisture (mg/kg) with the course limit."""
        return ppm_mass < TARGET_PPM_MASS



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

    # TECHIM PPRS-GS-001 rev. 7, plastic Pall ring specification.
    # Reuse the existing polypropylene wetting assumption for these teaching cases.
    for size_mm, area, void, factor in [(38, 145, 0.94, 107), (50, 105, 0.95, 79)]:
        PACKINGS[f"pall_{size_mm}_pp"] = {
            "label": f"{size_mm} mm polypropylene Pall rings",
            "a_p": area, "d_p": size_mm / 1000, "eps": void, "Fp": factor,
            "sigma_c": PACKINGS["pall_25_pp"]["sigma_c"],
            "status": "TECHIM geometry; assumed polypropylene wetting",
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
        target_pass = meets_target(ppm_mass_out)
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
    return (math, dataclass, field, np, brentq, R_GAS, M_CL2, M_H2O, M_H2SO4, G_GRAV, T_REF, TARGET_PPM_MASS, TARGET_PPM_MOL, meets_target, ModelError, InfeasibleStreamBalance, PropertyOutsideRange, SolverDidNotConverge, PACKINGS, CaseInputs, CaseResult, p_sat_water_Pa, ppm_mol_to_mass, ppm_mass_to_mol, _EPA_T_C, _EPA_W, _EPA_P_BAR, _EPA_LOG10_P_BAR, p_star_water_Pa, acid_density_kg_m3, acid_viscosity_Pa_s, acid_cp_J_kg_K, acid_sigma_N_m, h_mix_kJ_kg, acid_enthalpy_J_kg, h_fg_water_J_kg, gas_molar_mass_kg_mol, gas_cp_molar_J_mol_K, onda_wetted_area, onda_kG_m_s, gpdc_flooding, ergun_dp_per_m, _validate, _column_once, solve, fill_flooding, solve_case,)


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
@app.cell
def _(mo):
    # Code-tab contents, generated by build_notebook.py from
    # the annotation titles (the same titles as the accordion
    # sections below). Choosing a listing opens that section;
    # choosing the placeholder closes them all again.
    code_jump = mo.ui.dropdown(
        {'Choose a listing…': None, 'p_sat_water_Pa — saturation pressure of pure water': 'p_sat_water_Pa — saturation pressure of pure water', 'p_star_water_Pa — equilibrium moisture over acid': 'p_star_water_Pa — equilibrium moisture over acid', 'Acid property functions — density, viscosity, heat capacity, surface tension': 'Acid property functions — density, viscosity, heat capacity, surface tension', 'acid_enthalpy_J_kg — solution enthalpy, including the heat of mixing': 'acid_enthalpy_J_kg — solution enthalpy, including the heat of mixing', 'onda_wetted_area — Onda wetted area (wetting enters once, here)': 'onda_wetted_area — Onda wetted area (wetting enters once, here)', 'onda_kG_m_s — Onda gas-phase mass-transfer coefficient': 'onda_kG_m_s — Onda gas-phase mass-transfer coefficient', 'gpdc_flooding — Leva/Eckert flooding velocity (GPDC)': 'gpdc_flooding — Leva/Eckert flooding velocity (GPDC)', 'ergun_dp_per_m — Ergun pressure drop per metre': 'ergun_dp_per_m — Ergun pressure drop per metre', '_column_once — one upward integration along the bed': '_column_once — one upward integration along the bed', 'solve — the loop solver (successive substitution plus shooting)': 'solve — the loop solver (successive substitution plus shooting)', 'solve_case and fill_flooding — solve, then fill the display fields': 'solve_case and fill_flooding — solve, then fill the display fields', 'CaseInputs and CaseResult — the data the functions pass around': 'CaseInputs and CaseResult — the data the functions pass around', 'Notebook wiring — sidebar inputs to solve_case to KPIs and figures': 'Notebook wiring — sidebar inputs to solve_case to KPIs and figures'},
        label="Jump to a listing",
    )
    code_jump_md = mo.md(
        "Choose a listing to show it here, without scrolling "
        "through the others. The full list of listings stays "
        "below, in the accordion. Each listing also ends with "
        "a Back to top link, and there is one at the bottom "
        "of the tab."
    )
    code_jump_box = mo.vstack([code_jump_md, code_jump])
    return (code_jump, code_jump_box,)
@app.cell
def _(code_jump, mo):
    # Jump display, generated by build_notebook.py from the
    # same composed listing texts as the accordion below.
    # The accordion's `expanded` parameter cannot show a
    # chosen section: it only sets which items start open,
    # and the mounted accordion does not react when it
    # changes (verified in the browser).
    _jump_texts = {
        'p_sat_water_Pa — saturation pressure of pure water': '**What it computes.** The saturation pressure of\npure water, p_sat, in pascal (Pa), at a temperature T_K in kelvin\n(K). The saturation pressure is the partial pressure of water vapour\nin equilibrium with liquid water at that temperature; it sets how\nmuch water saturated gas can carry.\n\n**Inputs and outputs.** Input: T_K, the temperature in K.\nOutput: p_sat in Pa. The function is used once per case, at the\ninlet, to give the inlet moisture\ny_w,in = phi_in · p_sat / P_base, where phi_in is the inlet\nrelative saturation (dimensionless, 1.00 = saturated) and P_base is\nthe absolute pressure at the base of the packing in Pa.\n\n**How it works.** The temperature is converted to degrees Celsius,\nT_C = T_K − 273.15, and checked against the supported range\n−20 to 60 deg C; outside that range the function raises\nPropertyOutsideRange instead of returning a number. Inside the\nrange it evaluates the Buck (1981) equation for saturation over\nliquid water: p_hPa = 6.1121 · exp((18.678 − T_C / 234.5) ·\n(T_C / (257.14 + T_C))), with the result in hectopascal (hPa),\nthen multiplies by 100 to give Pa.\n\n**Equation and source.** Buck (1981), saturation vapour pressure\nover liquid water. Status: sourced — checked against the NIST\nWebBook value of 1.704 kPa at 288.15 K (15.00 deg C); agreement is\nwithin 0.5% (see test_model.py).\n\n**Theory.** Theory §1 (equilibrium moisture over acid) and\nTheory §5 (heat, mixer and cooler — the dew point is found by\ninverting this same function).\n\n```python\ndef p_sat_water_Pa(T_K: float) -> float:\n    """Saturation pressure of pure water, Pa, from the Buck (1981)\n    equation. Verified against the NIST WebBook value 1.704 kPa at\n    288.15 K (15.00 deg C); agreement is within 0.5% (see tests)."""\n    T_C = T_K - 273.15\n    if T_C < -20.0 or T_C > 60.0:\n        raise PropertyOutsideRange(\n            f"Buck equation used outside -20 to 60 deg C: {T_C:.2f} deg C")\n    # Buck 1981, over liquid water, T_C > 0 deg C form; result in hPa.\n    p_hPa = 6.1121 * math.exp(\n        (18.678 - T_C / 234.5) * (T_C / (257.14 + T_C)))\n    return p_hPa * 100.0\n```\n\n[Back to top ↑](#tabs-top)\n',
        'p_star_water_Pa — equilibrium moisture over acid': '**What it computes.** The equilibrium partial\npressure of water over sulfuric acid, p_star, in Pa, at an acid\nmass fraction w (kg of H2SO4 per kg of solution, dimensionless)\nand a temperature T_K in K. Dividing p_star by the total pressure\nP gives the equilibrium gas-phase water mole fraction,\ny_star = p_star / P (dimensionless). The gap y_w − y_star is the\ndriving force that moves water from the gas into the acid.\n\n**Inputs and outputs.** Inputs: w, the local acid mass fraction,\nand T_K, the local temperature in K. Output: p_star in Pa.\n\n**How it works.** The function interpolates bilinearly in\nlog10(p) on the EPA Table 1a grid shown in the data block below:\nacid mass fractions w = 0.20, 0.40, 0.60, 0.80, 0.98 against\ntemperatures 0, 20, 40, 60 deg C, with total vapour pressures in\nbar. The supported range is w in [0.60, 0.98] and T in [0, 40]\ndeg C; outside it the function raises PropertyOutsideRange and\nnever extrapolates. The table gives total vapour pressure, which\nis used as the water partial pressure: below 80% acid the vapour\nis essentially water, and at 98% the acid partial pressure is\nabout 18% of the total, so using the total overestimates p_star\nby at most about 20% at 98% — conservative for drying, because\na larger p_star means a smaller driving force.\n\n**Equation and source.** Bilinear interpolation of log10(p/bar)\nin (w, T). Source: US EPA, EPA-745-R-97-007 (Nov 1997, updated\nMar 1998), Appendix 1, Table 1a. Status: sourced.\n\n**Theory.** Theory §1 (equilibrium moisture over acid) and\nTheory §2 (driving force).\n\n```python\ndef p_star_water_Pa(w: float, T_K: float) -> float:\n    """Equilibrium partial pressure of water over sulfuric acid, Pa.\n\n    Bilinear interpolation of log10(total pressure) in (w, T) on the\n    EPA Table 1a grid. Supported range: w in [0.60, 0.98],\n    T in [273.15, 313.15] K (0 to 40 deg C). Outside the range the\n    function raises PropertyOutsideRange; it never extrapolates."""\n    if not (0.60 <= w <= 0.98):\n        raise PropertyOutsideRange(\n            f"acid mass fraction {w:.4f} outside EPA Table 1a range "\n            "0.60 to 0.98")\n    T_C = T_K - 273.15\n    if not (0.0 <= T_C <= 40.0):\n        raise PropertyOutsideRange(\n            f"temperature {T_C:.2f} deg C outside EPA Table 1a range "\n            "0 to 40 deg C")\n    # Bilinear interpolation on log10(p/bar).\n    iw = int(np.searchsorted(_EPA_W, w) - 1)\n    iw = min(max(iw, 0), len(_EPA_W) - 2)\n    it = int(np.searchsorted(_EPA_T_C, T_C) - 1)\n    it = min(max(it, 0), len(_EPA_T_C) - 2)\n    fw = (w - _EPA_W[iw]) / (_EPA_W[iw + 1] - _EPA_W[iw])\n    ft = (T_C - _EPA_T_C[it]) / (_EPA_T_C[it + 1] - _EPA_T_C[it])\n    logp = ((1 - fw) * (1 - ft) * _EPA_LOG10_P_BAR[it, iw]\n            + fw * (1 - ft) * _EPA_LOG10_P_BAR[it, iw + 1]\n            + (1 - fw) * ft * _EPA_LOG10_P_BAR[it + 1, iw]\n            + fw * ft * _EPA_LOG10_P_BAR[it + 1, iw + 1])\n    return (10.0 ** logp) * 1e5  # bar -> Pa\n```\n\n**Data the function reads**\n\n```python\n_EPA_T_C = np.array([0.0, 20.0, 40.0, 60.0])\n```\n\n**Data the function reads**\n\n```python\n_EPA_W = np.array([0.20, 0.40, 0.60, 0.80, 0.98])\n```\n\n**Data the function reads**\n\n```python\n_EPA_P_BAR = np.array([\n    [0.534e-2, 0.326e-2, 0.836e-3, 0.197e-4, 0.117e-7],\n    [0.205e-1, 0.130e-1, 0.367e-2, 0.115e-3, 0.121e-6],\n    [0.649e-1, 0.427e-1, 0.131e-1, 0.531e-3, 0.914e-6],\n    [0.175, 0.119, 0.395e-1, 0.204e-2, 0.538e-5],\n])\n```\n\n**Data the function reads**\n\n```python\n_EPA_LOG10_P_BAR = np.log10(_EPA_P_BAR)\n```\n\n[Back to top ↑](#tabs-top)\n',
        'Acid property functions — density, viscosity, heat capacity, surface tension': '**What they compute.** Four properties of a\nsulfuric-acid solution at acid mass fraction w (kg kg-1,\ndimensionless). The density rho_L is in kg m-3, the dynamic\nviscosity mu_L in Pa s, the specific heat capacity c_p in\nJ kg-1 K-1, and the surface tension sigma in N m-1. These\nproperties feed the Onda correlation, the flooding correlation\nand the enthalpy balances.\n\n**Inputs and outputs.** Input: w, the acid mass fraction\n(acid_sigma_N_m takes no input — the surface tension is a\nconstant 0.055 N m-1 over the teaching range). Outputs: the\nproperty value in the SI unit above.\n\n**How they work.** Each is a one-line fit, evaluated at the\nlocal w:\n- density: rho_L = 1020 + 830 · w kg m-3 (1,833 kg m-3 at\n  w = 0.98);\n- viscosity: mu_L = 1e-3 · exp(3.2 · w) Pa s (0.023 Pa s at\n  w = 0.98, 20 deg C);\n- heat capacity: c_p = (4.18 − 2.80 · w) · 1000 J kg-1 K-1\n  (1,436 J kg-1 K-1 at w = 0.98);\n- surface tension: sigma = 0.055 N m-1, constant.\n\n**Equation and source.** Simple linear and exponential fits to\nhandbook values for concentrated sulfuric acid. Status: assumed\n— round teaching fits, chosen before the outlet was computed,\nnot fitted to any result of this model.\n\n**Theory.** Theory §1 (the equilibrium depends on w) and\nTheory §5 (heat, mixer and cooler, where c_p is used).\n\n```python\ndef acid_density_kg_m3(w: float) -> float:\n    """Approximate density of sulfuric-acid solution, kg m-3.\n    Linear fit, status assumed; 1833 kg m-3 at w = 0.98."""\n    return 1020.0 + 830.0 * w\n```\n\n```python\ndef acid_viscosity_Pa_s(w: float) -> float:\n    """Approximate dynamic viscosity of sulfuric-acid solution, Pa s.\n    Status assumed; 0.023 Pa s at w = 0.98, 20 deg C."""\n    return 1.0e-3 * math.exp(3.2 * w)\n```\n\n```python\ndef acid_cp_J_kg_K(w: float) -> float:\n    """Approximate specific heat capacity of solution, J kg-1 K-1.\n    Status assumed; 1436 J kg-1 K-1 at w = 0.98."""\n    return (4.18 - 2.80 * w) * 1000.0\n```\n\n```python\ndef acid_sigma_N_m() -> float:\n    """Surface tension of concentrated sulfuric acid, N m-1.\n    Status assumed, constant over the teaching range."""\n    return 0.055\n```\n\n[Back to top ↑](#tabs-top)\n',
        'acid_enthalpy_J_kg — solution enthalpy, including the heat of mixing': '**What it computes.** The specific enthalpy h of\nan acid solution in J kg-1, relative to pure liquid H2SO4 and\npure liquid water at T_REF = 298.15 K (25.00 deg C). The\nenthalpy is what the column temperature solve and the mixer\nbalance are built on: heat released by absorption and dilution\nwarms the acid, and that warming is found from h.\n\n**Inputs and outputs.** Inputs: w, the acid mass fraction\n(kg kg-1), and T_K, the temperature in K. Output: h in\nJ kg-1. The helper h_mix_kJ_kg(w) gives the enthalpy of\nmixing in kJ kg-1 of solution, and h_fg_water_J_kg(T_K) gives\nthe latent heat of vaporisation of water in J kg-1.\n\n**How it works.** h(w, T) = c_p(w) · (T_K − T_REF) +\nh_mix(w) · 1000, where c_p(w) is the acid heat capacity from\nthe property functions above. The heat of mixing is\nh_mix = −1110 · w · sqrt(1 − w) kJ kg-1 (negative: mixing\nreleases heat). The column and the mixer use this same\nfunction, so the heat of mixing is counted once.\n\n**Equation and source.** The mixing form is a one-parameter\nfit with two secondary anchors: diluting 98% acid to 93%\nreleases about 120 kJ kg-1 of solution (this model gives\n105 kJ kg-1); diluting 98% acid to 50% releases about\n334 kJ kg-1 (this model gives 239 kJ kg-1). Status:\nillustrative — a fit to two secondary anchors, not a\nsourced correlation. The latent heat is\nh_fg = (2501 − 2.43 · (T_K − 273.15)) · 1000 J kg-1.\n\n**Theory.** Theory §5 (heat, mixer and cooler).\n\n```python\ndef h_mix_kJ_kg(w: float) -> float:\n    """Enthalpy of mixing of sulfuric-acid solution, kJ kg-1 of\n    solution, relative to pure liquid H2SO4 and pure liquid water at\n    298.15 K. Form h_mix = -1110 * w * (1-w)**0.5. Anchors (secondary\n    sources, status illustrative): diluting 98% acid to 93% releases\n    about 120 kJ kg-1 of solution; this model gives 105 kJ kg-1.\n    Diluting 98% acid to 50% releases about 334 kJ kg-1; this model\n    gives 239 kJ kg-1. The model is used identically in the column\n    and in the mixer, so heat is counted once."""\n    return -1110.0 * w * math.sqrt(max(0.0, 1.0 - w))\n```\n\n```python\ndef acid_enthalpy_J_kg(w: float, T_K: float) -> float:\n    """Specific enthalpy of an acid solution, J kg-1, reference pure\n    liquid H2SO4 and pure liquid water at 298.15 K."""\n    return (acid_cp_J_kg_K(w) * (T_K - T_REF)\n            + h_mix_kJ_kg(w) * 1000.0)\n```\n\n```python\ndef h_fg_water_J_kg(T_K: float) -> float:\n    """Latent heat of vaporisation of water, J kg-1."""\n    return (2501.0 - 2.43 * (T_K - 273.15)) * 1000.0\n```\n\n[Back to top ↑](#tabs-top)\n',
        'onda_wetted_area — Onda wetted area (wetting enters once, here)': '**What it computes.** The effective wetted area\nper packed volume, a_eff, in m2 m-3. Only the wetted part of\nthe packing transfers water, so a_eff — not the geometric\narea — is what the mass-transfer rate is based on. Wetting\nenters the whole model once, in this function.\n\n**Inputs and outputs.** Inputs: a_p, the geometric packing\narea per packed volume in m2 m-3; d_p, the nominal packing\nsize in m; sigma_c, the critical surface tension of the\npacking material in N m-1; rho_L, the liquid density in\nkg m-3; mu_L, the liquid viscosity in Pa s; u_L, the\nsuperficial liquid velocity in m s-1. Output: a_eff in\nm2 m-3.\n\n**How it works.** From the inputs the function forms three\ndimensionless groups: the liquid Reynolds number\nRe_L = rho_L · u_L / (mu_L · a_p), the Froude number\nFr_L = a_p · u_L^2 / g (g = 9.80665 m s-2), and the Weber\nnumber We_L = rho_L · u_L^2 / (a_p · sigma_L), where sigma_L\nis the acid surface tension (0.055 N m-1). The wetted\nfraction is a_w / a_p = 1 − exp(−1.45 · (sigma_c / sigma_L)^0.75\n· Re_L^0.1 · Fr_L^−0.05 · We_L^0.2), and a_eff is that\nfraction times a_p, capped to the range [0, 0.99] · a_p. If\nany group is zero or negative the function returns 0.\n\n**Equation and source.** Onda et al. (1968), as given in\nKooijman and Taylor, The ChemSep Book, ch. 18. Status:\nsourced correlation; illustrative where it is extrapolated\nto concentrated acid, whose viscosity lies outside the\nrange the correlation was validated over — the outlet is\na teaching prediction for the mass-transfer rate, not a\ndesign value.\n\n**Theory.** Theory §3 (transfer units) and Theory §7\n(two minimums: separation and wetting).\n\n```python\ndef onda_wetted_area(a_p: float, d_p: float, sigma_c: float,\n                     rho_L: float, mu_L: float, u_L: float) -> float:\n    """Effective wetted area per packed volume, m2 m-3 (Onda et al. 1968,\n    as given in Kooijman and Taylor, The ChemSep Book, ch. 18).\n    a_w/a_p = 1 - exp[-1.45 (sigma_c/sigma)^0.75 Re_L^0.1 Fr_L^-0.05\n    We_L^0.2]. Wetting enters the model once, here. u_L is the\n    superficial liquid velocity, m s-1."""\n    sigma_L = acid_sigma_N_m()\n    Re_L = rho_L * u_L / (mu_L * a_p) if u_L > 0 else 0.0\n    Fr_L = a_p * u_L ** 2 / G_GRAV if u_L > 0 else 0.0\n    We_L = rho_L * u_L ** 2 / (a_p * sigma_L) if u_L > 0 else 0.0\n    if Re_L <= 0 or Fr_L <= 0 or We_L <= 0:\n        return 0.0\n    exponent = (-1.45 * (sigma_c / sigma_L) ** 0.75\n                * Re_L ** 0.1 * Fr_L ** -0.05 * We_L ** 0.2)\n    frac = 1.0 - math.exp(exponent)\n    return min(max(frac, 0.0), 0.99) * a_p\n```\n\n[Back to top ↑](#tabs-top)\n',
        'onda_kG_m_s — Onda gas-phase mass-transfer coefficient': '**What it computes.** The gas-phase mass-transfer\ncoefficient k_G in m s-1. Together with the wetted area it\ngives the volumetric coefficient K_y · a_eff in\nmol m-3 s-1, which sets how fast water leaves the gas at\neach height.\n\n**Inputs and outputs.** Inputs: a_p, the geometric packing\narea in m2 m-3; d_p, the nominal packing size in m; rho_G,\nthe gas density in kg m-3; mu_G, the gas viscosity in\nPa s; u_G, the superficial gas velocity in m s-1; D_G, the\ngas-phase diffusivity of water in chlorine in m2 s-1.\nOutput: k_G in m s-1.\n\n**How it works.** The function forms the gas Reynolds\nnumber Re_G = rho_G · u_G / (mu_G · a_p) and the Schmidt\nnumber Sc_G = mu_G / (rho_G · D_G), then evaluates\nk_G = A · Re_G^0.7 · Sc_G^(1/3) · (a_p · D_G) ·\n(a_p · d_p)^−2, with A = 5.23 for d_p >= 0.012 m and\nA = 2.00 for smaller packings. The column code converts\nk_G to the area-based overall coefficient\nK_y = k_G · P / (R_GAS · T) in mol m-2 s-1, where P is the\nlocal total pressure in Pa, T the local temperature in K,\nand R_GAS = 8.314462618 J mol-1 K-1 is the gas constant.\n\n**Equation and source.** Onda et al. (1968). Status:\nsourced; illustrative where extrapolated to concentrated\nacid, as for the wetted area.\n\n**Theory.** Theory §3 (transfer units N_OG and effective\nHTU).\n\n```python\ndef onda_kG_m_s(a_p: float, d_p: float, rho_G: float, mu_G: float,\n                u_G: float, D_G: float) -> float:\n    """Gas-phase mass-transfer coefficient, m s-1 (Onda et al. 1968).\n    k_G = A Re_G^0.7 Sc_G^(1/3) (a_p D_G) (a_p d_p)^-2, A = 5.23 for\n    d_p >= 0.012 m. Re_G = rho_G u_G / (mu_G a_p),\n    Sc_G = mu_G / (rho_G D_G). u_G is the superficial gas velocity."""\n    A = 5.23 if d_p >= 0.012 else 2.00\n    Re_G = rho_G * u_G / (mu_G * a_p)\n    Sc_G = mu_G / (rho_G * D_G)\n    return (A * Re_G ** 0.7 * Sc_G ** (1.0 / 3.0)\n            * (a_p * D_G) * (a_p * d_p) ** -2.0)\n```\n\n[Back to top ↑](#tabs-top)\n',
        'gpdc_flooding — Leva/Eckert flooding velocity (GPDC)': '**What it computes.** The flooding velocity\nu_flood in m s-1 at one height in the bed, from the\nLeva/Eckert generalised pressure drop correlation (GPDC).\nThe flooding fraction at that height is u_G / u_flood,\nwhere u_G is the superficial gas velocity in m s-1; the\nlargest value along the bed is the reported maximum\nflooding fraction, and 80% of flooding is the teaching\nthreshold shown on the display.\n\n**Inputs and outputs.** Inputs: inp, the CaseInputs for the\ncase (which carries the packing choice); rho_G and rho_L,\nthe gas and liquid densities in kg m-3; mu_L, the liquid\nviscosity in Pa s; G_mass_kg_s and L_mass_kg_s, the gas\nand liquid mass flow rates in kg s-1. Outputs: the tuple\n(u_flood, F_LV), where F_LV is the flow parameter\n(dimensionless) defined below.\n\n**How it works.** The flow parameter is\nF_LV = (L / G) · sqrt(rho_G / (rho_L − rho_G)), with L and\nG the liquid and gas mass flow rates. The flooding capacity\nis ln Y_flood = −2.25 − 0.65 · ln F_LV − 0.06 · (ln F_LV)^2,\nand the flooding velocity is\nu_flood = sqrt(Y_flood · g · (rho_L − rho_G) /\n(Fp · mu_L,cP^0.1 · rho_G)), where g = 9.80665 m s-2 and\nFp is the packing factor (dimensionless) from the PACKINGS\ntable shown below. The viscosity term uses mu_L in\ncentipoise as a plain number, (mu_L / 1 mPa s)^0.1 — the\nPerry GPDC form, stated here so the test is reproducible.\nA non-positive gas or liquid flow raises\nInfeasibleStreamBalance.\n\n**Equation and source.** Leva/Eckert generalised pressure\ndrop correlation, as given in Perry\'s Chemical Engineers\'\nHandbook. Status: sourced. The packing data in PACKINGS\n(a_p, d_p, void fraction eps, Fp, sigma_c) are typical\nvendor/handbook values, status assumed/typical.\n\n**Theory.** Theory §4 (flooding and pressure drop) and\nTheory §7 (two minimums: separation and wetting).\n\n```python\ndef gpdc_flooding(inp: CaseInputs, rho_G: float, rho_L: float,\n                  mu_L: float, G_mass_kg_s: float,\n                  L_mass_kg_s: float) -> tuple[float, float]:\n    """Flooding velocity from the Leva/Eckert generalised pressure\n    drop correlation (GPDC). Flow parameter\n    F_LV = (L/G) * sqrt(rho_G / (rho_L - rho_G)); flooding capacity\n    ln Y_flood = -2.25 - 0.65 ln F_LV - 0.06 (ln F_LV)^2;\n    u_flood = sqrt(Y_flood g (rho_L - rho_G) /\n    (Fp (mu_L,cP)^0.1 rho_G)). The viscosity term uses mu_L in\n    centipoise (numerical value), i.e. (mu_L / 1 mPa s)^0.1, the\n    Perry GPDC form; this choice is stated so the test is\n    reproducible. Returns (u_flood, F_LV)."""\n    pack = PACKINGS[inp.packing]\n    Fp = pack["Fp"]\n    if L_mass_kg_s <= 0 or G_mass_kg_s <= 0:\n        raise InfeasibleStreamBalance("gas or liquid mass flow is not positive")\n    F_LV = (L_mass_kg_s / G_mass_kg_s) * math.sqrt(\n        rho_G / max(rho_L - rho_G, 1.0))\n    ln_flv = math.log(F_LV)\n    ln_Y = -2.25 - 0.65 * ln_flv - 0.06 * ln_flv ** 2\n    Y_flood = math.exp(ln_Y)\n    mu_cP = mu_L / 1.0e-3\n    u_flood = math.sqrt(Y_flood * G_GRAV * (rho_L - rho_G)\n                        / (Fp * mu_cP ** 0.1 * rho_G))\n    return u_flood, F_LV\n```\n\n**Data the function reads**\n\n```python\nPACKINGS = {\n    "raschig_25_ceramic": {\n        "label": "25 mm ceramic Raschig rings",\n        "a_p": 190.0, "d_p": 0.025, "eps": 0.73, "Fp": 480.0,\n        "sigma_c": 0.061, "status": "assumed/typical",\n    },\n    "pall_25_pp": {\n        "label": "25 mm polypropylene Pall rings",\n        "a_p": 205.0, "d_p": 0.025, "eps": 0.90, "Fp": 195.0,\n        "sigma_c": 0.033, "status": "assumed/typical",\n    },\n}\n```\n\n[Back to top ↑](#tabs-top)\n',
        'ergun_dp_per_m — Ergun pressure drop per metre': '**What it computes.** The pressure drop per metre\nof bed, in Pa m-1, at one height. Summed over the bed it\ngives the total pressure drop delta_P_Pa in Pa, and the top\npressure follows as P_top = P_base − delta_P_Pa.\n\n**Inputs and outputs.** Inputs: u_G, the superficial gas\nvelocity in m s-1; rho_G, the gas density in kg m-3; mu_G,\nthe gas viscosity in Pa s; eps, the packing void fraction\n(dimensionless); d_p, the nominal packing size in m;\nholdup, the liquid holdup fraction (dimensionless).\nOutput: the pressure drop per metre in Pa m-1.\n\n**How it works.** The Ergun equation for a dry bed has a\nviscous term 150 · (1 − eps)^2 / eps^3 · mu_G · u_G / d_p^2\nand an inertial term 1.75 · (1 − eps) / eps^3 ·\nrho_G · u_G^2 / d_p. The sum is multiplied by an\nirrigated-bed factor (1 + 10 · holdup); the column uses\nholdup = 0.06. A zero or negative gas velocity returns 0.\n\n**Equation and source.** Ergun equation. Status: sourced\nfor the dry-bed terms; the irrigated-bed factor is a\nsimplified teaching estimate, status assumed. The flooding\nfraction from the GPDC, not this pressure drop, is the\nhydraulic indicator used for assessment.\n\n**Theory.** Theory §4 (flooding and pressure drop).\n\n```python\ndef ergun_dp_per_m(u_G: float, rho_G: float, mu_G: float,\n                   eps: float, d_p: float, holdup: float) -> float:\n    """Pressure drop per metre, Pa m-1, Ergun equation for the dry bed\n    multiplied by an irrigated-bed factor (1 + 10 * holdup). The factor\n    is a simplified teaching estimate, status assumed; the flooding\n    fraction (GPDC) is the hydraulic indicator used for assessment,\n    not this pressure drop. holdup is the liquid holdup fraction."""\n    if u_G <= 0:\n        return 0.0\n    viscous = (150.0 * (1 - eps) ** 2 / eps ** 3\n               * mu_G * u_G / d_p ** 2)\n    inertial = (1.75 * (1 - eps) / eps ** 3\n                * rho_G * u_G ** 2 / d_p)\n    return (viscous + inertial) * (1.0 + 10.0 * holdup)\n```\n\n[Back to top ↑](#tabs-top)\n',
        '_column_once — one upward integration along the bed': '**What it computes.** One pass up the packing,\nfrom the base (z = 0 m) to the top (z = Z m), returning the\nprofiles of gas moisture y_w, equilibrium moisture y_star,\nacid strength w, temperature T and pressure P, together with\nthe transfer units N_OG (dimensionless), the total pressure\ndrop in Pa, the maximum flooding fraction, and the top\ntemperature. This is the core of the model: everything else\nis bookkeeping around it.\n\n**Inputs and outputs.** Inputs: inp, the CaseInputs;\nw_B, the bottom-acid mass fraction (kg kg-1); T_B_K, the\nbottom-acid temperature in K; w_M, the mixed-acid mass\nfraction; M_kg_h, the mixed-acid flow in kg h-1;\nN_w_in_mol_s, the inlet water molar flow in mol s-1;\nG_dry_mol_s, the dry chlorine molar flow in mol s-1;\nP_base_Pa, the base pressure in Pa; T_g_in_K, the inlet\ngas temperature in K; and force_y_star_zero, a test flag\nthat sets y_star = 0 to check the limiting case. Output:\na dictionary of profile arrays and summary values.\n\n**How it works, step by step.** The bed is divided into\nn_steps equal steps of height dz = Z / n_steps.\nAt each height the code: (1) finds the local acid strength\nw from the acid balance — the acid mass flow is constant\nalong the bed, only water moves — and raises\nPropertyOutsideRange if w leaves [0.60, 0.99]; (2) finds\ny_star from p_star_water_Pa(w, T) / P; (3) evaluates the\nOnda wetted area and gas coefficient, giving\nK_y · a_eff in mol m-3 s-1; (4) evaluates the GPDC\nflooding fraction at that height and keeps the maximum.\nThen the transfer over the next step is integrated\nexactly for a constant local coefficient and equilibrium\nvalue: with alpha = K_y · a_eff · S · dz · (1 − y)^2 /\nG_dry, where S is the column cross-sectional area in m2,\nthe moisture becomes y_new = y_star +\n(y − y_star) · exp(−alpha), and the NTU increment for the\nstep is alpha itself. An explicit Euler step was tested\nand rejected: it gave a 42% spread in outlet moisture\nbetween 80 and 400 steps at fixed N_OG, while the\nexponential step makes the outlet grid-converged. If the\ndriving force y − y_star is zero or negative the step is\npinched and no water transfers. The pressure drop over\nthe step comes from ergun_dp_per_m. The temperature at\nthe next height follows from the adiabatic\ncombined-enthalpy invariant F = (gas enthalpy flow\nupward) − (liquid enthalpy flow downward), which is\nconstant along the adiabatic packing; T is found by\nbisection (40 iterations, bracket T ± 5 K, widened once\nto ± 20 K), and a failure to bracket raises\nSolverDidNotConverge. Gas and liquid share one local\ntemperature profile, T(z), with T_g(z) = T_L(z) = T(z).\n\n**Equation and source.** The NTU increment is the\nintegrand of Theory §3: N_OG is the integral from y_out\nto y_in of dy / (y − y_star), and H_OG,eff = Z / N_OG.\nStatus: sourced correlations assembled as above; the\nexponential step and the enthalpy invariant are the\nmodel\'s own numerical construction.\n\n**Theory.** Theory §2 (driving force), Theory §3\n(transfer units) and Theory §5 (heat — the adiabatic\ninvariant).\n\n```python\ndef _column_once(inp: CaseInputs, w_B: float, T_B_K: float, w_M: float,\n                 M_kg_h: float, N_w_in_mol_s: float, G_dry_mol_s: float,\n                 P_base_Pa: float, T_g_in_K: float,\n                 force_y_star_zero: bool = False) -> dict:\n    """Integrate the column once, bottom (z = 0) to top (z = Z).\n\n    Given bottom acid (w_B, T_B) and mixed acid (w_M, T_M is checked\n    at the top, not imposed here), integrate gas water flow, liquid\n    water flow, single temperature T(z) and pressure P(z). Temperature\n    at each step follows from the adiabatic combined-enthalpy invariant\n    F(z) = gas enthalpy flow upward - liquid enthalpy flow downward,\n    which is constant along the adiabatic packing. The caller shoots\n    on T_B so that the computed T(Z) equals T_M.\n\n    Returns profiles and the top state. Raises PropertyOutsideRange\n    if a local (w, T) leaves the EPA table range."""\n    pack = PACKINGS[inp.packing]\n    a_p, d_p, eps = pack["a_p"], pack["d_p"], pack["eps"]\n    S = math.pi * inp.D_m ** 2 / 4.0\n    dz = inp.Z_m / inp.n_steps\n    M_kg_s = M_kg_h / 3600.0\n    # Acid mass flow is constant along the bed (no acid transfer).\n    A_kg_s = M_kg_h * w_M / 3600.0\n    # Liquid water flow at the bottom, kg s-1, from w_B.\n    B_kg_s = A_kg_s / w_B\n    L_w_bottom_kg_s = B_kg_s - A_kg_s\n    # Gas inlet.\n    N_w = N_w_in_mol_s  # mol s-1 of water in the gas, at height z\n    # Combined enthalpy invariant at the bottom, W (J s-1). Gas\n    # enthalpy is per mole of wet gas; liquid enthalpy is per kg.\n    # Reference states: liquid water and liquid H2SO4 at 298.15 K;\n    # water vapour enthalpy includes h_fg at the local temperature.\n    def gas_enthalpy_flow(N_w_v: float, T_K: float, P_Pa: float) -> float:\n        y = N_w_v / (G_dry_mol_s + N_w_v)\n        h_cl2 = 33.9 * (T_K - T_REF)  # J mol-1\n        h_wvap = (h_fg_water_J_kg(T_K) * M_H2O\n                  + 33.6 * (T_K - T_REF))  # J mol-1\n        return (G_dry_mol_s * h_cl2 + N_w_v * h_wvap)\n\n    def liquid_enthalpy_flow(L_w_kg_s: float, T_K: float) -> float:\n        L_tot = A_kg_s + L_w_kg_s\n        w_loc = A_kg_s / L_tot if L_tot > 0 else w_B\n        return L_tot * acid_enthalpy_J_kg(w_loc, T_K)\n\n    # Bottom invariant: F = gas up - liquid down.\n    F_invariant = (gas_enthalpy_flow(N_w, T_g_in_K, P_base_Pa)\n                   - liquid_enthalpy_flow(L_w_bottom_kg_s, T_B_K))\n    # Profiles.\n    z = np.zeros(inp.n_steps + 1)\n    y_w_arr = np.zeros(inp.n_steps + 1)\n    y_star_arr = np.zeros(inp.n_steps + 1)\n    w_arr = np.zeros(inp.n_steps + 1)\n    T_arr = np.zeros(inp.n_steps + 1)\n    P_arr = np.zeros(inp.n_steps + 1)\n    drive_arr = np.zeros(inp.n_steps + 1)\n    Kya_arr = np.zeros(inp.n_steps + 1)\n    aeff_arr = np.zeros(inp.n_steps + 1)\n    P_Pa = P_base_Pa\n    T_K = T_B_K\n    N_OG = 0.0\n    delta_P_total = 0.0\n    f_flood_max = 0.0\n    f_flood_z = 0.0\n    for i in range(inp.n_steps + 1):\n        z[i] = i * dz\n        y = N_w / (G_dry_mol_s + N_w)\n        L_w_kg_s = L_w_bottom_kg_s - (N_w_in_mol_s - N_w) * M_H2O\n        L_tot_kg_s = A_kg_s + L_w_kg_s\n        w_loc = A_kg_s / L_tot_kg_s\n        if not (0.60 <= w_loc <= 0.99):\n            raise PropertyOutsideRange(\n                f"local acid mass fraction {w_loc:.4f} outside 0.60-0.99 "\n                f"at z = {z[i]:.2f} m")\n        if force_y_star_zero:\n            y_star = 0.0\n        else:\n            p_star = p_star_water_Pa(w_loc, T_K)\n            y_star = p_star / P_Pa\n        # Local gas properties and Onda coefficient.\n        M_avg = gas_molar_mass_kg_mol(y)\n        rho_G = P_Pa * M_avg / (R_GAS * T_K)\n        mu_G = 1.37e-5\n        G_total_mol_s = G_dry_mol_s + N_w\n        V_dot = G_total_mol_s * R_GAS * T_K / P_Pa\n        u_G = V_dot / S\n        D_G = 1.2e-5 * (T_K / 293.15) ** 1.75 * (125000.0 / P_Pa)\n        rho_L = acid_density_kg_m3(w_loc)\n        mu_L = acid_viscosity_Pa_s(w_loc)\n        # Liquid superficial velocity from the local total liquid flow.\n        u_L = (L_tot_kg_s / rho_L) / S\n        a_eff = onda_wetted_area(a_p, d_p, pack["sigma_c"],\n                                 rho_L, mu_L, u_L)\n        k_G = onda_kG_m_s(a_p, d_p, rho_G, mu_G, u_G, D_G)\n        K_y = k_G * P_Pa / (R_GAS * T_K)  # mol m-2 s-1\n        K_y_a = K_y * a_eff  # mol m-3 s-1\n        # Flooding (GPDC) at this height.\n        G_mass_kg_s = G_total_mol_s * M_avg\n        L_mass_kg_s = L_tot_kg_s\n        u_flood, _ = gpdc_flooding(inp, rho_G, rho_L, mu_L,\n                                   G_mass_kg_s, L_mass_kg_s)\n        f_flood = u_G / u_flood if u_flood > 0 else float("inf")\n        if f_flood > f_flood_max:\n            f_flood_max, f_flood_z = f_flood, z[i]\n        y_w_arr[i] = y\n        y_star_arr[i] = y_star\n        w_arr[i] = w_loc\n        T_arr[i] = T_K\n        P_arr[i] = P_Pa\n        drive_arr[i] = max(y - y_star, 0.0)\n        Kya_arr[i] = K_y_a\n        aeff_arr[i] = a_eff\n        if i == inp.n_steps:\n            break\n        # Transfer over the next step. The step is integrated exactly\n        # for constant local coefficient and equilibrium value:\n        # dN_w/dz = -K_y a S (y - y_star) with N_w = G_dry y/(1-y)\n        # gives dy/dz = -(K_y a S/G_dry)(1-y)^2 (y - y_star), hence\n        # y_new = y_star + (y - y_star) exp(-alpha) with\n        # alpha = K_y a S dz (1-y)^2 / G_dry. An explicit Euler step\n        # was tested and rejected: it gave a 42% spread in outlet\n        # moisture between 80 and 400 steps at fixed N_OG. The\n        # exponential step makes the outlet grid-converged (see tests).\n        # The NTU increment for the step is alpha itself.\n        drive = y - y_star\n        if drive <= 0.0:\n            # No transfer; pinched at this height.\n            N_w_new = N_w\n        else:\n            alpha = (K_y_a * S * dz / G_dry_mol_s) * (1.0 - y) ** 2\n            y_new = y_star + drive * math.exp(-alpha)\n            N_w_new = G_dry_mol_s * y_new / (1.0 - y_new)\n            N_OG += alpha\n        # Pressure drop over the step (Ergun, irrigated).\n        holdup = 0.06  # assumed liquid holdup fraction, teaching estimate\n        dp = ergun_dp_per_m(u_G, rho_G, mu_G, eps, d_p, holdup) * dz\n        P_new = P_Pa - dp\n        delta_P_total += dp\n        # Temperature at the next height from the adiabatic invariant:\n        # find T such that gas enthalpy up - liquid enthalpy down\n        # equals F_invariant, at the new flows. Solve by bisection on\n        # [T_K - 5, T_K + 5] K (temperature changes by ~0.01 K per step).\n        L_w_new = L_w_bottom_kg_s - (N_w_in_mol_s - N_w_new) * M_H2O\n\n        def _f_of_T(T_try: float) -> float:\n            return (gas_enthalpy_flow(N_w_new, T_try, P_new)\n                    - liquid_enthalpy_flow(L_w_new, T_try) - F_invariant)\n\n        lo, hi = T_K - 5.0, T_K + 5.0\n        flo, fhi = _f_of_T(lo), _f_of_T(hi)\n        if flo * fhi > 0:\n            # Invariant cannot be met in the bracket: widen once.\n            lo, hi = T_K - 20.0, T_K + 20.0\n            flo, fhi = _f_of_T(lo), _f_of_T(hi)\n            if flo * fhi > 0:\n                raise SolverDidNotConverge(\n                    "adiabatic temperature solve failed at "\n                    f"z = {z[i]:.2f} m")\n        for _ in range(40):\n            mid = 0.5 * (lo + hi)\n            fmid = _f_of_T(mid)\n            if fmid * flo <= 0:\n                hi = mid\n            else:\n                lo, flo = mid, fmid\n            if hi - lo < 1e-7:\n                break\n        T_K = 0.5 * (lo + hi)\n        N_w = N_w_new\n        P_Pa = P_new\n    return {\n        "z": z, "y_w": y_w_arr, "y_star": y_star_arr, "w": w_arr,\n        "T_K": T_arr, "P_Pa": P_arr, "drive": drive_arr,\n        "K_y_a": Kya_arr, "a_eff": aeff_arr, "N_OG": N_OG,\n        "N_w_out": N_w, "delta_P_Pa": delta_P_total,\n        "f_flood_max": f_flood_max, "f_flood_z": f_flood_z,\n        "T_top_K": T_arr[-1],\n    }\n```\n\n[Back to top ↑](#tabs-top)\n',
        'solve — the loop solver (successive substitution plus shooting)': '**What it computes.** The full case: given the\ninputs, solve the coupled column and acid loop and return a\nCaseResult with the outlet moisture, the five acid-stream\nflows, the transfer and hydraulic results, the mixer and\ncooler state, the residuals and the parameter status. It\nraises one of the three failure classes instead of\nreturning a result.\n\n**Inputs and outputs.** Input: inp, a CaseInputs object,\nplus the test flag force_y_star_zero (default False).\nOutput: a CaseResult. The first step is _validate, which\nchecks every input against its supported range.\n\n**How it works, step by step.** (1) Inlet moisture from\npure-water saturation: y_w,in = phi_in · p_sat(T_g,in) /\nP_base, where phi_in is the inlet relative saturation and\nT_g,in the inlet gas temperature. (2) The outer loop solves\nthe acid loop by successive substitution on the\nbottom-acid mass fraction w_B (kg kg-1), damped by 0.5,\nfor up to 60 iterations: from the current w_B and the\nwater transferred W (kg h-1) it forms the loop flows\nB = M + W, Q = f_purge · B, F = Q · w_B / w_F and\nR = B − Q, where M is the mixed-acid flow in kg h-1, B\nthe bottom-acid flow, Q the purge flow, F the fresh-acid\nflow and R the return-acid flow, and w_F is the fresh-acid\nmass fraction; then the mixed-acid strength\nw_M = (R · w_B + F · w_F) / M. (3) Inside each outer\niteration, an inner shooting solve finds the bottom\ntemperature T_B (K) so that the computed top temperature\nequals the specified mixed-acid temperature T_M: the\nbracket is [T_M, T_M + 15 K] capped at 313.15 K\n(40.00 deg C, the top of the EPA table range), solved\nwith Brent\'s method (brentq from scipy). (4) The loop\ncloses through the water balance w_B = w_F · (1 − W / Q),\nand the iteration stops when |Δw_B| < 1e-7 and\n|ΔW| < 1e-4 kg h-1. (5) The mixer balance then determines\nthe cooler outlet temperature T_cool_out: M · h(T_M, w_M)\n= R · h(T_cool_out, w_B) + F · h(T_F, w_F), again by\nbrentq; if T_cool_out would exceed T_B the case needs\nheating in the designated cooler, so heating_required is\nset and no cooling duty is reported. The cooler duty is\nQ_cool = R · (h_B − h_R,out) in W. (6) The outlet state\nis formed: ppm by mole and by mass, pass/fail against the\n150 ppm by mass target, and the dew point by inverting\np_sat(T) = y_out · P_top (reported as "below 0 deg C"\nwhen the required pressure is below the saturation\npressure at 0 deg C). (7) The residuals are the unrounded\nwhole-loop balances: water, acid, mixer mass, the loop\nw_B residual and the top-temperature residual.\n\n**Equation and source.** Successive substitution and\nBrent\'s method are standard numerical methods; the\nbalances are the model\'s own formulation. Status: the\ncorrelations inside are as listed for the functions above.\n\n**Theory.** Theory §5 (heat, mixer and cooler) and\nTheory §6 (the acid loop and the purge).\n\n```python\ndef solve(inp: CaseInputs, force_y_star_zero: bool = False) -> CaseResult:\n    """Solve one case. Returns a CaseResult, or raises one of the\n    three failure classes. The loop is solved by successive\n    substitution on bottom-acid mass fraction w_B (damped), with an\n    inner shooting solve on bottom temperature T_B so that the\n    computed top temperature equals T_M."""\n    _validate(inp)\n    pack = PACKINGS[inp.packing]\n    T_g_in_K = inp.T_g_in_C + 273.15\n    T_M_K = inp.T_M_C + 273.15\n    T_F_K = inp.T_F_C + 273.15\n    P_base_Pa = inp.P_base_kPa * 1000.0\n    # Inlet moisture from pure-water saturation (confirmed basis).\n    p_sat = p_sat_water_Pa(T_g_in_K)\n    y_w_in = inp.phi_in * p_sat / P_base_Pa\n    G_dry_mol_s = (inp.G_dry_mass_kg_h / 3600.0) / M_CL2\n    G_dry_mass_kg_s = inp.G_dry_mass_kg_h / 3600.0\n    N_w_in = y_w_in / (1.0 - y_w_in) * G_dry_mol_s\n    M_kg_h = inp.R_LG * inp.G_dry_mass_kg_h\n    # Outer iteration on w_B. Start from fresh acid diluted slightly.\n    w_B = inp.w_F - 0.01\n    W_kg_h = (N_w_in * M_H2O * 3600.0) * 0.99  # initial guess: ~all water\n    prof = None\n    T_B_K = T_M_K + 1.0\n    for outer in range(60):\n        # Loop flows from the current w_B and W.\n        B_kg_h = M_kg_h + W_kg_h\n        Q_kg_h = inp.f_purge * B_kg_h\n        F_kg_h = Q_kg_h * w_B / inp.w_F\n        if F_kg_h <= 0:\n            raise InfeasibleStreamBalance(\n                "calculated fresh-acid flow is not positive")\n        R_kg_h = B_kg_h - Q_kg_h\n        if R_kg_h <= 0:\n            raise InfeasibleStreamBalance(\n                "calculated return-acid flow is not positive")\n        # Note: R + F equals M only at the converged loop state (the\n        # difference is the outer-loop residual, driven to zero below);\n        # it is checked as a residual after convergence, not here.\n        w_M = (R_kg_h * w_B + F_kg_h * inp.w_F) / M_kg_h\n        if not (0.60 <= w_M <= 0.99):\n            raise PropertyOutsideRange(\n                f"mixed-acid mass fraction {w_M:.4f} outside 0.60-0.99")\n        # Inner shooting: find T_B so that T(Z) = T_M.\n        def _top_minus_TM(T_B_try: float) -> float:\n            p = _column_once(inp, w_B, T_B_try, w_M, M_kg_h,\n                             N_w_in, G_dry_mol_s, P_base_Pa, T_g_in_K,\n                             force_y_star_zero=force_y_star_zero)\n            return p["T_top_K"] - T_M_K\n\n        def _top_minus_TM_safe(T_B_try: float) -> float:\n            # Shooting trials may step above the EPA table range; for\n            # bracketing, a trial above the range counts as "top\n            # temperature above T_M" (the function increases with\n            # T_B). The final integration below is unwrapped, so a\n            # genuinely out-of-range case still raises\n            # PropertyOutsideRange.\n            try:\n                return _top_minus_TM(T_B_try)\n            except PropertyOutsideRange:\n                return 1.0e3\n\n        # Bracket capped at 313.15 K (40.00 deg C), the top of the\n        # EPA Table 1a range.\n        lo, hi = T_M_K, min(T_M_K + 15.0, 313.15)\n        flo, fhi = _top_minus_TM_safe(lo), _top_minus_TM_safe(hi)\n        if flo * fhi > 0:\n            raise SolverDidNotConverge(\n                "temperature shooting bracket has no sign change: "\n                f"g(T_M) = {flo:.3f} K, g(T_M + 15 K) = {fhi:.3f} K")\n        T_B_K = brentq(_top_minus_TM_safe, lo, hi, xtol=1e-6, rtol=1e-8,\n                        maxiter=60)\n        prof = _column_once(inp, w_B, T_B_K, w_M, M_kg_h,\n                            N_w_in, G_dry_mol_s, P_base_Pa, T_g_in_K,\n                            force_y_star_zero=force_y_star_zero)\n        # Water transferred in this column pass.\n        W_new = (N_w_in - prof["N_w_out"]) * M_H2O * 3600.0\n        B_new = M_kg_h + W_new\n        Q_new = inp.f_purge * B_new\n        if Q_new <= 0:\n            raise InfeasibleStreamBalance("purge flow is not positive")\n        # Loop water balance gives the updated w_B:\n        # w_B = w_F * (1 - W / Q). See the worked reference case.\n        w_B_new = inp.w_F * (1.0 - W_new / Q_new)\n        if not (0.0 < w_B_new < 1.0):\n            raise InfeasibleStreamBalance(\n                f"loop balance gives bottom-acid mass fraction "\n                f"{w_B_new:.4f}, outside (0, 1)")\n        if not (w_B_new < inp.w_F):\n            raise InfeasibleStreamBalance(\n                "bottom acid is not more dilute than fresh acid")\n        dw = w_B_new - w_B\n        dW = W_new - W_kg_h\n        # Damped update.\n        w_B = w_B + 0.5 * dw\n        W_kg_h = W_kg_h + 0.5 * dW\n        if abs(dw) < 1e-7 and abs(dW) < 1e-4:\n            break\n    else:\n        raise SolverDidNotConverge(\n            "outer loop on bottom-acid mass fraction did not converge "\n            "in 60 iterations")\n    # Recompute loop flows at the converged state, then the mixer and\n    # cooler. The mixer balance determines the cooler outlet\n    # temperature: M h(T_M, w_M) = R h(T_cool_out, w_B) + F h(T_F, w_F).\n    B_kg_h = M_kg_h + W_kg_h\n    Q_kg_h = inp.f_purge * B_kg_h\n    F_kg_h = Q_kg_h * w_B / inp.w_F\n    R_kg_h = B_kg_h - Q_kg_h\n    w_M = (R_kg_h * w_B + F_kg_h * inp.w_F) / M_kg_h\n    if abs((R_kg_h + F_kg_h) - M_kg_h) > 1.0:\n        raise SolverDidNotConverge(\n            "mixer mass balance does not close at convergence: "\n            f"R + F - M = {(R_kg_h + F_kg_h) - M_kg_h:.2f} kg h-1")\n\n    def _mixer_residual(T_cool_K: float) -> float:\n        return (R_kg_h * acid_enthalpy_J_kg(w_B, T_cool_K)\n                + F_kg_h * acid_enthalpy_J_kg(inp.w_F, T_F_K)\n                - M_kg_h * acid_enthalpy_J_kg(w_M, T_M_K))\n\n    # h increases with T, so the residual increases with T_cool_out.\n    lo, hi = T_M_K - 30.0, T_B_K + 5.0\n    flo, fhi = _mixer_residual(lo), _mixer_residual(hi)\n    heating_required = False\n    if flo * fhi > 0:\n        raise SolverDidNotConverge(\n            "mixer balance has no solution in the searched range")\n    T_cool_K = brentq(_mixer_residual, lo, hi, xtol=1e-7, rtol=1e-9,\n                      maxiter=80)\n    if T_cool_K > T_B_K:\n        # The return acid would have to be heated, not cooled, to\n        # reach the specified mixed-acid temperature.\n        heating_required = True\n    # Cooler duty: heat removed from the return stream, W. Positive\n    # means cooling. If heating is required, no cooler duty as cooling\n    # is reported (Q_cool is set to 0 and the flag carries the outcome).\n    h_B = acid_enthalpy_J_kg(w_B, T_B_K)\n    h_R_out = acid_enthalpy_J_kg(w_B, T_cool_K)\n    Q_cool_W = (R_kg_h / 3600.0) * (h_B - h_R_out) if not heating_required else 0.0\n    # Outlet state.\n    y_out = prof["y_w"][-1]\n    ppm_mol_out = y_out * 1e6\n    ppm_mass_out = ppm_mol_to_mass(ppm_mol_out)\n    target_pass = meets_target(ppm_mass_out)\n    # Dew point at top pressure: invert p_sat(T) = y_out * P_top.\n    # Only within the supported range; near the target the result is\n    # below 0 deg C and is reported as such in the secondary readout.\n    P_top_Pa = P_base_Pa - prof["delta_P_Pa"]\n    p_needed = y_out * P_top_Pa\n    dew: object\n    if p_needed <= p_sat_water_Pa(273.15):\n        dew = "below 0 deg C"\n    elif p_needed >= p_sat_water_Pa(313.15):\n        dew = "above 40 deg C"\n    else:\n        dew = brentq(lambda T: p_sat_water_Pa(T) - p_needed,\n                     273.15, 313.15, xtol=1e-6) - 273.15\n    # Residuals (whole-loop balances, unrounded).\n    water_in = F_kg_h * (1 - inp.w_F) + W_kg_h\n    water_out = Q_kg_h * (1 - w_B)\n    acid_in = F_kg_h * inp.w_F\n    acid_out = Q_kg_h * w_B\n    residuals = {\n        "water_balance_kg_h": water_in - water_out,\n        "water_balance_rel": ((water_in - water_out)\n                              / max(water_out, 1e-12)),\n        "acid_balance_kg_h": acid_in - acid_out,\n        "acid_balance_rel": ((acid_in - acid_out)\n                             / max(acid_out, 1e-12)),\n        "mixer_mass_kg_h": (R_kg_h + F_kg_h) - M_kg_h,\n        "loop_wB_residual": w_B - inp.w_F * (1.0 - W_kg_h / Q_kg_h),\n        "top_temperature_residual_K": prof["T_top_K"] - T_M_K,\n    }\n    status = {\n        "vapour_pressure": "sourced: EPA Table 1a, interpolated",\n        "mass_transfer": "sourced: Onda et al. 1968; extrapolated to "\n                         "concentrated acid (viscosity outside the "\n                         "correlated range) — outlet is illustrative "\n                         "for the mass-transfer rate",\n        "enthalpy": "illustrative: h_mix fitted to two secondary "\n                    "anchors (see model docstring)",\n        "packing": PACKINGS[inp.packing]["status"],\n        "geometry": "assumed teaching values (Z, D) / typical packing",\n        "target": "proposed course target, confirmed",\n        "inlet_basis": "pure-water saturation, confirmed",\n    }\n    return CaseResult(\n        inputs=inp, y_w_in=float(y_w_in), y_w_out=float(y_out),\n        ppm_mol_out=float(ppm_mol_out), ppm_mass_out=float(ppm_mass_out),\n        dew_point_C=dew, target_pass=bool(target_pass),\n        margin_ppm_mass=float(TARGET_PPM_MASS - ppm_mass_out),\n        w_M=w_M, w_B=w_B, F_kg_h=F_kg_h, R_kg_h=R_kg_h,\n        M_kg_h=M_kg_h, B_kg_h=B_kg_h, Q_kg_h=Q_kg_h,\n        W_trans_kg_h=W_kg_h, T_B_C=T_B_K - 273.15,\n        T_cool_out_C=T_cool_K - 273.15, Q_cool_W=Q_cool_W,\n        heating_required=heating_required,\n        N_OG=float(prof["N_OG"]),\n        H_OG_eff_m=float(inp.Z_m / prof["N_OG"]) if prof["N_OG"] > 0 else float("inf"),\n        delta_P_Pa=float(prof["delta_P_Pa"]),\n        P_top_kPa=P_top_Pa / 1000.0,\n        f_flood_max=float(prof["f_flood_max"]),\n        f_flood_z_m=float(prof["f_flood_z"]),\n        u_g_m_s=float((G_dry_mol_s + N_w_in) * R_GAS * T_g_in_K\n                      / P_base_Pa / (math.pi * inp.D_m ** 2 / 4.0)),\n        u_flood_m_s=0.0,  # filled below\n        a_eff_m2_m3=float(np.mean(prof["a_eff"])),\n        K_y_a_mol_m3_s=float(np.mean(prof["K_y_a"])),\n        wetting_fraction=float(np.mean(prof["a_eff"]) / pack["a_p"]),\n        z_m=prof["z"], y_w=prof["y_w"], y_star=prof["y_star"],\n        w_acid=prof["w"], T_C=prof["T_K"] - 273.15,\n        P_kPa=prof["P_Pa"] / 1000.0,\n        driving_force_ppm=(prof["y_w"] - prof["y_star"]) * 1e6,\n        residuals=residuals, status=status,\n    )\n```\n\n[Back to top ↑](#tabs-top)\n',
        'solve_case and fill_flooding — solve, then fill the display fields': '**What they compute.** solve_case is the one\ncall the notebook makes: it solves the case and fills in\nthe display fields. fill_flooding computes the inlet\nflooding velocity u_flood in m s-1 from the inlet state,\nusing the GPDC at the base conditions, and stores it on\nthe result. It is kept separate from solve so that solve\nstays readable.\n\n**Inputs and outputs.** solve_case takes inp, a\nCaseInputs object, and any keyword arguments passed to\nsolve (the test flag force_y_star_zero), and returns the\ncompleted CaseResult. fill_flooding takes a CaseResult\nand returns the same object with u_flood_m_s filled in.\n\n**How it works.** fill_flooding recomputes the inlet\nstate from the result: the bottom-acid strength w_B gives\nthe liquid density and viscosity; the inlet moisture\ny_w,in gives the mean gas molar mass and the gas density\nat the base pressure and inlet temperature; the total gas\nmass flow is the dry chlorine plus the inlet water. The\nGPDC flooding function is then called with the mixed-acid\nmass flow as the liquid flow.\n\n**Theory.** Theory §4 (flooding and pressure drop — the\ninlet flooding velocity is a display value) and Theory §1\n(the outlet state, including the dew point).\n\n```python\ndef solve_case(inp: CaseInputs, **kw) -> CaseResult:\n    """Solve and fill display fields."""\n    return fill_flooding(solve(inp, **kw))\n```\n\n```python\ndef fill_flooding(result: CaseResult) -> CaseResult:\n    """Fill the inlet flooding velocity (for display) from the inlet\n    state. Kept separate so solve() stays readable."""\n    inp = result.inputs\n    w = result.w_B\n    rho_L = acid_density_kg_m3(w)\n    mu_L = acid_viscosity_Pa_s(w)\n    y = result.y_w_in\n    M_avg = gas_molar_mass_kg_mol(y)\n    rho_G = inp.P_base_kPa * 1000.0 * M_avg / (R_GAS * (inp.T_g_in_C + 273.15))\n    # Total gas mass flow: dry chlorine plus inlet water.\n    N_w_in = result.y_w_in / (1.0 - result.y_w_in) * (\n        inp.G_dry_mass_kg_h / 3600.0 / M_CL2)\n    G_mass = (inp.G_dry_mass_kg_h / 3600.0\n              + N_w_in * M_H2O)\n    u_flood, _ = gpdc_flooding(inp, rho_G, rho_L, mu_L, G_mass,\n                               result.M_kg_h / 3600.0)\n    result.u_flood_m_s = float(u_flood)\n    return result\n```\n\n[Back to top ↑](#tabs-top)\n',
        'CaseInputs and CaseResult — the data the functions pass around': '**What they are.** Two dataclasses. CaseInputs\nholds one independent set of inputs: every field is a\nuser-set input, a fixed assumption, or a value with a\nstated status, and no field is calculated from another\ninput in the same object. CaseResult holds everything\ncalculated for one case.\n\n**CaseInputs fields (with SI units).** G_dry_mass_kg_h,\ndry chlorine mass flow in kg h-1 (default 5,000);\nT_g_in_C, inlet gas temperature in deg C (default 15.00);\nP_base_kPa, base pressure in kPa absolute (default 125);\nphi_in, inlet relative saturation, dimensionless\n(default 1.00); w_F, fresh-acid mass fraction, kg kg-1\n(default 0.98); R_LG, liquid-to-gas ratio\nM_mass / G_dry_mass in kg kg-1 (default 8.0, the single\ndefinition used everywhere); f_purge, purge fraction\n(default 0.05); T_M_C and T_F_C, mixed- and fresh-acid\ntemperatures in deg C (both default 20.00); Z_m, packed\nheight in m (default 1.00); D_m, column diameter in m\n(default 0.80); packing, a key into the PACKINGS table\n(default 25 mm ceramic Raschig rings); n_steps, the\nnumber of integration steps (default 200 in the model,\n80 in the live notebook solve — see the wiring section).\n\n**CaseResult fields.** y_w_in and y_w_out, the inlet and\noutlet water mole fractions (dimensionless); ppm_mol_out\nand ppm_mass_out, the outlet moisture in ppm by mole and\nby mass; dew_point_C, the dew point in deg C (or the\nstring "below 0 deg C"); target_pass and margin_ppm_mass\nagainst the 150 ppm by mass target; w_M and w_B, the\nmixed- and bottom-acid mass fractions; F_kg_h, R_kg_h,\nM_kg_h, B_kg_h, Q_kg_h and W_trans_kg_h, the five\nacid-stream flows and the water transferred, all in\nkg h-1; T_B_C and T_cool_out_C in deg C; Q_cool_W, the\ncooler duty in W, and heating_required; N_OG and\nH_OG_eff_m; delta_P_Pa and P_top_kPa; f_flood_max and\nf_flood_z_m; u_g_m_s and u_flood_m_s; a_eff_m2_m3,\nK_y_a_mol_m3_s and wetting_fraction; the profile arrays\nz_m, y_w, y_star, w_acid, T_C, P_kPa and\ndriving_force_ppm; and the residuals and status\ndictionaries.\n\n**Theory.** The field names are the symbols of the Theory\ntab; the values are defined there, in §1–§7.\n\n```python\nclass CaseInputs:\n    """One independent set of inputs. Every field is a user-set input,\n    a fixed assumption, or a value with a stated status; no field is\n    calculated from another input in this dataclass."""\n\n    G_dry_mass_kg_h: float = 5000.0  # assumed nominal stream\n    T_g_in_C: float = 15.00  # input in deg C, converted to 288.15 K\n    P_base_kPa: float = 125.0\n    phi_in: float = 1.00\n    w_F: float = 0.98\n    R_LG: float = 8.0  # M_mass / G_dry_mass, kg kg-1, single definition\n    f_purge: float = 0.05\n    T_M_C: float = 20.00  # input in deg C, converted to 293.15 K\n    T_F_C: float = 20.00\n    Z_m: float = 1.00  # assumed teaching value; adjustable on Geometry page\n    D_m: float = 0.80  # assumed teaching value; adjustable on Geometry page\n    packing: str = "raschig_25_ceramic"\n    n_steps: int = 200\n```\n\n```python\nclass CaseResult:\n    """Calculated quantities for one case. Flows are in kg h-1 unless\n    stated; mole fractions are dimensionless."""\n\n    inputs: CaseInputs\n    y_w_in: float\n    y_w_out: float\n    ppm_mol_out: float\n    ppm_mass_out: float\n    dew_point_C: object  # float, or the string "below 0 deg C"\n    target_pass: bool\n    margin_ppm_mass: float\n    w_M: float\n    w_B: float\n    F_kg_h: float\n    R_kg_h: float\n    M_kg_h: float\n    B_kg_h: float\n    Q_kg_h: float\n    W_trans_kg_h: float\n    T_B_C: float\n    T_cool_out_C: float\n    Q_cool_W: float\n    heating_required: bool\n    N_OG: float\n    H_OG_eff_m: float\n    delta_P_Pa: float\n    P_top_kPa: float\n    f_flood_max: float\n    f_flood_z_m: float\n    u_g_m_s: float\n    u_flood_m_s: float\n    a_eff_m2_m3: float\n    K_y_a_mol_m3_s: float\n    wetting_fraction: float\n    z_m: np.ndarray\n    y_w: np.ndarray\n    y_star: np.ndarray\n    w_acid: np.ndarray\n    T_C: np.ndarray\n    P_kPa: np.ndarray\n    driving_force_ppm: np.ndarray\n    residuals: dict = field(default_factory=dict)\n    status: dict = field(default_factory=dict)\n```\n\n[Back to top ↑](#tabs-top)\n',
        'Notebook wiring — sidebar inputs to solve_case to KPIs and figures': '**What it does.** This section is not model.py:\nit is the notebook code that connects the sidebar controls\nto the model and the model back to the screen. The sidebar\ncell defines the number widgets (dry gas rate as a\npercentage of 5,000 kg h-1, inlet temperature, base\npressure, relative saturation, fresh-acid strength,\nliquid-to-gas ratio, purge fraction, mixed- and fresh-acid\ntemperatures) and the preset dropdown; each widget also\nreads a URL query parameter (gas, Tgin, Pbase, phi, wF,\nRLG, purge, TM, TF), clamped to its allowed range, so a\ncase can be shared as a link. The inputs-assembly cell\nturns the widget values into one CaseInputs object — a\ncleared number box has value None, so a helper falls back\nto the default instead of breaking the solve — with\nn_steps = 80 for the live solve (the worked reference case\nuses 200 steps; the outlet changes by less than 0.2%\nbetween 80 and 400 steps, so 80 keeps the page fast).\nThe solve cell calls solve_case(inputs) once and catches\nModelError: on a failure sim is None and the failure class\nand message are shown where the result would be, so no\nstale result from different inputs is ever displayed. The\nKPI cell then builds the four large live numbers from the\nsolved case — outlet moisture, N_OG, maximum flooding\nfraction with its height, and pressure drop — or dashes\nwith a note when the case did not solve. The figure cells\n(not shown here — they are plotly construction, not model\nlogic) build the moisture, acid, temperature and pressure\nprofiles from the same sim object, so every number and\nevery curve on the page comes from one solve.\n\n**Symbols.** sim is the solved CaseResult; sim_error is\nNone on success or a (failure class, message) pair on\nfailure; inputs is the CaseInputs built from the sidebar.\n\n**Theory.** The controls map to the Theory tab\'s "Column\ncontrol: which control moves which output" section.\n\n#### Sidebar inputs — number widgets and the preset dropdown\n\n```python\n@app.cell\ndef _(mo, qp):\n    def _q(key, default, lo, hi):\n        try:\n            v = float(qp.get(key, default))\n        except (TypeError, ValueError):\n            v = float(default)\n        return min(max(v, lo), hi)\n\n    gas_pct = mo.ui.slider(\n        50, 150, step=5, value=int(_q("gas", 100, 50, 150)),\n        label="Dry gas rate (% of 5,000 kg h-1 dry chlorine)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    T_g_in_C = mo.ui.slider(\n        10, 30, step=0.5, value=_q("Tgin", 15.0, 10, 30),\n        label="Inlet gas temperature (deg C)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    P_base_kPa = mo.ui.slider(\n        110, 160, step=1, value=_q("Pbase", 125, 110, 160),\n        label="Base pressure (kPa abs)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    phi_in = mo.ui.slider(\n        0.5, 1.0, step=0.05, value=_q("phi", 1.0, 0.5, 1.0),\n        label="Inlet relative saturation (1.00 = saturated)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    w_F_pct = mo.ui.slider(\n        90, 98.5, step=0.5, value=_q("wF", 98, 90, 98.5),\n        label="Fresh-acid strength (% by mass)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    R_LG = mo.ui.slider(\n        2, 20, step=0.5, value=_q("RLG", 8, 2, 20),\n        label="Liquid-to-gas ratio R_LG (kg mixed acid per kg dry gas)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    f_purge_pct = mo.ui.slider(\n        0.5, 20, step=0.5, value=_q("purge", 5, 0.5, 20),\n        label="Purge fraction (% of bottom acid withdrawn)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    T_M_C = mo.ui.slider(\n        10, 35, step=0.5, value=_q("TM", 20, 10, 35),\n        label="Mixed-acid temperature (deg C)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    T_F_C = mo.ui.slider(\n        10, 30, step=0.5, value=_q("TF", 20, 10, 30),\n        label="Fresh-acid temperature (deg C)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    preset = mo.ui.dropdown(\n        options={\n            "Default case": "default",\n            "Warm saturated inlet, 25 deg C": "warm",\n            "Weak fresh acid, 85%": "weak",\n            "Short bed, Z = 0.45 m": "short",\n            "High gas rate, 150%": "highgas",\n        },\n        value="Default case",\n        label="Preset")\n    show_expl = mo.ui.checkbox(\n        label="Show the explanation for the guided comparison",\n        value=False)\n    return (\n        T_F_C,\n        T_M_C,\n        T_g_in_C,\n        P_base_kPa,\n        R_LG,\n        f_purge_pct,\n        gas_pct,\n        phi_in,\n        preset,\n        show_expl,\n        w_F_pct,\n    )\n```\n\n#### Inputs assembly — widgets to CaseInputs\n\n```python\n@app.cell\ndef _(\n    CaseInputs,\n    T_F_C,\n    T_M_C,\n    T_g_in_C,\n    P_base_kPa,\n    R_LG,\n    f_purge_pct,\n    gas_pct,\n    phi_in,\n    preset,\n    show_expl,\n    w_F_pct,\n):\n    def _v(widget, default):\n        # A cleared number box has value None; fall back to the\n        # default instead of breaking the solve.\n        return widget.value if widget.value is not None else default\n\n    inputs = CaseInputs(\n        G_dry_mass_kg_h=5000.0 * _v(gas_pct, 100) / 100.0,\n        T_g_in_C=_v(T_g_in_C, 15.0),\n        P_base_kPa=_v(P_base_kPa, 125),\n        phi_in=_v(phi_in, 1.0),\n        w_F=_v(w_F_pct, 98) / 100.0,\n        R_LG=_v(R_LG, 8),\n        f_purge=_v(f_purge_pct, 5) / 100.0,\n        T_M_C=_v(T_M_C, 20),\n        T_F_C=_v(T_F_C, 20),\n        n_steps=80,\n    )\n    preset_key = preset.value\n    show_explanation = show_expl.value\n    return inputs, preset_key, show_explanation\n```\n\n#### Solve — one call, failures caught, no stale result\n\n```python\n@app.cell\ndef _(ModelError, inputs, solve_case):\n    try:\n        sim = solve_case(inputs)\n        sim_error = None\n    except ModelError as exc:\n        sim = None\n        sim_error = (type(exc).__name__, str(exc))\n    return sim, sim_error\n```\n\n#### KPI row — four live numbers from the solved case\n\n```python\n@app.cell\ndef _(mo, sim, sim_error):\n    # KPI row, in the style of the reference site: four large live\n    # numbers above the tabs. It stays visible on every tab, like the\n    # sidebar.\n    if sim is None:\n        _kpi = [\n            ("—", "Outlet moisture"),\n            ("—", "Transfer units N_OG"),\n            ("—", "Maximum flooding fraction"),\n            ("—", "Pressure drop"),\n        ]\n        _kpi_note = "The case did not solve; no KPI values are shown."\n    else:\n        _pass = "passes" if sim.target_pass else "does not pass"\n        _kpi = [\n            (f"{sim.ppm_mol_out:.0f} ppm by mole",\n             f"Outlet moisture — {sim.ppm_mass_out:.1f} ppm by mass; "\n             f"{_pass} the 150 ppm by mass target"),\n            (f"{sim.N_OG:.3f}",\n             "Overall gas-phase transfer units N_OG"),\n            (f"{sim.f_flood_max:.3f}",\n             "Maximum flooding fraction, "\n             f"at z = {sim.f_flood_z_m:.2f} m"),\n            (f"{sim.delta_P_Pa:.0f} Pa", "Pressure drop across the bed"),\n        ]\n        _kpi_note = ""\n    _cards = "".join(\n        \'<div class="kpi-card" style="flex:1 1 160px;min-width:140px;">\'\n        f\'<div style="font-size:26px;font-weight:700;color:#1E293B;\'\n        f\'line-height:1.15;white-space:nowrap;">{value}</div>\'\n        f\'<div style="font-size:12px;color:#64748B;">{caption}</div>\'\n        "</div>"\n        for value, caption in _kpi\n    )\n    kpi_html = mo.Html(\n        \'<div style="display:flex;flex-wrap:wrap;gap:16px 24px;\'\n        \'padding:4px 0 14px;border-bottom:1px solid #E2E8F0;">\'\n        f"{_cards}</div>"\n        + (f\'<p style="font-size:12px;color:#64748B;">{_kpi_note}</p>\'\n           if _kpi_note else "")\n    )\n    kpi_html\n    return (kpi_html,)\n\n\n# ----------------------------------------------------------------------- tabs\n```\n\n[Back to top ↑](#tabs-top)\n',
    }
    code_jump_display = (
        mo.md(_jump_texts[code_jump.value])
        if code_jump.value in _jump_texts
        else mo.md("")
    )
    return (code_jump_display,)
@app.cell
def _(mo):
    # Code-tab listings, generated by build_notebook.py from
    # model.py (function sources) and notebook_template.py
    # (notebook wiring cells). The annotations are hand-written
    # in code_annotations.py; the code is not — it is extracted
    # from the sources at build time and checked verbatim.
    code_listings = mo.accordion({
        'p_sat_water_Pa — saturation pressure of pure water': mo.md('**What it computes.** The saturation pressure of\npure water, p_sat, in pascal (Pa), at a temperature T_K in kelvin\n(K). The saturation pressure is the partial pressure of water vapour\nin equilibrium with liquid water at that temperature; it sets how\nmuch water saturated gas can carry.\n\n**Inputs and outputs.** Input: T_K, the temperature in K.\nOutput: p_sat in Pa. The function is used once per case, at the\ninlet, to give the inlet moisture\ny_w,in = phi_in · p_sat / P_base, where phi_in is the inlet\nrelative saturation (dimensionless, 1.00 = saturated) and P_base is\nthe absolute pressure at the base of the packing in Pa.\n\n**How it works.** The temperature is converted to degrees Celsius,\nT_C = T_K − 273.15, and checked against the supported range\n−20 to 60 deg C; outside that range the function raises\nPropertyOutsideRange instead of returning a number. Inside the\nrange it evaluates the Buck (1981) equation for saturation over\nliquid water: p_hPa = 6.1121 · exp((18.678 − T_C / 234.5) ·\n(T_C / (257.14 + T_C))), with the result in hectopascal (hPa),\nthen multiplies by 100 to give Pa.\n\n**Equation and source.** Buck (1981), saturation vapour pressure\nover liquid water. Status: sourced — checked against the NIST\nWebBook value of 1.704 kPa at 288.15 K (15.00 deg C); agreement is\nwithin 0.5% (see test_model.py).\n\n**Theory.** Theory §1 (equilibrium moisture over acid) and\nTheory §5 (heat, mixer and cooler — the dew point is found by\ninverting this same function).\n\n```python\ndef p_sat_water_Pa(T_K: float) -> float:\n    """Saturation pressure of pure water, Pa, from the Buck (1981)\n    equation. Verified against the NIST WebBook value 1.704 kPa at\n    288.15 K (15.00 deg C); agreement is within 0.5% (see tests)."""\n    T_C = T_K - 273.15\n    if T_C < -20.0 or T_C > 60.0:\n        raise PropertyOutsideRange(\n            f"Buck equation used outside -20 to 60 deg C: {T_C:.2f} deg C")\n    # Buck 1981, over liquid water, T_C > 0 deg C form; result in hPa.\n    p_hPa = 6.1121 * math.exp(\n        (18.678 - T_C / 234.5) * (T_C / (257.14 + T_C)))\n    return p_hPa * 100.0\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'p_star_water_Pa — equilibrium moisture over acid': mo.md('**What it computes.** The equilibrium partial\npressure of water over sulfuric acid, p_star, in Pa, at an acid\nmass fraction w (kg of H2SO4 per kg of solution, dimensionless)\nand a temperature T_K in K. Dividing p_star by the total pressure\nP gives the equilibrium gas-phase water mole fraction,\ny_star = p_star / P (dimensionless). The gap y_w − y_star is the\ndriving force that moves water from the gas into the acid.\n\n**Inputs and outputs.** Inputs: w, the local acid mass fraction,\nand T_K, the local temperature in K. Output: p_star in Pa.\n\n**How it works.** The function interpolates bilinearly in\nlog10(p) on the EPA Table 1a grid shown in the data block below:\nacid mass fractions w = 0.20, 0.40, 0.60, 0.80, 0.98 against\ntemperatures 0, 20, 40, 60 deg C, with total vapour pressures in\nbar. The supported range is w in [0.60, 0.98] and T in [0, 40]\ndeg C; outside it the function raises PropertyOutsideRange and\nnever extrapolates. The table gives total vapour pressure, which\nis used as the water partial pressure: below 80% acid the vapour\nis essentially water, and at 98% the acid partial pressure is\nabout 18% of the total, so using the total overestimates p_star\nby at most about 20% at 98% — conservative for drying, because\na larger p_star means a smaller driving force.\n\n**Equation and source.** Bilinear interpolation of log10(p/bar)\nin (w, T). Source: US EPA, EPA-745-R-97-007 (Nov 1997, updated\nMar 1998), Appendix 1, Table 1a. Status: sourced.\n\n**Theory.** Theory §1 (equilibrium moisture over acid) and\nTheory §2 (driving force).\n\n```python\ndef p_star_water_Pa(w: float, T_K: float) -> float:\n    """Equilibrium partial pressure of water over sulfuric acid, Pa.\n\n    Bilinear interpolation of log10(total pressure) in (w, T) on the\n    EPA Table 1a grid. Supported range: w in [0.60, 0.98],\n    T in [273.15, 313.15] K (0 to 40 deg C). Outside the range the\n    function raises PropertyOutsideRange; it never extrapolates."""\n    if not (0.60 <= w <= 0.98):\n        raise PropertyOutsideRange(\n            f"acid mass fraction {w:.4f} outside EPA Table 1a range "\n            "0.60 to 0.98")\n    T_C = T_K - 273.15\n    if not (0.0 <= T_C <= 40.0):\n        raise PropertyOutsideRange(\n            f"temperature {T_C:.2f} deg C outside EPA Table 1a range "\n            "0 to 40 deg C")\n    # Bilinear interpolation on log10(p/bar).\n    iw = int(np.searchsorted(_EPA_W, w) - 1)\n    iw = min(max(iw, 0), len(_EPA_W) - 2)\n    it = int(np.searchsorted(_EPA_T_C, T_C) - 1)\n    it = min(max(it, 0), len(_EPA_T_C) - 2)\n    fw = (w - _EPA_W[iw]) / (_EPA_W[iw + 1] - _EPA_W[iw])\n    ft = (T_C - _EPA_T_C[it]) / (_EPA_T_C[it + 1] - _EPA_T_C[it])\n    logp = ((1 - fw) * (1 - ft) * _EPA_LOG10_P_BAR[it, iw]\n            + fw * (1 - ft) * _EPA_LOG10_P_BAR[it, iw + 1]\n            + (1 - fw) * ft * _EPA_LOG10_P_BAR[it + 1, iw]\n            + fw * ft * _EPA_LOG10_P_BAR[it + 1, iw + 1])\n    return (10.0 ** logp) * 1e5  # bar -> Pa\n```\n\n**Data the function reads**\n\n```python\n_EPA_T_C = np.array([0.0, 20.0, 40.0, 60.0])\n```\n\n**Data the function reads**\n\n```python\n_EPA_W = np.array([0.20, 0.40, 0.60, 0.80, 0.98])\n```\n\n**Data the function reads**\n\n```python\n_EPA_P_BAR = np.array([\n    [0.534e-2, 0.326e-2, 0.836e-3, 0.197e-4, 0.117e-7],\n    [0.205e-1, 0.130e-1, 0.367e-2, 0.115e-3, 0.121e-6],\n    [0.649e-1, 0.427e-1, 0.131e-1, 0.531e-3, 0.914e-6],\n    [0.175, 0.119, 0.395e-1, 0.204e-2, 0.538e-5],\n])\n```\n\n**Data the function reads**\n\n```python\n_EPA_LOG10_P_BAR = np.log10(_EPA_P_BAR)\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'Acid property functions — density, viscosity, heat capacity, surface tension': mo.md('**What they compute.** Four properties of a\nsulfuric-acid solution at acid mass fraction w (kg kg-1,\ndimensionless). The density rho_L is in kg m-3, the dynamic\nviscosity mu_L in Pa s, the specific heat capacity c_p in\nJ kg-1 K-1, and the surface tension sigma in N m-1. These\nproperties feed the Onda correlation, the flooding correlation\nand the enthalpy balances.\n\n**Inputs and outputs.** Input: w, the acid mass fraction\n(acid_sigma_N_m takes no input — the surface tension is a\nconstant 0.055 N m-1 over the teaching range). Outputs: the\nproperty value in the SI unit above.\n\n**How they work.** Each is a one-line fit, evaluated at the\nlocal w:\n- density: rho_L = 1020 + 830 · w kg m-3 (1,833 kg m-3 at\n  w = 0.98);\n- viscosity: mu_L = 1e-3 · exp(3.2 · w) Pa s (0.023 Pa s at\n  w = 0.98, 20 deg C);\n- heat capacity: c_p = (4.18 − 2.80 · w) · 1000 J kg-1 K-1\n  (1,436 J kg-1 K-1 at w = 0.98);\n- surface tension: sigma = 0.055 N m-1, constant.\n\n**Equation and source.** Simple linear and exponential fits to\nhandbook values for concentrated sulfuric acid. Status: assumed\n— round teaching fits, chosen before the outlet was computed,\nnot fitted to any result of this model.\n\n**Theory.** Theory §1 (the equilibrium depends on w) and\nTheory §5 (heat, mixer and cooler, where c_p is used).\n\n```python\ndef acid_density_kg_m3(w: float) -> float:\n    """Approximate density of sulfuric-acid solution, kg m-3.\n    Linear fit, status assumed; 1833 kg m-3 at w = 0.98."""\n    return 1020.0 + 830.0 * w\n```\n\n```python\ndef acid_viscosity_Pa_s(w: float) -> float:\n    """Approximate dynamic viscosity of sulfuric-acid solution, Pa s.\n    Status assumed; 0.023 Pa s at w = 0.98, 20 deg C."""\n    return 1.0e-3 * math.exp(3.2 * w)\n```\n\n```python\ndef acid_cp_J_kg_K(w: float) -> float:\n    """Approximate specific heat capacity of solution, J kg-1 K-1.\n    Status assumed; 1436 J kg-1 K-1 at w = 0.98."""\n    return (4.18 - 2.80 * w) * 1000.0\n```\n\n```python\ndef acid_sigma_N_m() -> float:\n    """Surface tension of concentrated sulfuric acid, N m-1.\n    Status assumed, constant over the teaching range."""\n    return 0.055\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'acid_enthalpy_J_kg — solution enthalpy, including the heat of mixing': mo.md('**What it computes.** The specific enthalpy h of\nan acid solution in J kg-1, relative to pure liquid H2SO4 and\npure liquid water at T_REF = 298.15 K (25.00 deg C). The\nenthalpy is what the column temperature solve and the mixer\nbalance are built on: heat released by absorption and dilution\nwarms the acid, and that warming is found from h.\n\n**Inputs and outputs.** Inputs: w, the acid mass fraction\n(kg kg-1), and T_K, the temperature in K. Output: h in\nJ kg-1. The helper h_mix_kJ_kg(w) gives the enthalpy of\nmixing in kJ kg-1 of solution, and h_fg_water_J_kg(T_K) gives\nthe latent heat of vaporisation of water in J kg-1.\n\n**How it works.** h(w, T) = c_p(w) · (T_K − T_REF) +\nh_mix(w) · 1000, where c_p(w) is the acid heat capacity from\nthe property functions above. The heat of mixing is\nh_mix = −1110 · w · sqrt(1 − w) kJ kg-1 (negative: mixing\nreleases heat). The column and the mixer use this same\nfunction, so the heat of mixing is counted once.\n\n**Equation and source.** The mixing form is a one-parameter\nfit with two secondary anchors: diluting 98% acid to 93%\nreleases about 120 kJ kg-1 of solution (this model gives\n105 kJ kg-1); diluting 98% acid to 50% releases about\n334 kJ kg-1 (this model gives 239 kJ kg-1). Status:\nillustrative — a fit to two secondary anchors, not a\nsourced correlation. The latent heat is\nh_fg = (2501 − 2.43 · (T_K − 273.15)) · 1000 J kg-1.\n\n**Theory.** Theory §5 (heat, mixer and cooler).\n\n```python\ndef h_mix_kJ_kg(w: float) -> float:\n    """Enthalpy of mixing of sulfuric-acid solution, kJ kg-1 of\n    solution, relative to pure liquid H2SO4 and pure liquid water at\n    298.15 K. Form h_mix = -1110 * w * (1-w)**0.5. Anchors (secondary\n    sources, status illustrative): diluting 98% acid to 93% releases\n    about 120 kJ kg-1 of solution; this model gives 105 kJ kg-1.\n    Diluting 98% acid to 50% releases about 334 kJ kg-1; this model\n    gives 239 kJ kg-1. The model is used identically in the column\n    and in the mixer, so heat is counted once."""\n    return -1110.0 * w * math.sqrt(max(0.0, 1.0 - w))\n```\n\n```python\ndef acid_enthalpy_J_kg(w: float, T_K: float) -> float:\n    """Specific enthalpy of an acid solution, J kg-1, reference pure\n    liquid H2SO4 and pure liquid water at 298.15 K."""\n    return (acid_cp_J_kg_K(w) * (T_K - T_REF)\n            + h_mix_kJ_kg(w) * 1000.0)\n```\n\n```python\ndef h_fg_water_J_kg(T_K: float) -> float:\n    """Latent heat of vaporisation of water, J kg-1."""\n    return (2501.0 - 2.43 * (T_K - 273.15)) * 1000.0\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'onda_wetted_area — Onda wetted area (wetting enters once, here)': mo.md('**What it computes.** The effective wetted area\nper packed volume, a_eff, in m2 m-3. Only the wetted part of\nthe packing transfers water, so a_eff — not the geometric\narea — is what the mass-transfer rate is based on. Wetting\nenters the whole model once, in this function.\n\n**Inputs and outputs.** Inputs: a_p, the geometric packing\narea per packed volume in m2 m-3; d_p, the nominal packing\nsize in m; sigma_c, the critical surface tension of the\npacking material in N m-1; rho_L, the liquid density in\nkg m-3; mu_L, the liquid viscosity in Pa s; u_L, the\nsuperficial liquid velocity in m s-1. Output: a_eff in\nm2 m-3.\n\n**How it works.** From the inputs the function forms three\ndimensionless groups: the liquid Reynolds number\nRe_L = rho_L · u_L / (mu_L · a_p), the Froude number\nFr_L = a_p · u_L^2 / g (g = 9.80665 m s-2), and the Weber\nnumber We_L = rho_L · u_L^2 / (a_p · sigma_L), where sigma_L\nis the acid surface tension (0.055 N m-1). The wetted\nfraction is a_w / a_p = 1 − exp(−1.45 · (sigma_c / sigma_L)^0.75\n· Re_L^0.1 · Fr_L^−0.05 · We_L^0.2), and a_eff is that\nfraction times a_p, capped to the range [0, 0.99] · a_p. If\nany group is zero or negative the function returns 0.\n\n**Equation and source.** Onda et al. (1968), as given in\nKooijman and Taylor, The ChemSep Book, ch. 18. Status:\nsourced correlation; illustrative where it is extrapolated\nto concentrated acid, whose viscosity lies outside the\nrange the correlation was validated over — the outlet is\na teaching prediction for the mass-transfer rate, not a\ndesign value.\n\n**Theory.** Theory §3 (transfer units) and Theory §7\n(two minimums: separation and wetting).\n\n```python\ndef onda_wetted_area(a_p: float, d_p: float, sigma_c: float,\n                     rho_L: float, mu_L: float, u_L: float) -> float:\n    """Effective wetted area per packed volume, m2 m-3 (Onda et al. 1968,\n    as given in Kooijman and Taylor, The ChemSep Book, ch. 18).\n    a_w/a_p = 1 - exp[-1.45 (sigma_c/sigma)^0.75 Re_L^0.1 Fr_L^-0.05\n    We_L^0.2]. Wetting enters the model once, here. u_L is the\n    superficial liquid velocity, m s-1."""\n    sigma_L = acid_sigma_N_m()\n    Re_L = rho_L * u_L / (mu_L * a_p) if u_L > 0 else 0.0\n    Fr_L = a_p * u_L ** 2 / G_GRAV if u_L > 0 else 0.0\n    We_L = rho_L * u_L ** 2 / (a_p * sigma_L) if u_L > 0 else 0.0\n    if Re_L <= 0 or Fr_L <= 0 or We_L <= 0:\n        return 0.0\n    exponent = (-1.45 * (sigma_c / sigma_L) ** 0.75\n                * Re_L ** 0.1 * Fr_L ** -0.05 * We_L ** 0.2)\n    frac = 1.0 - math.exp(exponent)\n    return min(max(frac, 0.0), 0.99) * a_p\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'onda_kG_m_s — Onda gas-phase mass-transfer coefficient': mo.md('**What it computes.** The gas-phase mass-transfer\ncoefficient k_G in m s-1. Together with the wetted area it\ngives the volumetric coefficient K_y · a_eff in\nmol m-3 s-1, which sets how fast water leaves the gas at\neach height.\n\n**Inputs and outputs.** Inputs: a_p, the geometric packing\narea in m2 m-3; d_p, the nominal packing size in m; rho_G,\nthe gas density in kg m-3; mu_G, the gas viscosity in\nPa s; u_G, the superficial gas velocity in m s-1; D_G, the\ngas-phase diffusivity of water in chlorine in m2 s-1.\nOutput: k_G in m s-1.\n\n**How it works.** The function forms the gas Reynolds\nnumber Re_G = rho_G · u_G / (mu_G · a_p) and the Schmidt\nnumber Sc_G = mu_G / (rho_G · D_G), then evaluates\nk_G = A · Re_G^0.7 · Sc_G^(1/3) · (a_p · D_G) ·\n(a_p · d_p)^−2, with A = 5.23 for d_p >= 0.012 m and\nA = 2.00 for smaller packings. The column code converts\nk_G to the area-based overall coefficient\nK_y = k_G · P / (R_GAS · T) in mol m-2 s-1, where P is the\nlocal total pressure in Pa, T the local temperature in K,\nand R_GAS = 8.314462618 J mol-1 K-1 is the gas constant.\n\n**Equation and source.** Onda et al. (1968). Status:\nsourced; illustrative where extrapolated to concentrated\nacid, as for the wetted area.\n\n**Theory.** Theory §3 (transfer units N_OG and effective\nHTU).\n\n```python\ndef onda_kG_m_s(a_p: float, d_p: float, rho_G: float, mu_G: float,\n                u_G: float, D_G: float) -> float:\n    """Gas-phase mass-transfer coefficient, m s-1 (Onda et al. 1968).\n    k_G = A Re_G^0.7 Sc_G^(1/3) (a_p D_G) (a_p d_p)^-2, A = 5.23 for\n    d_p >= 0.012 m. Re_G = rho_G u_G / (mu_G a_p),\n    Sc_G = mu_G / (rho_G D_G). u_G is the superficial gas velocity."""\n    A = 5.23 if d_p >= 0.012 else 2.00\n    Re_G = rho_G * u_G / (mu_G * a_p)\n    Sc_G = mu_G / (rho_G * D_G)\n    return (A * Re_G ** 0.7 * Sc_G ** (1.0 / 3.0)\n            * (a_p * D_G) * (a_p * d_p) ** -2.0)\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'gpdc_flooding — Leva/Eckert flooding velocity (GPDC)': mo.md('**What it computes.** The flooding velocity\nu_flood in m s-1 at one height in the bed, from the\nLeva/Eckert generalised pressure drop correlation (GPDC).\nThe flooding fraction at that height is u_G / u_flood,\nwhere u_G is the superficial gas velocity in m s-1; the\nlargest value along the bed is the reported maximum\nflooding fraction, and 80% of flooding is the teaching\nthreshold shown on the display.\n\n**Inputs and outputs.** Inputs: inp, the CaseInputs for the\ncase (which carries the packing choice); rho_G and rho_L,\nthe gas and liquid densities in kg m-3; mu_L, the liquid\nviscosity in Pa s; G_mass_kg_s and L_mass_kg_s, the gas\nand liquid mass flow rates in kg s-1. Outputs: the tuple\n(u_flood, F_LV), where F_LV is the flow parameter\n(dimensionless) defined below.\n\n**How it works.** The flow parameter is\nF_LV = (L / G) · sqrt(rho_G / (rho_L − rho_G)), with L and\nG the liquid and gas mass flow rates. The flooding capacity\nis ln Y_flood = −2.25 − 0.65 · ln F_LV − 0.06 · (ln F_LV)^2,\nand the flooding velocity is\nu_flood = sqrt(Y_flood · g · (rho_L − rho_G) /\n(Fp · mu_L,cP^0.1 · rho_G)), where g = 9.80665 m s-2 and\nFp is the packing factor (dimensionless) from the PACKINGS\ntable shown below. The viscosity term uses mu_L in\ncentipoise as a plain number, (mu_L / 1 mPa s)^0.1 — the\nPerry GPDC form, stated here so the test is reproducible.\nA non-positive gas or liquid flow raises\nInfeasibleStreamBalance.\n\n**Equation and source.** Leva/Eckert generalised pressure\ndrop correlation, as given in Perry\'s Chemical Engineers\'\nHandbook. Status: sourced. The packing data in PACKINGS\n(a_p, d_p, void fraction eps, Fp, sigma_c) are typical\nvendor/handbook values, status assumed/typical.\n\n**Theory.** Theory §4 (flooding and pressure drop) and\nTheory §7 (two minimums: separation and wetting).\n\n```python\ndef gpdc_flooding(inp: CaseInputs, rho_G: float, rho_L: float,\n                  mu_L: float, G_mass_kg_s: float,\n                  L_mass_kg_s: float) -> tuple[float, float]:\n    """Flooding velocity from the Leva/Eckert generalised pressure\n    drop correlation (GPDC). Flow parameter\n    F_LV = (L/G) * sqrt(rho_G / (rho_L - rho_G)); flooding capacity\n    ln Y_flood = -2.25 - 0.65 ln F_LV - 0.06 (ln F_LV)^2;\n    u_flood = sqrt(Y_flood g (rho_L - rho_G) /\n    (Fp (mu_L,cP)^0.1 rho_G)). The viscosity term uses mu_L in\n    centipoise (numerical value), i.e. (mu_L / 1 mPa s)^0.1, the\n    Perry GPDC form; this choice is stated so the test is\n    reproducible. Returns (u_flood, F_LV)."""\n    pack = PACKINGS[inp.packing]\n    Fp = pack["Fp"]\n    if L_mass_kg_s <= 0 or G_mass_kg_s <= 0:\n        raise InfeasibleStreamBalance("gas or liquid mass flow is not positive")\n    F_LV = (L_mass_kg_s / G_mass_kg_s) * math.sqrt(\n        rho_G / max(rho_L - rho_G, 1.0))\n    ln_flv = math.log(F_LV)\n    ln_Y = -2.25 - 0.65 * ln_flv - 0.06 * ln_flv ** 2\n    Y_flood = math.exp(ln_Y)\n    mu_cP = mu_L / 1.0e-3\n    u_flood = math.sqrt(Y_flood * G_GRAV * (rho_L - rho_G)\n                        / (Fp * mu_cP ** 0.1 * rho_G))\n    return u_flood, F_LV\n```\n\n**Data the function reads**\n\n```python\nPACKINGS = {\n    "raschig_25_ceramic": {\n        "label": "25 mm ceramic Raschig rings",\n        "a_p": 190.0, "d_p": 0.025, "eps": 0.73, "Fp": 480.0,\n        "sigma_c": 0.061, "status": "assumed/typical",\n    },\n    "pall_25_pp": {\n        "label": "25 mm polypropylene Pall rings",\n        "a_p": 205.0, "d_p": 0.025, "eps": 0.90, "Fp": 195.0,\n        "sigma_c": 0.033, "status": "assumed/typical",\n    },\n}\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'ergun_dp_per_m — Ergun pressure drop per metre': mo.md('**What it computes.** The pressure drop per metre\nof bed, in Pa m-1, at one height. Summed over the bed it\ngives the total pressure drop delta_P_Pa in Pa, and the top\npressure follows as P_top = P_base − delta_P_Pa.\n\n**Inputs and outputs.** Inputs: u_G, the superficial gas\nvelocity in m s-1; rho_G, the gas density in kg m-3; mu_G,\nthe gas viscosity in Pa s; eps, the packing void fraction\n(dimensionless); d_p, the nominal packing size in m;\nholdup, the liquid holdup fraction (dimensionless).\nOutput: the pressure drop per metre in Pa m-1.\n\n**How it works.** The Ergun equation for a dry bed has a\nviscous term 150 · (1 − eps)^2 / eps^3 · mu_G · u_G / d_p^2\nand an inertial term 1.75 · (1 − eps) / eps^3 ·\nrho_G · u_G^2 / d_p. The sum is multiplied by an\nirrigated-bed factor (1 + 10 · holdup); the column uses\nholdup = 0.06. A zero or negative gas velocity returns 0.\n\n**Equation and source.** Ergun equation. Status: sourced\nfor the dry-bed terms; the irrigated-bed factor is a\nsimplified teaching estimate, status assumed. The flooding\nfraction from the GPDC, not this pressure drop, is the\nhydraulic indicator used for assessment.\n\n**Theory.** Theory §4 (flooding and pressure drop).\n\n```python\ndef ergun_dp_per_m(u_G: float, rho_G: float, mu_G: float,\n                   eps: float, d_p: float, holdup: float) -> float:\n    """Pressure drop per metre, Pa m-1, Ergun equation for the dry bed\n    multiplied by an irrigated-bed factor (1 + 10 * holdup). The factor\n    is a simplified teaching estimate, status assumed; the flooding\n    fraction (GPDC) is the hydraulic indicator used for assessment,\n    not this pressure drop. holdup is the liquid holdup fraction."""\n    if u_G <= 0:\n        return 0.0\n    viscous = (150.0 * (1 - eps) ** 2 / eps ** 3\n               * mu_G * u_G / d_p ** 2)\n    inertial = (1.75 * (1 - eps) / eps ** 3\n                * rho_G * u_G ** 2 / d_p)\n    return (viscous + inertial) * (1.0 + 10.0 * holdup)\n```\n\n[Back to top ↑](#tabs-top)\n'),
        '_column_once — one upward integration along the bed': mo.md('**What it computes.** One pass up the packing,\nfrom the base (z = 0 m) to the top (z = Z m), returning the\nprofiles of gas moisture y_w, equilibrium moisture y_star,\nacid strength w, temperature T and pressure P, together with\nthe transfer units N_OG (dimensionless), the total pressure\ndrop in Pa, the maximum flooding fraction, and the top\ntemperature. This is the core of the model: everything else\nis bookkeeping around it.\n\n**Inputs and outputs.** Inputs: inp, the CaseInputs;\nw_B, the bottom-acid mass fraction (kg kg-1); T_B_K, the\nbottom-acid temperature in K; w_M, the mixed-acid mass\nfraction; M_kg_h, the mixed-acid flow in kg h-1;\nN_w_in_mol_s, the inlet water molar flow in mol s-1;\nG_dry_mol_s, the dry chlorine molar flow in mol s-1;\nP_base_Pa, the base pressure in Pa; T_g_in_K, the inlet\ngas temperature in K; and force_y_star_zero, a test flag\nthat sets y_star = 0 to check the limiting case. Output:\na dictionary of profile arrays and summary values.\n\n**How it works, step by step.** The bed is divided into\nn_steps equal steps of height dz = Z / n_steps.\nAt each height the code: (1) finds the local acid strength\nw from the acid balance — the acid mass flow is constant\nalong the bed, only water moves — and raises\nPropertyOutsideRange if w leaves [0.60, 0.99]; (2) finds\ny_star from p_star_water_Pa(w, T) / P; (3) evaluates the\nOnda wetted area and gas coefficient, giving\nK_y · a_eff in mol m-3 s-1; (4) evaluates the GPDC\nflooding fraction at that height and keeps the maximum.\nThen the transfer over the next step is integrated\nexactly for a constant local coefficient and equilibrium\nvalue: with alpha = K_y · a_eff · S · dz · (1 − y)^2 /\nG_dry, where S is the column cross-sectional area in m2,\nthe moisture becomes y_new = y_star +\n(y − y_star) · exp(−alpha), and the NTU increment for the\nstep is alpha itself. An explicit Euler step was tested\nand rejected: it gave a 42% spread in outlet moisture\nbetween 80 and 400 steps at fixed N_OG, while the\nexponential step makes the outlet grid-converged. If the\ndriving force y − y_star is zero or negative the step is\npinched and no water transfers. The pressure drop over\nthe step comes from ergun_dp_per_m. The temperature at\nthe next height follows from the adiabatic\ncombined-enthalpy invariant F = (gas enthalpy flow\nupward) − (liquid enthalpy flow downward), which is\nconstant along the adiabatic packing; T is found by\nbisection (40 iterations, bracket T ± 5 K, widened once\nto ± 20 K), and a failure to bracket raises\nSolverDidNotConverge. Gas and liquid share one local\ntemperature profile, T(z), with T_g(z) = T_L(z) = T(z).\n\n**Equation and source.** The NTU increment is the\nintegrand of Theory §3: N_OG is the integral from y_out\nto y_in of dy / (y − y_star), and H_OG,eff = Z / N_OG.\nStatus: sourced correlations assembled as above; the\nexponential step and the enthalpy invariant are the\nmodel\'s own numerical construction.\n\n**Theory.** Theory §2 (driving force), Theory §3\n(transfer units) and Theory §5 (heat — the adiabatic\ninvariant).\n\n```python\ndef _column_once(inp: CaseInputs, w_B: float, T_B_K: float, w_M: float,\n                 M_kg_h: float, N_w_in_mol_s: float, G_dry_mol_s: float,\n                 P_base_Pa: float, T_g_in_K: float,\n                 force_y_star_zero: bool = False) -> dict:\n    """Integrate the column once, bottom (z = 0) to top (z = Z).\n\n    Given bottom acid (w_B, T_B) and mixed acid (w_M, T_M is checked\n    at the top, not imposed here), integrate gas water flow, liquid\n    water flow, single temperature T(z) and pressure P(z). Temperature\n    at each step follows from the adiabatic combined-enthalpy invariant\n    F(z) = gas enthalpy flow upward - liquid enthalpy flow downward,\n    which is constant along the adiabatic packing. The caller shoots\n    on T_B so that the computed T(Z) equals T_M.\n\n    Returns profiles and the top state. Raises PropertyOutsideRange\n    if a local (w, T) leaves the EPA table range."""\n    pack = PACKINGS[inp.packing]\n    a_p, d_p, eps = pack["a_p"], pack["d_p"], pack["eps"]\n    S = math.pi * inp.D_m ** 2 / 4.0\n    dz = inp.Z_m / inp.n_steps\n    M_kg_s = M_kg_h / 3600.0\n    # Acid mass flow is constant along the bed (no acid transfer).\n    A_kg_s = M_kg_h * w_M / 3600.0\n    # Liquid water flow at the bottom, kg s-1, from w_B.\n    B_kg_s = A_kg_s / w_B\n    L_w_bottom_kg_s = B_kg_s - A_kg_s\n    # Gas inlet.\n    N_w = N_w_in_mol_s  # mol s-1 of water in the gas, at height z\n    # Combined enthalpy invariant at the bottom, W (J s-1). Gas\n    # enthalpy is per mole of wet gas; liquid enthalpy is per kg.\n    # Reference states: liquid water and liquid H2SO4 at 298.15 K;\n    # water vapour enthalpy includes h_fg at the local temperature.\n    def gas_enthalpy_flow(N_w_v: float, T_K: float, P_Pa: float) -> float:\n        y = N_w_v / (G_dry_mol_s + N_w_v)\n        h_cl2 = 33.9 * (T_K - T_REF)  # J mol-1\n        h_wvap = (h_fg_water_J_kg(T_K) * M_H2O\n                  + 33.6 * (T_K - T_REF))  # J mol-1\n        return (G_dry_mol_s * h_cl2 + N_w_v * h_wvap)\n\n    def liquid_enthalpy_flow(L_w_kg_s: float, T_K: float) -> float:\n        L_tot = A_kg_s + L_w_kg_s\n        w_loc = A_kg_s / L_tot if L_tot > 0 else w_B\n        return L_tot * acid_enthalpy_J_kg(w_loc, T_K)\n\n    # Bottom invariant: F = gas up - liquid down.\n    F_invariant = (gas_enthalpy_flow(N_w, T_g_in_K, P_base_Pa)\n                   - liquid_enthalpy_flow(L_w_bottom_kg_s, T_B_K))\n    # Profiles.\n    z = np.zeros(inp.n_steps + 1)\n    y_w_arr = np.zeros(inp.n_steps + 1)\n    y_star_arr = np.zeros(inp.n_steps + 1)\n    w_arr = np.zeros(inp.n_steps + 1)\n    T_arr = np.zeros(inp.n_steps + 1)\n    P_arr = np.zeros(inp.n_steps + 1)\n    drive_arr = np.zeros(inp.n_steps + 1)\n    Kya_arr = np.zeros(inp.n_steps + 1)\n    aeff_arr = np.zeros(inp.n_steps + 1)\n    P_Pa = P_base_Pa\n    T_K = T_B_K\n    N_OG = 0.0\n    delta_P_total = 0.0\n    f_flood_max = 0.0\n    f_flood_z = 0.0\n    for i in range(inp.n_steps + 1):\n        z[i] = i * dz\n        y = N_w / (G_dry_mol_s + N_w)\n        L_w_kg_s = L_w_bottom_kg_s - (N_w_in_mol_s - N_w) * M_H2O\n        L_tot_kg_s = A_kg_s + L_w_kg_s\n        w_loc = A_kg_s / L_tot_kg_s\n        if not (0.60 <= w_loc <= 0.99):\n            raise PropertyOutsideRange(\n                f"local acid mass fraction {w_loc:.4f} outside 0.60-0.99 "\n                f"at z = {z[i]:.2f} m")\n        if force_y_star_zero:\n            y_star = 0.0\n        else:\n            p_star = p_star_water_Pa(w_loc, T_K)\n            y_star = p_star / P_Pa\n        # Local gas properties and Onda coefficient.\n        M_avg = gas_molar_mass_kg_mol(y)\n        rho_G = P_Pa * M_avg / (R_GAS * T_K)\n        mu_G = 1.37e-5\n        G_total_mol_s = G_dry_mol_s + N_w\n        V_dot = G_total_mol_s * R_GAS * T_K / P_Pa\n        u_G = V_dot / S\n        D_G = 1.2e-5 * (T_K / 293.15) ** 1.75 * (125000.0 / P_Pa)\n        rho_L = acid_density_kg_m3(w_loc)\n        mu_L = acid_viscosity_Pa_s(w_loc)\n        # Liquid superficial velocity from the local total liquid flow.\n        u_L = (L_tot_kg_s / rho_L) / S\n        a_eff = onda_wetted_area(a_p, d_p, pack["sigma_c"],\n                                 rho_L, mu_L, u_L)\n        k_G = onda_kG_m_s(a_p, d_p, rho_G, mu_G, u_G, D_G)\n        K_y = k_G * P_Pa / (R_GAS * T_K)  # mol m-2 s-1\n        K_y_a = K_y * a_eff  # mol m-3 s-1\n        # Flooding (GPDC) at this height.\n        G_mass_kg_s = G_total_mol_s * M_avg\n        L_mass_kg_s = L_tot_kg_s\n        u_flood, _ = gpdc_flooding(inp, rho_G, rho_L, mu_L,\n                                   G_mass_kg_s, L_mass_kg_s)\n        f_flood = u_G / u_flood if u_flood > 0 else float("inf")\n        if f_flood > f_flood_max:\n            f_flood_max, f_flood_z = f_flood, z[i]\n        y_w_arr[i] = y\n        y_star_arr[i] = y_star\n        w_arr[i] = w_loc\n        T_arr[i] = T_K\n        P_arr[i] = P_Pa\n        drive_arr[i] = max(y - y_star, 0.0)\n        Kya_arr[i] = K_y_a\n        aeff_arr[i] = a_eff\n        if i == inp.n_steps:\n            break\n        # Transfer over the next step. The step is integrated exactly\n        # for constant local coefficient and equilibrium value:\n        # dN_w/dz = -K_y a S (y - y_star) with N_w = G_dry y/(1-y)\n        # gives dy/dz = -(K_y a S/G_dry)(1-y)^2 (y - y_star), hence\n        # y_new = y_star + (y - y_star) exp(-alpha) with\n        # alpha = K_y a S dz (1-y)^2 / G_dry. An explicit Euler step\n        # was tested and rejected: it gave a 42% spread in outlet\n        # moisture between 80 and 400 steps at fixed N_OG. The\n        # exponential step makes the outlet grid-converged (see tests).\n        # The NTU increment for the step is alpha itself.\n        drive = y - y_star\n        if drive <= 0.0:\n            # No transfer; pinched at this height.\n            N_w_new = N_w\n        else:\n            alpha = (K_y_a * S * dz / G_dry_mol_s) * (1.0 - y) ** 2\n            y_new = y_star + drive * math.exp(-alpha)\n            N_w_new = G_dry_mol_s * y_new / (1.0 - y_new)\n            N_OG += alpha\n        # Pressure drop over the step (Ergun, irrigated).\n        holdup = 0.06  # assumed liquid holdup fraction, teaching estimate\n        dp = ergun_dp_per_m(u_G, rho_G, mu_G, eps, d_p, holdup) * dz\n        P_new = P_Pa - dp\n        delta_P_total += dp\n        # Temperature at the next height from the adiabatic invariant:\n        # find T such that gas enthalpy up - liquid enthalpy down\n        # equals F_invariant, at the new flows. Solve by bisection on\n        # [T_K - 5, T_K + 5] K (temperature changes by ~0.01 K per step).\n        L_w_new = L_w_bottom_kg_s - (N_w_in_mol_s - N_w_new) * M_H2O\n\n        def _f_of_T(T_try: float) -> float:\n            return (gas_enthalpy_flow(N_w_new, T_try, P_new)\n                    - liquid_enthalpy_flow(L_w_new, T_try) - F_invariant)\n\n        lo, hi = T_K - 5.0, T_K + 5.0\n        flo, fhi = _f_of_T(lo), _f_of_T(hi)\n        if flo * fhi > 0:\n            # Invariant cannot be met in the bracket: widen once.\n            lo, hi = T_K - 20.0, T_K + 20.0\n            flo, fhi = _f_of_T(lo), _f_of_T(hi)\n            if flo * fhi > 0:\n                raise SolverDidNotConverge(\n                    "adiabatic temperature solve failed at "\n                    f"z = {z[i]:.2f} m")\n        for _ in range(40):\n            mid = 0.5 * (lo + hi)\n            fmid = _f_of_T(mid)\n            if fmid * flo <= 0:\n                hi = mid\n            else:\n                lo, flo = mid, fmid\n            if hi - lo < 1e-7:\n                break\n        T_K = 0.5 * (lo + hi)\n        N_w = N_w_new\n        P_Pa = P_new\n    return {\n        "z": z, "y_w": y_w_arr, "y_star": y_star_arr, "w": w_arr,\n        "T_K": T_arr, "P_Pa": P_arr, "drive": drive_arr,\n        "K_y_a": Kya_arr, "a_eff": aeff_arr, "N_OG": N_OG,\n        "N_w_out": N_w, "delta_P_Pa": delta_P_total,\n        "f_flood_max": f_flood_max, "f_flood_z": f_flood_z,\n        "T_top_K": T_arr[-1],\n    }\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'solve — the loop solver (successive substitution plus shooting)': mo.md('**What it computes.** The full case: given the\ninputs, solve the coupled column and acid loop and return a\nCaseResult with the outlet moisture, the five acid-stream\nflows, the transfer and hydraulic results, the mixer and\ncooler state, the residuals and the parameter status. It\nraises one of the three failure classes instead of\nreturning a result.\n\n**Inputs and outputs.** Input: inp, a CaseInputs object,\nplus the test flag force_y_star_zero (default False).\nOutput: a CaseResult. The first step is _validate, which\nchecks every input against its supported range.\n\n**How it works, step by step.** (1) Inlet moisture from\npure-water saturation: y_w,in = phi_in · p_sat(T_g,in) /\nP_base, where phi_in is the inlet relative saturation and\nT_g,in the inlet gas temperature. (2) The outer loop solves\nthe acid loop by successive substitution on the\nbottom-acid mass fraction w_B (kg kg-1), damped by 0.5,\nfor up to 60 iterations: from the current w_B and the\nwater transferred W (kg h-1) it forms the loop flows\nB = M + W, Q = f_purge · B, F = Q · w_B / w_F and\nR = B − Q, where M is the mixed-acid flow in kg h-1, B\nthe bottom-acid flow, Q the purge flow, F the fresh-acid\nflow and R the return-acid flow, and w_F is the fresh-acid\nmass fraction; then the mixed-acid strength\nw_M = (R · w_B + F · w_F) / M. (3) Inside each outer\niteration, an inner shooting solve finds the bottom\ntemperature T_B (K) so that the computed top temperature\nequals the specified mixed-acid temperature T_M: the\nbracket is [T_M, T_M + 15 K] capped at 313.15 K\n(40.00 deg C, the top of the EPA table range), solved\nwith Brent\'s method (brentq from scipy). (4) The loop\ncloses through the water balance w_B = w_F · (1 − W / Q),\nand the iteration stops when |Δw_B| < 1e-7 and\n|ΔW| < 1e-4 kg h-1. (5) The mixer balance then determines\nthe cooler outlet temperature T_cool_out: M · h(T_M, w_M)\n= R · h(T_cool_out, w_B) + F · h(T_F, w_F), again by\nbrentq; if T_cool_out would exceed T_B the case needs\nheating in the designated cooler, so heating_required is\nset and no cooling duty is reported. The cooler duty is\nQ_cool = R · (h_B − h_R,out) in W. (6) The outlet state\nis formed: ppm by mole and by mass, pass/fail against the\n150 ppm by mass target, and the dew point by inverting\np_sat(T) = y_out · P_top (reported as "below 0 deg C"\nwhen the required pressure is below the saturation\npressure at 0 deg C). (7) The residuals are the unrounded\nwhole-loop balances: water, acid, mixer mass, the loop\nw_B residual and the top-temperature residual.\n\n**Equation and source.** Successive substitution and\nBrent\'s method are standard numerical methods; the\nbalances are the model\'s own formulation. Status: the\ncorrelations inside are as listed for the functions above.\n\n**Theory.** Theory §5 (heat, mixer and cooler) and\nTheory §6 (the acid loop and the purge).\n\n```python\ndef solve(inp: CaseInputs, force_y_star_zero: bool = False) -> CaseResult:\n    """Solve one case. Returns a CaseResult, or raises one of the\n    three failure classes. The loop is solved by successive\n    substitution on bottom-acid mass fraction w_B (damped), with an\n    inner shooting solve on bottom temperature T_B so that the\n    computed top temperature equals T_M."""\n    _validate(inp)\n    pack = PACKINGS[inp.packing]\n    T_g_in_K = inp.T_g_in_C + 273.15\n    T_M_K = inp.T_M_C + 273.15\n    T_F_K = inp.T_F_C + 273.15\n    P_base_Pa = inp.P_base_kPa * 1000.0\n    # Inlet moisture from pure-water saturation (confirmed basis).\n    p_sat = p_sat_water_Pa(T_g_in_K)\n    y_w_in = inp.phi_in * p_sat / P_base_Pa\n    G_dry_mol_s = (inp.G_dry_mass_kg_h / 3600.0) / M_CL2\n    G_dry_mass_kg_s = inp.G_dry_mass_kg_h / 3600.0\n    N_w_in = y_w_in / (1.0 - y_w_in) * G_dry_mol_s\n    M_kg_h = inp.R_LG * inp.G_dry_mass_kg_h\n    # Outer iteration on w_B. Start from fresh acid diluted slightly.\n    w_B = inp.w_F - 0.01\n    W_kg_h = (N_w_in * M_H2O * 3600.0) * 0.99  # initial guess: ~all water\n    prof = None\n    T_B_K = T_M_K + 1.0\n    for outer in range(60):\n        # Loop flows from the current w_B and W.\n        B_kg_h = M_kg_h + W_kg_h\n        Q_kg_h = inp.f_purge * B_kg_h\n        F_kg_h = Q_kg_h * w_B / inp.w_F\n        if F_kg_h <= 0:\n            raise InfeasibleStreamBalance(\n                "calculated fresh-acid flow is not positive")\n        R_kg_h = B_kg_h - Q_kg_h\n        if R_kg_h <= 0:\n            raise InfeasibleStreamBalance(\n                "calculated return-acid flow is not positive")\n        # Note: R + F equals M only at the converged loop state (the\n        # difference is the outer-loop residual, driven to zero below);\n        # it is checked as a residual after convergence, not here.\n        w_M = (R_kg_h * w_B + F_kg_h * inp.w_F) / M_kg_h\n        if not (0.60 <= w_M <= 0.99):\n            raise PropertyOutsideRange(\n                f"mixed-acid mass fraction {w_M:.4f} outside 0.60-0.99")\n        # Inner shooting: find T_B so that T(Z) = T_M.\n        def _top_minus_TM(T_B_try: float) -> float:\n            p = _column_once(inp, w_B, T_B_try, w_M, M_kg_h,\n                             N_w_in, G_dry_mol_s, P_base_Pa, T_g_in_K,\n                             force_y_star_zero=force_y_star_zero)\n            return p["T_top_K"] - T_M_K\n\n        def _top_minus_TM_safe(T_B_try: float) -> float:\n            # Shooting trials may step above the EPA table range; for\n            # bracketing, a trial above the range counts as "top\n            # temperature above T_M" (the function increases with\n            # T_B). The final integration below is unwrapped, so a\n            # genuinely out-of-range case still raises\n            # PropertyOutsideRange.\n            try:\n                return _top_minus_TM(T_B_try)\n            except PropertyOutsideRange:\n                return 1.0e3\n\n        # Bracket capped at 313.15 K (40.00 deg C), the top of the\n        # EPA Table 1a range.\n        lo, hi = T_M_K, min(T_M_K + 15.0, 313.15)\n        flo, fhi = _top_minus_TM_safe(lo), _top_minus_TM_safe(hi)\n        if flo * fhi > 0:\n            raise SolverDidNotConverge(\n                "temperature shooting bracket has no sign change: "\n                f"g(T_M) = {flo:.3f} K, g(T_M + 15 K) = {fhi:.3f} K")\n        T_B_K = brentq(_top_minus_TM_safe, lo, hi, xtol=1e-6, rtol=1e-8,\n                        maxiter=60)\n        prof = _column_once(inp, w_B, T_B_K, w_M, M_kg_h,\n                            N_w_in, G_dry_mol_s, P_base_Pa, T_g_in_K,\n                            force_y_star_zero=force_y_star_zero)\n        # Water transferred in this column pass.\n        W_new = (N_w_in - prof["N_w_out"]) * M_H2O * 3600.0\n        B_new = M_kg_h + W_new\n        Q_new = inp.f_purge * B_new\n        if Q_new <= 0:\n            raise InfeasibleStreamBalance("purge flow is not positive")\n        # Loop water balance gives the updated w_B:\n        # w_B = w_F * (1 - W / Q). See the worked reference case.\n        w_B_new = inp.w_F * (1.0 - W_new / Q_new)\n        if not (0.0 < w_B_new < 1.0):\n            raise InfeasibleStreamBalance(\n                f"loop balance gives bottom-acid mass fraction "\n                f"{w_B_new:.4f}, outside (0, 1)")\n        if not (w_B_new < inp.w_F):\n            raise InfeasibleStreamBalance(\n                "bottom acid is not more dilute than fresh acid")\n        dw = w_B_new - w_B\n        dW = W_new - W_kg_h\n        # Damped update.\n        w_B = w_B + 0.5 * dw\n        W_kg_h = W_kg_h + 0.5 * dW\n        if abs(dw) < 1e-7 and abs(dW) < 1e-4:\n            break\n    else:\n        raise SolverDidNotConverge(\n            "outer loop on bottom-acid mass fraction did not converge "\n            "in 60 iterations")\n    # Recompute loop flows at the converged state, then the mixer and\n    # cooler. The mixer balance determines the cooler outlet\n    # temperature: M h(T_M, w_M) = R h(T_cool_out, w_B) + F h(T_F, w_F).\n    B_kg_h = M_kg_h + W_kg_h\n    Q_kg_h = inp.f_purge * B_kg_h\n    F_kg_h = Q_kg_h * w_B / inp.w_F\n    R_kg_h = B_kg_h - Q_kg_h\n    w_M = (R_kg_h * w_B + F_kg_h * inp.w_F) / M_kg_h\n    if abs((R_kg_h + F_kg_h) - M_kg_h) > 1.0:\n        raise SolverDidNotConverge(\n            "mixer mass balance does not close at convergence: "\n            f"R + F - M = {(R_kg_h + F_kg_h) - M_kg_h:.2f} kg h-1")\n\n    def _mixer_residual(T_cool_K: float) -> float:\n        return (R_kg_h * acid_enthalpy_J_kg(w_B, T_cool_K)\n                + F_kg_h * acid_enthalpy_J_kg(inp.w_F, T_F_K)\n                - M_kg_h * acid_enthalpy_J_kg(w_M, T_M_K))\n\n    # h increases with T, so the residual increases with T_cool_out.\n    lo, hi = T_M_K - 30.0, T_B_K + 5.0\n    flo, fhi = _mixer_residual(lo), _mixer_residual(hi)\n    heating_required = False\n    if flo * fhi > 0:\n        raise SolverDidNotConverge(\n            "mixer balance has no solution in the searched range")\n    T_cool_K = brentq(_mixer_residual, lo, hi, xtol=1e-7, rtol=1e-9,\n                      maxiter=80)\n    if T_cool_K > T_B_K:\n        # The return acid would have to be heated, not cooled, to\n        # reach the specified mixed-acid temperature.\n        heating_required = True\n    # Cooler duty: heat removed from the return stream, W. Positive\n    # means cooling. If heating is required, no cooler duty as cooling\n    # is reported (Q_cool is set to 0 and the flag carries the outcome).\n    h_B = acid_enthalpy_J_kg(w_B, T_B_K)\n    h_R_out = acid_enthalpy_J_kg(w_B, T_cool_K)\n    Q_cool_W = (R_kg_h / 3600.0) * (h_B - h_R_out) if not heating_required else 0.0\n    # Outlet state.\n    y_out = prof["y_w"][-1]\n    ppm_mol_out = y_out * 1e6\n    ppm_mass_out = ppm_mol_to_mass(ppm_mol_out)\n    target_pass = meets_target(ppm_mass_out)\n    # Dew point at top pressure: invert p_sat(T) = y_out * P_top.\n    # Only within the supported range; near the target the result is\n    # below 0 deg C and is reported as such in the secondary readout.\n    P_top_Pa = P_base_Pa - prof["delta_P_Pa"]\n    p_needed = y_out * P_top_Pa\n    dew: object\n    if p_needed <= p_sat_water_Pa(273.15):\n        dew = "below 0 deg C"\n    elif p_needed >= p_sat_water_Pa(313.15):\n        dew = "above 40 deg C"\n    else:\n        dew = brentq(lambda T: p_sat_water_Pa(T) - p_needed,\n                     273.15, 313.15, xtol=1e-6) - 273.15\n    # Residuals (whole-loop balances, unrounded).\n    water_in = F_kg_h * (1 - inp.w_F) + W_kg_h\n    water_out = Q_kg_h * (1 - w_B)\n    acid_in = F_kg_h * inp.w_F\n    acid_out = Q_kg_h * w_B\n    residuals = {\n        "water_balance_kg_h": water_in - water_out,\n        "water_balance_rel": ((water_in - water_out)\n                              / max(water_out, 1e-12)),\n        "acid_balance_kg_h": acid_in - acid_out,\n        "acid_balance_rel": ((acid_in - acid_out)\n                             / max(acid_out, 1e-12)),\n        "mixer_mass_kg_h": (R_kg_h + F_kg_h) - M_kg_h,\n        "loop_wB_residual": w_B - inp.w_F * (1.0 - W_kg_h / Q_kg_h),\n        "top_temperature_residual_K": prof["T_top_K"] - T_M_K,\n    }\n    status = {\n        "vapour_pressure": "sourced: EPA Table 1a, interpolated",\n        "mass_transfer": "sourced: Onda et al. 1968; extrapolated to "\n                         "concentrated acid (viscosity outside the "\n                         "correlated range) — outlet is illustrative "\n                         "for the mass-transfer rate",\n        "enthalpy": "illustrative: h_mix fitted to two secondary "\n                    "anchors (see model docstring)",\n        "packing": PACKINGS[inp.packing]["status"],\n        "geometry": "assumed teaching values (Z, D) / typical packing",\n        "target": "proposed course target, confirmed",\n        "inlet_basis": "pure-water saturation, confirmed",\n    }\n    return CaseResult(\n        inputs=inp, y_w_in=float(y_w_in), y_w_out=float(y_out),\n        ppm_mol_out=float(ppm_mol_out), ppm_mass_out=float(ppm_mass_out),\n        dew_point_C=dew, target_pass=bool(target_pass),\n        margin_ppm_mass=float(TARGET_PPM_MASS - ppm_mass_out),\n        w_M=w_M, w_B=w_B, F_kg_h=F_kg_h, R_kg_h=R_kg_h,\n        M_kg_h=M_kg_h, B_kg_h=B_kg_h, Q_kg_h=Q_kg_h,\n        W_trans_kg_h=W_kg_h, T_B_C=T_B_K - 273.15,\n        T_cool_out_C=T_cool_K - 273.15, Q_cool_W=Q_cool_W,\n        heating_required=heating_required,\n        N_OG=float(prof["N_OG"]),\n        H_OG_eff_m=float(inp.Z_m / prof["N_OG"]) if prof["N_OG"] > 0 else float("inf"),\n        delta_P_Pa=float(prof["delta_P_Pa"]),\n        P_top_kPa=P_top_Pa / 1000.0,\n        f_flood_max=float(prof["f_flood_max"]),\n        f_flood_z_m=float(prof["f_flood_z"]),\n        u_g_m_s=float((G_dry_mol_s + N_w_in) * R_GAS * T_g_in_K\n                      / P_base_Pa / (math.pi * inp.D_m ** 2 / 4.0)),\n        u_flood_m_s=0.0,  # filled below\n        a_eff_m2_m3=float(np.mean(prof["a_eff"])),\n        K_y_a_mol_m3_s=float(np.mean(prof["K_y_a"])),\n        wetting_fraction=float(np.mean(prof["a_eff"]) / pack["a_p"]),\n        z_m=prof["z"], y_w=prof["y_w"], y_star=prof["y_star"],\n        w_acid=prof["w"], T_C=prof["T_K"] - 273.15,\n        P_kPa=prof["P_Pa"] / 1000.0,\n        driving_force_ppm=(prof["y_w"] - prof["y_star"]) * 1e6,\n        residuals=residuals, status=status,\n    )\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'solve_case and fill_flooding — solve, then fill the display fields': mo.md('**What they compute.** solve_case is the one\ncall the notebook makes: it solves the case and fills in\nthe display fields. fill_flooding computes the inlet\nflooding velocity u_flood in m s-1 from the inlet state,\nusing the GPDC at the base conditions, and stores it on\nthe result. It is kept separate from solve so that solve\nstays readable.\n\n**Inputs and outputs.** solve_case takes inp, a\nCaseInputs object, and any keyword arguments passed to\nsolve (the test flag force_y_star_zero), and returns the\ncompleted CaseResult. fill_flooding takes a CaseResult\nand returns the same object with u_flood_m_s filled in.\n\n**How it works.** fill_flooding recomputes the inlet\nstate from the result: the bottom-acid strength w_B gives\nthe liquid density and viscosity; the inlet moisture\ny_w,in gives the mean gas molar mass and the gas density\nat the base pressure and inlet temperature; the total gas\nmass flow is the dry chlorine plus the inlet water. The\nGPDC flooding function is then called with the mixed-acid\nmass flow as the liquid flow.\n\n**Theory.** Theory §4 (flooding and pressure drop — the\ninlet flooding velocity is a display value) and Theory §1\n(the outlet state, including the dew point).\n\n```python\ndef solve_case(inp: CaseInputs, **kw) -> CaseResult:\n    """Solve and fill display fields."""\n    return fill_flooding(solve(inp, **kw))\n```\n\n```python\ndef fill_flooding(result: CaseResult) -> CaseResult:\n    """Fill the inlet flooding velocity (for display) from the inlet\n    state. Kept separate so solve() stays readable."""\n    inp = result.inputs\n    w = result.w_B\n    rho_L = acid_density_kg_m3(w)\n    mu_L = acid_viscosity_Pa_s(w)\n    y = result.y_w_in\n    M_avg = gas_molar_mass_kg_mol(y)\n    rho_G = inp.P_base_kPa * 1000.0 * M_avg / (R_GAS * (inp.T_g_in_C + 273.15))\n    # Total gas mass flow: dry chlorine plus inlet water.\n    N_w_in = result.y_w_in / (1.0 - result.y_w_in) * (\n        inp.G_dry_mass_kg_h / 3600.0 / M_CL2)\n    G_mass = (inp.G_dry_mass_kg_h / 3600.0\n              + N_w_in * M_H2O)\n    u_flood, _ = gpdc_flooding(inp, rho_G, rho_L, mu_L, G_mass,\n                               result.M_kg_h / 3600.0)\n    result.u_flood_m_s = float(u_flood)\n    return result\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'CaseInputs and CaseResult — the data the functions pass around': mo.md('**What they are.** Two dataclasses. CaseInputs\nholds one independent set of inputs: every field is a\nuser-set input, a fixed assumption, or a value with a\nstated status, and no field is calculated from another\ninput in the same object. CaseResult holds everything\ncalculated for one case.\n\n**CaseInputs fields (with SI units).** G_dry_mass_kg_h,\ndry chlorine mass flow in kg h-1 (default 5,000);\nT_g_in_C, inlet gas temperature in deg C (default 15.00);\nP_base_kPa, base pressure in kPa absolute (default 125);\nphi_in, inlet relative saturation, dimensionless\n(default 1.00); w_F, fresh-acid mass fraction, kg kg-1\n(default 0.98); R_LG, liquid-to-gas ratio\nM_mass / G_dry_mass in kg kg-1 (default 8.0, the single\ndefinition used everywhere); f_purge, purge fraction\n(default 0.05); T_M_C and T_F_C, mixed- and fresh-acid\ntemperatures in deg C (both default 20.00); Z_m, packed\nheight in m (default 1.00); D_m, column diameter in m\n(default 0.80); packing, a key into the PACKINGS table\n(default 25 mm ceramic Raschig rings); n_steps, the\nnumber of integration steps (default 200 in the model,\n80 in the live notebook solve — see the wiring section).\n\n**CaseResult fields.** y_w_in and y_w_out, the inlet and\noutlet water mole fractions (dimensionless); ppm_mol_out\nand ppm_mass_out, the outlet moisture in ppm by mole and\nby mass; dew_point_C, the dew point in deg C (or the\nstring "below 0 deg C"); target_pass and margin_ppm_mass\nagainst the 150 ppm by mass target; w_M and w_B, the\nmixed- and bottom-acid mass fractions; F_kg_h, R_kg_h,\nM_kg_h, B_kg_h, Q_kg_h and W_trans_kg_h, the five\nacid-stream flows and the water transferred, all in\nkg h-1; T_B_C and T_cool_out_C in deg C; Q_cool_W, the\ncooler duty in W, and heating_required; N_OG and\nH_OG_eff_m; delta_P_Pa and P_top_kPa; f_flood_max and\nf_flood_z_m; u_g_m_s and u_flood_m_s; a_eff_m2_m3,\nK_y_a_mol_m3_s and wetting_fraction; the profile arrays\nz_m, y_w, y_star, w_acid, T_C, P_kPa and\ndriving_force_ppm; and the residuals and status\ndictionaries.\n\n**Theory.** The field names are the symbols of the Theory\ntab; the values are defined there, in §1–§7.\n\n```python\nclass CaseInputs:\n    """One independent set of inputs. Every field is a user-set input,\n    a fixed assumption, or a value with a stated status; no field is\n    calculated from another input in this dataclass."""\n\n    G_dry_mass_kg_h: float = 5000.0  # assumed nominal stream\n    T_g_in_C: float = 15.00  # input in deg C, converted to 288.15 K\n    P_base_kPa: float = 125.0\n    phi_in: float = 1.00\n    w_F: float = 0.98\n    R_LG: float = 8.0  # M_mass / G_dry_mass, kg kg-1, single definition\n    f_purge: float = 0.05\n    T_M_C: float = 20.00  # input in deg C, converted to 293.15 K\n    T_F_C: float = 20.00\n    Z_m: float = 1.00  # assumed teaching value; adjustable on Geometry page\n    D_m: float = 0.80  # assumed teaching value; adjustable on Geometry page\n    packing: str = "raschig_25_ceramic"\n    n_steps: int = 200\n```\n\n```python\nclass CaseResult:\n    """Calculated quantities for one case. Flows are in kg h-1 unless\n    stated; mole fractions are dimensionless."""\n\n    inputs: CaseInputs\n    y_w_in: float\n    y_w_out: float\n    ppm_mol_out: float\n    ppm_mass_out: float\n    dew_point_C: object  # float, or the string "below 0 deg C"\n    target_pass: bool\n    margin_ppm_mass: float\n    w_M: float\n    w_B: float\n    F_kg_h: float\n    R_kg_h: float\n    M_kg_h: float\n    B_kg_h: float\n    Q_kg_h: float\n    W_trans_kg_h: float\n    T_B_C: float\n    T_cool_out_C: float\n    Q_cool_W: float\n    heating_required: bool\n    N_OG: float\n    H_OG_eff_m: float\n    delta_P_Pa: float\n    P_top_kPa: float\n    f_flood_max: float\n    f_flood_z_m: float\n    u_g_m_s: float\n    u_flood_m_s: float\n    a_eff_m2_m3: float\n    K_y_a_mol_m3_s: float\n    wetting_fraction: float\n    z_m: np.ndarray\n    y_w: np.ndarray\n    y_star: np.ndarray\n    w_acid: np.ndarray\n    T_C: np.ndarray\n    P_kPa: np.ndarray\n    driving_force_ppm: np.ndarray\n    residuals: dict = field(default_factory=dict)\n    status: dict = field(default_factory=dict)\n```\n\n[Back to top ↑](#tabs-top)\n'),
        'Notebook wiring — sidebar inputs to solve_case to KPIs and figures': mo.md('**What it does.** This section is not model.py:\nit is the notebook code that connects the sidebar controls\nto the model and the model back to the screen. The sidebar\ncell defines the number widgets (dry gas rate as a\npercentage of 5,000 kg h-1, inlet temperature, base\npressure, relative saturation, fresh-acid strength,\nliquid-to-gas ratio, purge fraction, mixed- and fresh-acid\ntemperatures) and the preset dropdown; each widget also\nreads a URL query parameter (gas, Tgin, Pbase, phi, wF,\nRLG, purge, TM, TF), clamped to its allowed range, so a\ncase can be shared as a link. The inputs-assembly cell\nturns the widget values into one CaseInputs object — a\ncleared number box has value None, so a helper falls back\nto the default instead of breaking the solve — with\nn_steps = 80 for the live solve (the worked reference case\nuses 200 steps; the outlet changes by less than 0.2%\nbetween 80 and 400 steps, so 80 keeps the page fast).\nThe solve cell calls solve_case(inputs) once and catches\nModelError: on a failure sim is None and the failure class\nand message are shown where the result would be, so no\nstale result from different inputs is ever displayed. The\nKPI cell then builds the four large live numbers from the\nsolved case — outlet moisture, N_OG, maximum flooding\nfraction with its height, and pressure drop — or dashes\nwith a note when the case did not solve. The figure cells\n(not shown here — they are plotly construction, not model\nlogic) build the moisture, acid, temperature and pressure\nprofiles from the same sim object, so every number and\nevery curve on the page comes from one solve.\n\n**Symbols.** sim is the solved CaseResult; sim_error is\nNone on success or a (failure class, message) pair on\nfailure; inputs is the CaseInputs built from the sidebar.\n\n**Theory.** The controls map to the Theory tab\'s "Column\ncontrol: which control moves which output" section.\n\n#### Sidebar inputs — number widgets and the preset dropdown\n\n```python\n@app.cell\ndef _(mo, qp):\n    def _q(key, default, lo, hi):\n        try:\n            v = float(qp.get(key, default))\n        except (TypeError, ValueError):\n            v = float(default)\n        return min(max(v, lo), hi)\n\n    gas_pct = mo.ui.slider(\n        50, 150, step=5, value=int(_q("gas", 100, 50, 150)),\n        label="Dry gas rate (% of 5,000 kg h-1 dry chlorine)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    T_g_in_C = mo.ui.slider(\n        10, 30, step=0.5, value=_q("Tgin", 15.0, 10, 30),\n        label="Inlet gas temperature (deg C)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    P_base_kPa = mo.ui.slider(\n        110, 160, step=1, value=_q("Pbase", 125, 110, 160),\n        label="Base pressure (kPa abs)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    phi_in = mo.ui.slider(\n        0.5, 1.0, step=0.05, value=_q("phi", 1.0, 0.5, 1.0),\n        label="Inlet relative saturation (1.00 = saturated)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    w_F_pct = mo.ui.slider(\n        90, 98.5, step=0.5, value=_q("wF", 98, 90, 98.5),\n        label="Fresh-acid strength (% by mass)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    R_LG = mo.ui.slider(\n        2, 20, step=0.5, value=_q("RLG", 8, 2, 20),\n        label="Liquid-to-gas ratio R_LG (kg mixed acid per kg dry gas)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    f_purge_pct = mo.ui.slider(\n        0.5, 20, step=0.5, value=_q("purge", 5, 0.5, 20),\n        label="Purge fraction (% of bottom acid withdrawn)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    T_M_C = mo.ui.slider(\n        10, 35, step=0.5, value=_q("TM", 20, 10, 35),\n        label="Mixed-acid temperature (deg C)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    T_F_C = mo.ui.slider(\n        10, 30, step=0.5, value=_q("TF", 20, 10, 30),\n        label="Fresh-acid temperature (deg C)",\n        debounce=True, show_value=True, include_input=True, full_width=True)\n    preset = mo.ui.dropdown(\n        options={\n            "Default case": "default",\n            "Warm saturated inlet, 25 deg C": "warm",\n            "Weak fresh acid, 85%": "weak",\n            "Short bed, Z = 0.45 m": "short",\n            "High gas rate, 150%": "highgas",\n        },\n        value="Default case",\n        label="Preset")\n    show_expl = mo.ui.checkbox(\n        label="Show the explanation for the guided comparison",\n        value=False)\n    return (\n        T_F_C,\n        T_M_C,\n        T_g_in_C,\n        P_base_kPa,\n        R_LG,\n        f_purge_pct,\n        gas_pct,\n        phi_in,\n        preset,\n        show_expl,\n        w_F_pct,\n    )\n```\n\n#### Inputs assembly — widgets to CaseInputs\n\n```python\n@app.cell\ndef _(\n    CaseInputs,\n    T_F_C,\n    T_M_C,\n    T_g_in_C,\n    P_base_kPa,\n    R_LG,\n    f_purge_pct,\n    gas_pct,\n    phi_in,\n    preset,\n    show_expl,\n    w_F_pct,\n):\n    def _v(widget, default):\n        # A cleared number box has value None; fall back to the\n        # default instead of breaking the solve.\n        return widget.value if widget.value is not None else default\n\n    inputs = CaseInputs(\n        G_dry_mass_kg_h=5000.0 * _v(gas_pct, 100) / 100.0,\n        T_g_in_C=_v(T_g_in_C, 15.0),\n        P_base_kPa=_v(P_base_kPa, 125),\n        phi_in=_v(phi_in, 1.0),\n        w_F=_v(w_F_pct, 98) / 100.0,\n        R_LG=_v(R_LG, 8),\n        f_purge=_v(f_purge_pct, 5) / 100.0,\n        T_M_C=_v(T_M_C, 20),\n        T_F_C=_v(T_F_C, 20),\n        n_steps=80,\n    )\n    preset_key = preset.value\n    show_explanation = show_expl.value\n    return inputs, preset_key, show_explanation\n```\n\n#### Solve — one call, failures caught, no stale result\n\n```python\n@app.cell\ndef _(ModelError, inputs, solve_case):\n    try:\n        sim = solve_case(inputs)\n        sim_error = None\n    except ModelError as exc:\n        sim = None\n        sim_error = (type(exc).__name__, str(exc))\n    return sim, sim_error\n```\n\n#### KPI row — four live numbers from the solved case\n\n```python\n@app.cell\ndef _(mo, sim, sim_error):\n    # KPI row, in the style of the reference site: four large live\n    # numbers above the tabs. It stays visible on every tab, like the\n    # sidebar.\n    if sim is None:\n        _kpi = [\n            ("—", "Outlet moisture"),\n            ("—", "Transfer units N_OG"),\n            ("—", "Maximum flooding fraction"),\n            ("—", "Pressure drop"),\n        ]\n        _kpi_note = "The case did not solve; no KPI values are shown."\n    else:\n        _pass = "passes" if sim.target_pass else "does not pass"\n        _kpi = [\n            (f"{sim.ppm_mol_out:.0f} ppm by mole",\n             f"Outlet moisture — {sim.ppm_mass_out:.1f} ppm by mass; "\n             f"{_pass} the 150 ppm by mass target"),\n            (f"{sim.N_OG:.3f}",\n             "Overall gas-phase transfer units N_OG"),\n            (f"{sim.f_flood_max:.3f}",\n             "Maximum flooding fraction, "\n             f"at z = {sim.f_flood_z_m:.2f} m"),\n            (f"{sim.delta_P_Pa:.0f} Pa", "Pressure drop across the bed"),\n        ]\n        _kpi_note = ""\n    _cards = "".join(\n        \'<div class="kpi-card" style="flex:1 1 160px;min-width:140px;">\'\n        f\'<div style="font-size:26px;font-weight:700;color:#1E293B;\'\n        f\'line-height:1.15;white-space:nowrap;">{value}</div>\'\n        f\'<div style="font-size:12px;color:#64748B;">{caption}</div>\'\n        "</div>"\n        for value, caption in _kpi\n    )\n    kpi_html = mo.Html(\n        \'<div style="display:flex;flex-wrap:wrap;gap:16px 24px;\'\n        \'padding:4px 0 14px;border-bottom:1px solid #E2E8F0;">\'\n        f"{_cards}</div>"\n        + (f\'<p style="font-size:12px;color:#64748B;">{_kpi_note}</p>\'\n           if _kpi_note else "")\n    )\n    kpi_html\n    return (kpi_html,)\n\n\n# ----------------------------------------------------------------------- tabs\n```\n\n[Back to top ↑](#tabs-top)\n'),
    })
    return (code_listings,)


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
