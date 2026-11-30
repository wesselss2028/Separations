"""Annotations for the Code-tab source listings.

Each entry describes one function (or one small group of functions)
from model.py, or the notebook's own solve/display wiring. The
annotation text here is hand-written; the code shown next to it is
NOT hand-written. build_notebook.py extracts the code from model.py
(and, for the wiring section, from notebook_template.py) at build
time and checks that the displayed code matches the code that runs,
so the listings cannot drift from the model.

Style notes
-----------
* Symbols are defined at first use in each section, with SI units.
  Each accordion section is self-contained, so a symbol is defined
  in every section that uses it.
* Equations are written in the same plain-prose style as the Theory
  tab (for example "y_star = p_star / P"); the code block next to
  the annotation shows the exact formula as it runs.
* Parameter status follows the model docstring: sourced (taken from
  a named, verifiable source), assumed (a round teaching value, or
  a simple fit, chosen before the outlet was computed), illustrative
  (a fit to secondary anchors, or a correlation used outside its
  validated range — the result is a teaching prediction, not a
  design value). Nothing is fitted to the outlet target.
"""

ANNOTATIONS = [
    {
        "id": "p_sat_water_Pa",
        "title": "p_sat_water_Pa — saturation pressure of pure water",
        "functions": ["p_sat_water_Pa"],
        "body": """**What it computes.** The saturation pressure of
pure water, p_sat, in pascal (Pa), at a temperature T_K in kelvin
(K). The saturation pressure is the partial pressure of water vapour
in equilibrium with liquid water at that temperature; it sets how
much water saturated gas can carry.

**Inputs and outputs.** Input: T_K, the temperature in K.
Output: p_sat in Pa. The function is used once per case, at the
inlet, to give the inlet moisture
y_w,in = phi_in · p_sat / P_base, where phi_in is the inlet
relative saturation (dimensionless, 1.00 = saturated) and P_base is
the absolute pressure at the base of the packing in Pa.

**How it works.** The temperature is converted to degrees Celsius,
T_C = T_K − 273.15, and checked against the supported range
−20 to 60 deg C; outside that range the function raises
PropertyOutsideRange instead of returning a number. Inside the
range it evaluates the Buck (1981) equation for saturation over
liquid water: p_hPa = 6.1121 · exp((18.678 − T_C / 234.5) ·
(T_C / (257.14 + T_C))), with the result in hectopascal (hPa),
then multiplies by 100 to give Pa.

**Equation and source.** Buck (1981), saturation vapour pressure
over liquid water. Status: sourced — checked against the NIST
WebBook value of 1.704 kPa at 288.15 K (15.00 deg C); agreement is
within 0.5% (see test_model.py).

**Theory.** Theory §1 (equilibrium moisture over acid) and
Theory §5 (heat, mixer and cooler — the dew point is found by
inverting this same function).""",
    },
    {
        "id": "p_star_water_Pa",
        "title": "p_star_water_Pa — equilibrium moisture over acid",
        "functions": ["p_star_water_Pa"],
        "data": ["_EPA_T_C", "_EPA_W", "_EPA_P_BAR", "_EPA_LOG10_P_BAR"],
        "body": """**What it computes.** The equilibrium partial
pressure of water over sulfuric acid, p_star, in Pa, at an acid
mass fraction w (kg of H2SO4 per kg of solution, dimensionless)
and a temperature T_K in K. Dividing p_star by the total pressure
P gives the equilibrium gas-phase water mole fraction,
y_star = p_star / P (dimensionless). The gap y_w − y_star is the
driving force that moves water from the gas into the acid.

**Inputs and outputs.** Inputs: w, the local acid mass fraction,
and T_K, the local temperature in K. Output: p_star in Pa.

**How it works.** The function interpolates bilinearly in
log10(p) on the EPA Table 1a grid shown in the data block below:
acid mass fractions w = 0.20, 0.40, 0.60, 0.80, 0.98 against
temperatures 0, 20, 40, 60 deg C, with total vapour pressures in
bar. The supported range is w in [0.60, 0.98] and T in [0, 40]
deg C; outside it the function raises PropertyOutsideRange and
never extrapolates. The table gives total vapour pressure, which
is used as the water partial pressure: below 80% acid the vapour
is essentially water, and at 98% the acid partial pressure is
about 18% of the total, so using the total overestimates p_star
by at most about 20% at 98% — conservative for drying, because
a larger p_star means a smaller driving force.

**Equation and source.** Bilinear interpolation of log10(p/bar)
in (w, T). Source: US EPA, EPA-745-R-97-007 (Nov 1997, updated
Mar 1998), Appendix 1, Table 1a. Status: sourced.

**Theory.** Theory §1 (equilibrium moisture over acid) and
Theory §2 (driving force).""",
    },
    {
        "id": "acid_properties",
        "title": "Acid property functions — density, viscosity, heat capacity, surface tension",
        "functions": ["acid_density_kg_m3", "acid_viscosity_Pa_s",
                      "acid_cp_J_kg_K", "acid_sigma_N_m"],
        "body": """**What they compute.** Four properties of a
sulfuric-acid solution at acid mass fraction w (kg kg-1,
dimensionless). The density rho_L is in kg m-3, the dynamic
viscosity mu_L in Pa s, the specific heat capacity c_p in
J kg-1 K-1, and the surface tension sigma in N m-1. These
properties feed the Onda correlation, the flooding correlation
and the enthalpy balances.

**Inputs and outputs.** Input: w, the acid mass fraction
(acid_sigma_N_m takes no input — the surface tension is a
constant 0.055 N m-1 over the teaching range). Outputs: the
property value in the SI unit above.

**How they work.** Each is a one-line fit, evaluated at the
local w:
- density: rho_L = 1020 + 830 · w kg m-3 (1,833 kg m-3 at
  w = 0.98);
- viscosity: mu_L = 1e-3 · exp(3.2 · w) Pa s (0.023 Pa s at
  w = 0.98, 20 deg C);
- heat capacity: c_p = (4.18 − 2.80 · w) · 1000 J kg-1 K-1
  (1,436 J kg-1 K-1 at w = 0.98);
- surface tension: sigma = 0.055 N m-1, constant.

**Equation and source.** Simple linear and exponential fits to
handbook values for concentrated sulfuric acid. Status: assumed
— round teaching fits, chosen before the outlet was computed,
not fitted to any result of this model.

**Theory.** Theory §1 (the equilibrium depends on w) and
Theory §5 (heat, mixer and cooler, where c_p is used).""",
    },
    {
        "id": "acid_enthalpy",
        "title": "acid_enthalpy_J_kg — solution enthalpy, including the heat of mixing",
        "functions": ["h_mix_kJ_kg", "acid_enthalpy_J_kg",
                      "h_fg_water_J_kg"],
        "body": """**What it computes.** The specific enthalpy h of
an acid solution in J kg-1, relative to pure liquid H2SO4 and
pure liquid water at T_REF = 298.15 K (25.00 deg C). The
enthalpy is what the column temperature solve and the mixer
balance are built on: heat released by absorption and dilution
warms the acid, and that warming is found from h.

**Inputs and outputs.** Inputs: w, the acid mass fraction
(kg kg-1), and T_K, the temperature in K. Output: h in
J kg-1. The helper h_mix_kJ_kg(w) gives the enthalpy of
mixing in kJ kg-1 of solution, and h_fg_water_J_kg(T_K) gives
the latent heat of vaporisation of water in J kg-1.

**How it works.** h(w, T) = c_p(w) · (T_K − T_REF) +
h_mix(w) · 1000, where c_p(w) is the acid heat capacity from
the property functions above. The heat of mixing is
h_mix = −1110 · w · sqrt(1 − w) kJ kg-1 (negative: mixing
releases heat). The column and the mixer use this same
function, so the heat of mixing is counted once.

**Equation and source.** The mixing form is a one-parameter
fit with two secondary anchors: diluting 98% acid to 93%
releases about 120 kJ kg-1 of solution (this model gives
105 kJ kg-1); diluting 98% acid to 50% releases about
334 kJ kg-1 (this model gives 239 kJ kg-1). Status:
illustrative — a fit to two secondary anchors, not a
sourced correlation. The latent heat is
h_fg = (2501 − 2.43 · (T_K − 273.15)) · 1000 J kg-1.

**Theory.** Theory §5 (heat, mixer and cooler).""",
    },
    {
        "id": "onda_wetted_area",
        "title": "onda_wetted_area — Onda wetted area (wetting enters once, here)",
        "functions": ["onda_wetted_area"],
        "body": """**What it computes.** The effective wetted area
per packed volume, a_eff, in m2 m-3. Only the wetted part of
the packing transfers water, so a_eff — not the geometric
area — is what the mass-transfer rate is based on. Wetting
enters the whole model once, in this function.

**Inputs and outputs.** Inputs: a_p, the geometric packing
area per packed volume in m2 m-3; d_p, the nominal packing
size in m; sigma_c, the critical surface tension of the
packing material in N m-1; rho_L, the liquid density in
kg m-3; mu_L, the liquid viscosity in Pa s; u_L, the
superficial liquid velocity in m s-1. Output: a_eff in
m2 m-3.

**How it works.** From the inputs the function forms three
dimensionless groups: the liquid Reynolds number
Re_L = rho_L · u_L / (mu_L · a_p), the Froude number
Fr_L = a_p · u_L^2 / g (g = 9.80665 m s-2), and the Weber
number We_L = rho_L · u_L^2 / (a_p · sigma_L), where sigma_L
is the acid surface tension (0.055 N m-1). The wetted
fraction is a_w / a_p = 1 − exp(−1.45 · (sigma_c / sigma_L)^0.75
· Re_L^0.1 · Fr_L^−0.05 · We_L^0.2), and a_eff is that
fraction times a_p, capped to the range [0, 0.99] · a_p. If
any group is zero or negative the function returns 0.

**Equation and source.** Onda et al. (1968), as given in
Kooijman and Taylor, The ChemSep Book, ch. 18. Status:
sourced correlation; illustrative where it is extrapolated
to concentrated acid, whose viscosity lies outside the
range the correlation was validated over — the outlet is
a teaching prediction for the mass-transfer rate, not a
design value.

**Theory.** Theory §3 (transfer units) and Theory §7
(two minimums: separation and wetting).""",
    },
    {
        "id": "onda_kG",
        "title": "onda_kG_m_s — Onda gas-phase mass-transfer coefficient",
        "functions": ["onda_kG_m_s"],
        "body": """**What it computes.** The gas-phase mass-transfer
coefficient k_G in m s-1. Together with the wetted area it
gives the volumetric coefficient K_y · a_eff in
mol m-3 s-1, which sets how fast water leaves the gas at
each height.

**Inputs and outputs.** Inputs: a_p, the geometric packing
area in m2 m-3; d_p, the nominal packing size in m; rho_G,
the gas density in kg m-3; mu_G, the gas viscosity in
Pa s; u_G, the superficial gas velocity in m s-1; D_G, the
gas-phase diffusivity of water in chlorine in m2 s-1.
Output: k_G in m s-1.

**How it works.** The function forms the gas Reynolds
number Re_G = rho_G · u_G / (mu_G · a_p) and the Schmidt
number Sc_G = mu_G / (rho_G · D_G), then evaluates
k_G = A · Re_G^0.7 · Sc_G^(1/3) · (a_p · D_G) ·
(a_p · d_p)^−2, with A = 5.23 for d_p >= 0.012 m and
A = 2.00 for smaller packings. The column code converts
k_G to the area-based overall coefficient
K_y = k_G · P / (R_GAS · T) in mol m-2 s-1, where P is the
local total pressure in Pa, T the local temperature in K,
and R_GAS = 8.314462618 J mol-1 K-1 is the gas constant.

**Equation and source.** Onda et al. (1968). Status:
sourced; illustrative where extrapolated to concentrated
acid, as for the wetted area.

**Theory.** Theory §3 (transfer units N_OG and effective
HTU).""",
    },
    {
        "id": "gpdc_flooding",
        "title": "gpdc_flooding — Leva/Eckert flooding velocity (GPDC)",
        "functions": ["gpdc_flooding"],
        "data": ["PACKINGS"],
        "body": """**What it computes.** The flooding velocity
u_flood in m s-1 at one height in the bed, from the
Leva/Eckert generalised pressure drop correlation (GPDC).
The flooding fraction at that height is u_G / u_flood,
where u_G is the superficial gas velocity in m s-1; the
largest value along the bed is the reported maximum
flooding fraction, and 80% of flooding is the teaching
threshold shown on the display.

**Inputs and outputs.** Inputs: inp, the CaseInputs for the
case (which carries the packing choice); rho_G and rho_L,
the gas and liquid densities in kg m-3; mu_L, the liquid
viscosity in Pa s; G_mass_kg_s and L_mass_kg_s, the gas
and liquid mass flow rates in kg s-1. Outputs: the tuple
(u_flood, F_LV), where F_LV is the flow parameter
(dimensionless) defined below.

**How it works.** The flow parameter is
F_LV = (L / G) · sqrt(rho_G / (rho_L − rho_G)), with L and
G the liquid and gas mass flow rates. The flooding capacity
is ln Y_flood = −2.25 − 0.65 · ln F_LV − 0.06 · (ln F_LV)^2,
and the flooding velocity is
u_flood = sqrt(Y_flood · g · (rho_L − rho_G) /
(Fp · mu_L,cP^0.1 · rho_G)), where g = 9.80665 m s-2 and
Fp is the packing factor (dimensionless) from the PACKINGS
table shown below. The viscosity term uses mu_L in
centipoise as a plain number, (mu_L / 1 mPa s)^0.1 — the
Perry GPDC form, stated here so the test is reproducible.
A non-positive gas or liquid flow raises
InfeasibleStreamBalance.

**Equation and source.** Leva/Eckert generalised pressure
drop correlation, as given in Perry's Chemical Engineers'
Handbook. Status: sourced. The packing data in PACKINGS
(a_p, d_p, void fraction eps, Fp, sigma_c) are typical
vendor/handbook values, status assumed/typical.

**Theory.** Theory §4 (flooding and pressure drop) and
Theory §7 (two minimums: separation and wetting).""",
    },
    {
        "id": "ergun_dp",
        "title": "ergun_dp_per_m — Ergun pressure drop per metre",
        "functions": ["ergun_dp_per_m"],
        "body": """**What it computes.** The pressure drop per metre
of bed, in Pa m-1, at one height. Summed over the bed it
gives the total pressure drop delta_P_Pa in Pa, and the top
pressure follows as P_top = P_base − delta_P_Pa.

**Inputs and outputs.** Inputs: u_G, the superficial gas
velocity in m s-1; rho_G, the gas density in kg m-3; mu_G,
the gas viscosity in Pa s; eps, the packing void fraction
(dimensionless); d_p, the nominal packing size in m;
holdup, the liquid holdup fraction (dimensionless).
Output: the pressure drop per metre in Pa m-1.

**How it works.** The Ergun equation for a dry bed has a
viscous term 150 · (1 − eps)^2 / eps^3 · mu_G · u_G / d_p^2
and an inertial term 1.75 · (1 − eps) / eps^3 ·
rho_G · u_G^2 / d_p. The sum is multiplied by an
irrigated-bed factor (1 + 10 · holdup); the column uses
holdup = 0.06. A zero or negative gas velocity returns 0.

**Equation and source.** Ergun equation. Status: sourced
for the dry-bed terms; the irrigated-bed factor is a
simplified teaching estimate, status assumed. The flooding
fraction from the GPDC, not this pressure drop, is the
hydraulic indicator used for assessment.

**Theory.** Theory §4 (flooding and pressure drop).""",
    },
    {
        "id": "column_once",
        "title": "_column_once — one upward integration along the bed",
        "functions": ["_column_once"],
        "body": """**What it computes.** One pass up the packing,
from the base (z = 0 m) to the top (z = Z m), returning the
profiles of gas moisture y_w, equilibrium moisture y_star,
acid strength w, temperature T and pressure P, together with
the transfer units N_OG (dimensionless), the total pressure
drop in Pa, the maximum flooding fraction, and the top
temperature. This is the core of the model: everything else
is bookkeeping around it.

**Inputs and outputs.** Inputs: inp, the CaseInputs;
w_B, the bottom-acid mass fraction (kg kg-1); T_B_K, the
bottom-acid temperature in K; w_M, the mixed-acid mass
fraction; M_kg_h, the mixed-acid flow in kg h-1;
N_w_in_mol_s, the inlet water molar flow in mol s-1;
G_dry_mol_s, the dry chlorine molar flow in mol s-1;
P_base_Pa, the base pressure in Pa; T_g_in_K, the inlet
gas temperature in K; and force_y_star_zero, a test flag
that sets y_star = 0 to check the limiting case. Output:
a dictionary of profile arrays and summary values.

**How it works, step by step.** The bed is divided into
n_steps equal steps of height dz = Z / n_steps.
At each height the code: (1) finds the local acid strength
w from the acid balance — the acid mass flow is constant
along the bed, only water moves — and raises
PropertyOutsideRange if w leaves [0.60, 0.99]; (2) finds
y_star from p_star_water_Pa(w, T) / P; (3) evaluates the
Onda wetted area and gas coefficient, giving
K_y · a_eff in mol m-3 s-1; (4) evaluates the GPDC
flooding fraction at that height and keeps the maximum.
Then the transfer over the next step is integrated
exactly for a constant local coefficient and equilibrium
value: with alpha = K_y · a_eff · S · dz · (1 − y)^2 /
G_dry, where S is the column cross-sectional area in m2,
the moisture becomes y_new = y_star +
(y − y_star) · exp(−alpha), and the NTU increment for the
step is alpha itself. An explicit Euler step was tested
and rejected: it gave a 42% spread in outlet moisture
between 80 and 400 steps at fixed N_OG, while the
exponential step makes the outlet grid-converged. If the
driving force y − y_star is zero or negative the step is
pinched and no water transfers. The pressure drop over
the step comes from ergun_dp_per_m. The temperature at
the next height follows from the adiabatic
combined-enthalpy invariant F = (gas enthalpy flow
upward) − (liquid enthalpy flow downward), which is
constant along the adiabatic packing; T is found by
bisection (40 iterations, bracket T ± 5 K, widened once
to ± 20 K), and a failure to bracket raises
SolverDidNotConverge. Gas and liquid share one local
temperature profile, T(z), with T_g(z) = T_L(z) = T(z).

**Equation and source.** The NTU increment is the
integrand of Theory §3: N_OG is the integral from y_out
to y_in of dy / (y − y_star), and H_OG,eff = Z / N_OG.
Status: sourced correlations assembled as above; the
exponential step and the enthalpy invariant are the
model's own numerical construction.

**Theory.** Theory §2 (driving force), Theory §3
(transfer units) and Theory §5 (heat — the adiabatic
invariant).""",
    },
    {
        "id": "solve",
        "title": "solve — the loop solver (successive substitution plus shooting)",
        "functions": ["solve"],
        "body": """**What it computes.** The full case: given the
inputs, solve the coupled column and acid loop and return a
CaseResult with the outlet moisture, the five acid-stream
flows, the transfer and hydraulic results, the mixer and
cooler state, the residuals and the parameter status. It
raises one of the three failure classes instead of
returning a result.

**Inputs and outputs.** Input: inp, a CaseInputs object,
plus the test flag force_y_star_zero (default False).
Output: a CaseResult. The first step is _validate, which
checks every input against its supported range.

**How it works, step by step.** (1) Inlet moisture from
pure-water saturation: y_w,in = phi_in · p_sat(T_g,in) /
P_base, where phi_in is the inlet relative saturation and
T_g,in the inlet gas temperature. (2) The outer loop solves
the acid loop by successive substitution on the
bottom-acid mass fraction w_B (kg kg-1), damped by 0.5,
for up to 60 iterations: from the current w_B and the
water transferred W (kg h-1) it forms the loop flows
B = M + W, Q = f_purge · B, F = Q · w_B / w_F and
R = B − Q, where M is the mixed-acid flow in kg h-1, B
the bottom-acid flow, Q the purge flow, F the fresh-acid
flow and R the return-acid flow, and w_F is the fresh-acid
mass fraction; then the mixed-acid strength
w_M = (R · w_B + F · w_F) / M. (3) Inside each outer
iteration, an inner shooting solve finds the bottom
temperature T_B (K) so that the computed top temperature
equals the specified mixed-acid temperature T_M: the
bracket is [T_M, T_M + 15 K] capped at 313.15 K
(40.00 deg C, the top of the EPA table range), solved
with Brent's method (brentq from scipy). (4) The loop
closes through the water balance w_B = w_F · (1 − W / Q),
and the iteration stops when |Δw_B| < 1e-7 and
|ΔW| < 1e-4 kg h-1. (5) The mixer balance then determines
the cooler outlet temperature T_cool_out: M · h(T_M, w_M)
= R · h(T_cool_out, w_B) + F · h(T_F, w_F), again by
brentq; if T_cool_out would exceed T_B the case needs
heating in the designated cooler, so heating_required is
set and no cooling duty is reported. The cooler duty is
Q_cool = R · (h_B − h_R,out) in W. (6) The outlet state
is formed: ppm by mole and by mass, pass/fail against the
12.5 ppm by mass target, and the dew point by inverting
p_sat(T) = y_out · P_top (reported as "below 0 deg C"
when the required pressure is below the saturation
pressure at 0 deg C). (7) The residuals are the unrounded
whole-loop balances: water, acid, mixer mass, the loop
w_B residual and the top-temperature residual.

**Equation and source.** Successive substitution and
Brent's method are standard numerical methods; the
balances are the model's own formulation. Status: the
correlations inside are as listed for the functions above.

**Theory.** Theory §5 (heat, mixer and cooler) and
Theory §6 (the acid loop and the purge).""",
    },
    {
        "id": "solve_case",
        "title": "solve_case and fill_flooding — solve, then fill the display fields",
        "functions": ["solve_case", "fill_flooding"],
        "body": """**What they compute.** solve_case is the one
call the notebook makes: it solves the case and fills in
the display fields. fill_flooding computes the inlet
flooding velocity u_flood in m s-1 from the inlet state,
using the GPDC at the base conditions, and stores it on
the result. It is kept separate from solve so that solve
stays readable.

**Inputs and outputs.** solve_case takes inp, a
CaseInputs object, and any keyword arguments passed to
solve (the test flag force_y_star_zero), and returns the
completed CaseResult. fill_flooding takes a CaseResult
and returns the same object with u_flood_m_s filled in.

**How it works.** fill_flooding recomputes the inlet
state from the result: the bottom-acid strength w_B gives
the liquid density and viscosity; the inlet moisture
y_w,in gives the mean gas molar mass and the gas density
at the base pressure and inlet temperature; the total gas
mass flow is the dry chlorine plus the inlet water. The
GPDC flooding function is then called with the mixed-acid
mass flow as the liquid flow.

**Theory.** Theory §4 (flooding and pressure drop — the
inlet flooding velocity is a display value) and Theory §1
(the outlet state, including the dew point).""",
    },
    {
        "id": "case_data",
        "title": "CaseInputs and CaseResult — the data the functions pass around",
        "functions": ["CaseInputs", "CaseResult"],
        "body": """**What they are.** Two dataclasses. CaseInputs
holds one independent set of inputs: every field is a
user-set input, a fixed assumption, or a value with a
stated status, and no field is calculated from another
input in the same object. CaseResult holds everything
calculated for one case.

**CaseInputs fields (with SI units).** G_dry_mass_kg_h,
dry chlorine mass flow in kg h-1 (default 5,000);
T_g_in_C, inlet gas temperature in deg C (default 15.00);
P_base_kPa, base pressure in kPa absolute (default 125);
phi_in, inlet relative saturation, dimensionless
(default 1.00); w_F, fresh-acid mass fraction, kg kg-1
(default 0.98); R_LG, liquid-to-gas ratio
M_mass / G_dry_mass in kg kg-1 (default 8.0, the single
definition used everywhere); f_purge, purge fraction
(default 0.05); T_M_C and T_F_C, mixed- and fresh-acid
temperatures in deg C (both default 20.00); Z_m, packed
height in m (default 1.00); D_m, column diameter in m
(default 0.80); packing, a key into the PACKINGS table
(default 25 mm ceramic Raschig rings); n_steps, the
number of integration steps (default 200 in the model,
80 in the live notebook solve — see the wiring section).

**CaseResult fields.** y_w_in and y_w_out, the inlet and
outlet water mole fractions (dimensionless); ppm_mol_out
and ppm_mass_out, the outlet moisture in ppm by mole and
by mass; dew_point_C, the dew point in deg C (or the
string "below 0 deg C"); target_pass and margin_ppm_mass
against the 12.5 ppm by mass target; w_M and w_B, the
mixed- and bottom-acid mass fractions; F_kg_h, R_kg_h,
M_kg_h, B_kg_h, Q_kg_h and W_trans_kg_h, the five
acid-stream flows and the water transferred, all in
kg h-1; T_B_C and T_cool_out_C in deg C; Q_cool_W, the
cooler duty in W, and heating_required; N_OG and
H_OG_eff_m; delta_P_Pa and P_top_kPa; f_flood_max and
f_flood_z_m; u_g_m_s and u_flood_m_s; a_eff_m2_m3,
K_y_a_mol_m3_s and wetting_fraction; the profile arrays
z_m, y_w, y_star, w_acid, T_C, P_kPa and
driving_force_ppm; and the residuals and status
dictionaries.

**Theory.** The field names are the symbols of the Theory
tab; the values are defined there, in §1–§7.""",
    },
    {
        "id": "wiring",
        "title": "Notebook wiring — sidebar inputs to solve_case to KPIs and figures",
        "functions": [],
        "wiring": [
            {
                "label": "Sidebar inputs — number widgets and the preset dropdown",
                "marker": 'label="Dry gas rate (% of 5,000 kg h-1 dry chlorine)"',
            },
            {
                "label": "Inputs assembly — widgets to CaseInputs",
                "marker": "inputs = CaseInputs(\n        G_dry_mass_kg_h=5000.0",
            },
            {
                "label": "Solve — one call, failures caught, no stale result",
                "marker": "sim = solve_case(inputs)",
            },
            {
                "label": "KPI row — four live numbers from the solved case",
                "marker": "KPI row, in the style of the reference site",
            },
        ],
        "body": """**What it does.** This section is not model.py:
it is the notebook code that connects the sidebar controls
to the model and the model back to the screen. The sidebar
cell defines the number widgets (dry gas rate as a
percentage of 5,000 kg h-1, inlet temperature, base
pressure, relative saturation, fresh-acid strength,
liquid-to-gas ratio, purge fraction, mixed- and fresh-acid
temperatures) and the preset dropdown; each widget also
reads a URL query parameter (gas, Tgin, Pbase, phi, wF,
RLG, purge, TM, TF), clamped to its allowed range, so a
case can be shared as a link. The inputs-assembly cell
turns the widget values into one CaseInputs object — a
cleared number box has value None, so a helper falls back
to the default instead of breaking the solve — with
n_steps = 80 for the live solve (the worked reference case
uses 200 steps; the outlet changes by less than 0.2%
between 80 and 400 steps, so 80 keeps the page fast).
The solve cell calls solve_case(inputs) once and catches
ModelError: on a failure sim is None and the failure class
and message are shown where the result would be, so no
stale result from different inputs is ever displayed. The
KPI cell then builds the four large live numbers from the
solved case — outlet moisture, N_OG, maximum flooding
fraction with its height, and pressure drop — or dashes
with a note when the case did not solve. The figure cells
(not shown here — they are plotly construction, not model
logic) build the moisture, acid, temperature and pressure
profiles from the same sim object, so every number and
every curve on the page comes from one solve.

**Symbols.** sim is the solved CaseResult; sim_error is
None on success or a (failure class, message) pair on
failure; inputs is the CaseInputs built from the sidebar.

**Theory.** The controls map to the Theory tab's "Column
control: which control moves which output" section.""",
    },
]
