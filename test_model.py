"""Verification tests for the chlorine drying tower reference model.

Run:  .venv/bin/python -m pytest test_model.py -v
or:    .venv/bin/python test_model.py

Acceptance criteria (from the build specification):
- Property checks reproduce independently checked values in the stated
  units and range.
- Conservation residuals are reported against stated tolerances.
- Outlet moisture itself has a numerical acceptance criterion; a
  residual that looks small relative to total chlorine throughput can
  still be large relative to a trace-moisture target.
- Grid refinement includes near-target cases.
- Failure and recovery are tested as a student sees them.
"""
import math
import sys

import model
from model import (CaseInputs, InfeasibleStreamBalance,
                   PropertyOutsideRange, SolverDidNotConverge,
                   solve_case)

PASS = []


def check(name, ok, detail=""):
    PASS.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
    return ok


def test_properties():
    # NIST WebBook: saturation pressure of pure water at 288.15 K
    # (15.00 deg C) is 1.704 kPa; at 273.15 K it is 0.611 kPa.
    p15 = model.p_sat_water_Pa(288.15)
    check("p_sat 15.00 C", abs(p15 - 1704.0) / 1704.0 < 0.005,
          f"{p15:.1f} Pa vs 1704 Pa")
    p0 = model.p_sat_water_Pa(273.15)
    check("p_sat 0 C", abs(p0 - 611.0) / 611.0 < 0.01, f"{p0:.1f} Pa vs 611 Pa")
    # ppm-basis conversions (trace water in chlorine).
    check("12.5 ppm mass -> mol", abs(model.ppm_mass_to_mol(12.5) - 49.2) < 0.2,
          f"{model.ppm_mass_to_mol(12.5):.2f} ppm mol")
    check("10 ppm mol -> mass", abs(model.ppm_mol_to_mass(10.0) - 2.54) < 0.02,
          f"{model.ppm_mol_to_mass(10.0):.2f} ppm mass")
    # Inlet moisture at the default: 1.704 kPa / 125 kPa = 13,632 ppm mol.
    y_in = 1704.0 / 125000.0
    check("inlet 13,632 ppm mol (NIST value)",
          abs(y_in * 1e6 - 13632) < 1.0, f"{y_in * 1e6:.0f} ppm mol")
    # EPA Table 1a total vapour pressure at 20 deg C (68 deg F).
    check("p_star 98% 20C", abs(model.p_star_water_Pa(0.98, 293.15) - 0.0121) / 0.0121 < 0.05,
          f"{model.p_star_water_Pa(0.98, 293.15):.4f} Pa vs 0.0121 Pa")
    check("p_star 80% 20C", abs(model.p_star_water_Pa(0.80, 293.15) - 11.5) / 11.5 < 0.05,
          f"{model.p_star_water_Pa(0.80, 293.15):.2f} Pa vs 11.5 Pa")
    check("p_star 60% 20C", abs(model.p_star_water_Pa(0.60, 293.15) - 367.0) / 367.0 < 0.05,
          f"{model.p_star_water_Pa(0.60, 293.15):.1f} Pa vs 367 Pa")


