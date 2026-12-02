# Chlorine drying tower — reference model (Python only)
"""Reference model for a single packed-bed chlorine drying tower.

Scope (version 1): one steady-state packed section, one explicit acid
loop, one proposed moisture target, no sensitivity analysis. The model
is a teaching model, not a plant design calculation.

Symbol definitions (SI units unless stated otherwise)
------------------------------------------------------
z                 height measured from the base of the packing, m
Z                 packed height, m
D                 column diameter, m
S                 column cross-sectional area, m2
G_dry             dry chlorine molar flow rate, mol s-1
G_dry_mass        dry chlorine mass flow rate, kg h-1
G_total           total wet-gas molar flow rate, mol s-1
y_w               gas-phase water mole fraction, dimensionless
y_star            equilibrium gas-phase water mole fraction, dimensionless
y_w_in            inlet water mole fraction, dimensionless
y_w_out           outlet water mole fraction, dimensionless
phi_in            inlet relative saturation, dimensionless
p_sat             saturation pressure of pure water, Pa
p_star            equilibrium partial pressure of water over acid, Pa
P                 total absolute pressure, Pa
P_base            absolute pressure at the base of the packing, Pa
T                 local temperature (gas and liquid, single profile), K
T_g_in            inlet gas temperature, K
T_M               mixed-acid temperature (acid entering the packing), K
T_F               fresh-acid temperature, K
T_cool_out        cooler outlet temperature (cooled return acid), K
T_B               bottom-acid temperature, K
w                 sulfuric-acid mass fraction of a solution, kg kg-1
w_F               fresh-acid mass fraction, kg kg-1
w_M               mixed-acid mass fraction, kg kg-1
w_B               bottom-acid mass fraction, kg kg-1
F                 fresh-acid mass flow rate, kg h-1
R                 return-acid mass flow rate, kg h-1
M_mass            mixed-acid mass flow rate, kg h-1
B_mass            bottom-acid mass flow rate, kg h-1
Q_mass            purge-acid mass flow rate, kg h-1
f_purge           purge fraction, purge mass flow / bottom mass flow
R_LG              liquid-to-gas ratio, M_mass / G_dry_mass, kg kg-1
W_trans           water transferred from gas to acid, kg h-1
K_y               area-based overall gas-phase coefficient, mol m-2 s-1
a_eff             effective wetted area per packed volume, m2 m-3
a_geom            geometric packing area per packed volume, m2 m-3
K_y_a             volumetric overall coefficient, K_y * a_eff, mol m-3 s-1
N_OG              number of overall gas-phase transfer units, dimensionless
H_OG_eff          effective height of a transfer unit, Z / N_OG, m
f_flood           maximum local flooding fraction, dimensionless
Q_cool            cooler duty, W
h                 specific enthalpy of an acid solution, J kg-1

Failure classes
---------------
ModelError is the base class. InfeasibleStreamBalance, PropertyOutsideRange
and SolverDidNotConverge are distinct outcomes. No result is returned
for a failed case; the interface must show the failure where the result
would normally appear, and must label any retained curve "Previous valid case".

Parameter status
----------------
sourced   : value or correlation taken from a named, verifiable source.
assumed   : round teaching value, chosen before the outlet was computed.
fitted    : value determined from a named observation (none in version 1;
            nothing is fitted to the outlet target).
"""

from __future__ import annotations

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