def test_default_case():
    r = solve_case(CaseInputs())
    check("default y_in", abs(r.y_w_in * 1e6 - 13632) / 13632 < 0.005,
          f"{r.y_w_in * 1e6:.0f} ppm mol")
    check("default passes target", bool(r.target_pass) is True
          and r.ppm_mass_out < 12.5, f"{r.ppm_mass_out:.3f} ppm mass")
    check("water balance rel < 1e-4",
          abs(r.residuals["water_balance_rel"]) < 1e-4,
          f"{r.residuals['water_balance_rel']:.2e}")
    check("acid balance rel < 1e-6",
          abs(r.residuals["acid_balance_rel"]) < 1e-6,
          f"{r.residuals['acid_balance_rel']:.2e}")
    check("mixer mass residual < 0.01 kg/h",
          abs(r.residuals["mixer_mass_kg_h"]) < 0.01,
          f"{r.residuals['mixer_mass_kg_h']:.2e} kg/h")
    check("top temperature residual < 1e-3 K",
          abs(r.residuals["top_temperature_residual_K"]) < 1e-3,
          f"{r.residuals['top_temperature_residual_K']:.2e} K")
    check("mixed acid is not fresh acid",
          abs(r.w_M - 0.98) > 0.005 and r.w_M < 0.98,
          f"w_M = {r.w_M * 100:.3f}% vs fresh 98%")
    check("bottom acid more dilute than mixed",
          r.w_B < r.w_M, f"w_B = {r.w_B * 100:.3f}% < w_M = {r.w_M * 100:.3f}%")
    check("no heating required at default", r.heating_required is False,
          f"T_cool = {r.T_cool_out_C:.2f} deg C < T_B = {r.T_B_C:.2f} deg C")
    check("flooding below threshold", r.f_flood_max < 0.80,
          f"f_flood,max = {r.f_flood_max:.3f} at z = {r.f_flood_z_m:.2f} m")
    check("dew point below 0 deg C", r.dew_point_C == "below 0 deg C",
          f"dew = {r.dew_point_C}")
    # Profiles go the right way.
    y = r.y_w
    check("moisture falls upward", bool((y[1:] < y[:-1]).all()),
          f"y(0) = {y[0] * 1e6:.0f} -> y(Z) = {y[-1] * 1e6:.2f} ppm mol")
    check("acid strength rises upward", bool((r.w_acid[1:] > r.w_acid[:-1]).all()),
          f"w(0) = {r.w_acid[0] * 100:.3f}% -> w(Z) = {r.w_acid[-1] * 100:.3f}%")
    # Temperature: the single-temperature profile has a small maximum
    # just above the base (heat release is concentrated where the
    # driving force is largest, and the cold gas inlet at 15 deg C
    # differs from the liquid outlet at the same plane). It then falls
    # monotonically to the top temperature.
    import numpy as _np
    i_max = int(_np.argmax(r.T_C))
    check("temperature maximum is near the base",
          r.z_m[i_max] <= 0.05 * r.inputs.Z_m
          and r.T_C[i_max] - r.T_C[0] < 0.5,
          f"T_max = {r.T_C[i_max]:.2f} deg C at z = {r.z_m[i_max]:.3f} m, "
          f"T(0) = {r.T_C[0]:.2f} deg C")
    check("temperature falls from base to top overall",
          r.T_C[-1] < r.T_C[0],
          f"T(0) = {r.T_C[0]:.2f} -> T(Z) = {r.T_C[-1]:.2f} deg C")
    check("temperature falls monotonically above z = 0.05 m",
          bool((_np.diff(r.T_C[r.z_m >= 0.05]) <= 1e-9).all()), "")
    check("pressure falls upward", bool((r.P_kPa[1:] < r.P_kPa[:-1]).all()),
          f"P(0) = {r.P_kPa[0]:.2f} -> P(Z) = {r.P_kPa[-1]:.2f} kPa")
    # Largest driving force is at the bottom (first-question answer).
    i_max = int(r.driving_force_ppm.argmax())
    check("largest driving force at the bottom", i_max == 0,
          f"max at z = {r.z_m[i_max]:.2f} m, "
          f"{r.driving_force_ppm[i_max]:.0f} ppm")


def test_grid_refinement():
    outs = {}
    nogs = {}
    for n in (40, 80, 200, 400):
        r = solve_case(CaseInputs(n_steps=n))
        outs[n] = r.ppm_mol_out
        nogs[n] = r.N_OG
    spread = (max(outs.values()) - min(outs.values())) / outs[200]
    check("grid: outlet spread < 1% (40-400 steps)", spread < 0.01,
          f"{outs} spread {spread * 100:.2f}%")
    spread_n = (max(nogs.values()) - min(nogs.values())) / nogs[200]
    check("grid: N_OG spread < 0.5%", spread_n < 0.005,
          f"{nogs} spread {spread_n * 100:.2f}%")
    # Near-target case (short bed, Z = 0.45 m): outlet near the target.
    outs_nt = {}
    for n in (80, 200):
        r = solve_case(CaseInputs(Z_m=0.45, n_steps=n))
        outs_nt[n] = r.ppm_mol_out
    spread_nt = abs(outs_nt[80] - outs_nt[200]) / outs_nt[200]
    check("grid: near-target outlet spread < 2%", spread_nt < 0.02,
          f"{outs_nt} spread {spread_nt * 100:.2f}%")
    check("near-target case fails target (Z = 0.45 m)",
          bool(solve_case(CaseInputs(Z_m=0.45)).target_pass) is False,
          f"y_out = {solve_case(CaseInputs(Z_m=0.45)).ppm_mass_out:.1f} ppm mass")


def test_limiting_case():
    # y_star forced to zero: N_OG must equal ln(y_in / y_out) because
    # the exponential step integrates dy/(y) exactly on that basis.
    r = solve_case(CaseInputs(), force_y_star_zero=True)
    expect = math.log(r.y_w_in / r.y_w_out)
    check("limiting case: N_OG = ln(y_in/y_out)",
          abs(r.N_OG - expect) / expect < 0.02,
          f"N_OG = {r.N_OG:.3f}, ln ratio = {expect:.3f}")
    check("limiting case: transfer goes the right way",
          r.y_w_out < r.y_w_in and r.W_trans_kg_h > 0,
          f"y_out = {r.ppm_mol_out:.1f} ppm mol")


def test_geometry():
    base = solve_case(CaseInputs())
    tall = solve_case(CaseInputs(Z_m=2.0))
    check("taller bed dries more", tall.ppm_mol_out < base.ppm_mol_out,
          f"Z=2 m: {tall.ppm_mol_out:.2f} vs Z=1 m: {base.ppm_mol_out:.2f} ppm mol")
    check("taller bed: larger N_OG", tall.N_OG > base.N_OG,
          f"N_OG {base.N_OG:.2f} -> {tall.N_OG:.2f}")
    pall = solve_case(CaseInputs(packing="pall_25_pp"))
    check("Pall rings change the result",
          abs(pall.ppm_mol_out - base.ppm_mol_out) > 0.01
          or abs(pall.f_flood_max - base.f_flood_max) > 0.01,
          f"Pall: y_out = {pall.ppm_mol_out:.2f} ppm mol, "
          f"f_flood = {pall.f_flood_max:.3f} vs Raschig "
          f"f_flood = {base.f_flood_max:.3f}")
    wide = solve_case(CaseInputs(D_m=1.20))
    check("wider column lowers flooding", wide.f_flood_max < base.f_flood_max,
          f"f_flood {base.f_flood_max:.3f} -> {wide.f_flood_max:.3f}")


def test_failures():
    def expect(name, exc, **kw):
        try:
            solve_case(CaseInputs(**kw))
        except exc as e:
            check(name, True, f"{exc.__name__}: {e}")
            return
        except Exception as e:  # noqa: BLE001 - wrong failure class
            check(name, False, f"wrong failure: {type(e).__name__}: {e}")
            return
        check(name, False, "no failure raised")

    expect("phi > 1 -> PropertyOutsideRange", PropertyOutsideRange, phi_in=1.5)
    expect("w_F 0.50 -> PropertyOutsideRange", PropertyOutsideRange, w_F=0.50)
    expect("T_M 50 C -> PropertyOutsideRange", PropertyOutsideRange, T_M_C=50.0)
    expect("f_purge 0.9 -> Infeasible", InfeasibleStreamBalance, f_purge=0.9)
    # Purge so small that the loop balance needs a negative fresh feed:
    # W/Q > 1 gives w_B < 0.
    expect("tiny purge -> Infeasible", InfeasibleStreamBalance, f_purge=0.0002)
    # Failure then recovery: the same inputs that failed, then the
    # default, must give the default result (no stale state).
    try:
        solve_case(CaseInputs(phi_in=1.5))
    except PropertyOutsideRange:
        pass
    r = solve_case(CaseInputs())
    check("recovery after failure gives default result",
          abs(r.ppm_mol_out - 3.94) < 0.05, f"y_out = {r.ppm_mol_out:.2f} ppm mol")



def _overall_energy_residual_W(r):
    """Whole tower-plus-loop energy balance, W. In: gas in + fresh
    acid. Out: gas out + purge + cooler duty. Uses endpoint states
    only, so it checks the mixer/cooler/column consistency
    independently of the integrator invariant."""
    from model import (M_CL2, M_H2O, acid_enthalpy_J_kg,
                       h_fg_water_J_kg)
    inp = r.inputs
    Gdry = inp.G_dry_mass_kg_h / 3600.0 / M_CL2

    def gas_H(Nw, T_K):
        return (Gdry * 33.9 * (T_K - 298.15)
                + Nw * (h_fg_water_J_kg(T_K) * M_H2O
                        + 33.6 * (T_K - 298.15)))

    Nw_in = r.y_w_in / (1 - r.y_w_in) * Gdry
    Nw_out = r.y_w_out / (1 - r.y_w_out) * Gdry
    Hin = gas_H(Nw_in, inp.T_g_in_C + 273.15) + (
        r.F_kg_h / 3600.0) * acid_enthalpy_J_kg(inp.w_F, inp.T_F_C + 273.15)
    Hout = gas_H(Nw_out, r.T_C[-1] + 273.15) + (
        r.Q_kg_h / 3600.0) * acid_enthalpy_J_kg(r.w_B, r.T_B_C + 273.15)
    return Hin - Hout - r.Q_cool_W


def test_energy_balance():
    for tm in (20.0, 30.0, 35.0):
        r = solve_case(CaseInputs(T_M_C=tm))
        resid = _overall_energy_residual_W(r)
        check(f"overall energy balance T_M={tm} C",
              abs(resid) < 0.02 * max(r.Q_cool_W, 1000.0),
              f"residual {resid:.2f} W, Q_cool {r.Q_cool_W / 1000:.2f} kW")


def test_near_threshold_rounding():
    # A value just above the target that rounds to 12.5 ppm by mass
    # must still fail: comparison is on the unrounded prediction.
    just_above = 12.54
    check("12.54 ppm mass rounds to 12.5 but fails",
          round(just_above, 1) == 12.5 and just_above > 12.5, "")
    # The default outlet, shown to 0.1 ppm, is 1.0 ppm by mass.
    r = solve_case(CaseInputs())
    check("default outlet display precision",
          round(r.ppm_mass_out, 1) == 1.0, f"{r.ppm_mass_out:.3f} ppm mass")
    # Model-computed near-target case: Z = 0.688 m gives an outlet just
    # above the target that rounds to 12.5 ppm by mass at 0.1 ppm, and
    # it must still fail the target.
    r_nt = solve_case(CaseInputs(Z_m=0.688, n_steps=80))
    check("near-target model case rounds to 12.5 but fails",
          (12.5 < r_nt.ppm_mass_out < 12.55
           and round(r_nt.ppm_mass_out, 1) == 12.5
           and not r_nt.target_pass),
          f"{r_nt.ppm_mass_out:.4f} ppm mass, pass={r_nt.target_pass}")


if __name__ == "__main__":
    test_properties()
    test_default_case()
    test_grid_refinement()
    test_limiting_case()
    test_geometry()
    test_failures()
    test_energy_balance()
    test_near_threshold_rounding()
    n_fail = PASS.count(False)
    print(f"\n{len(PASS) - n_fail}/{len(PASS)} checks passed")
    sys.exit(1 if n_fail else 0)
