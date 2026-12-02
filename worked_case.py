"""Worked reference case (gate deliverable).

Solves the default case and the comparison cases used by the Geometry
page, and writes worked_reference_case.json. The PDF is built from
that JSON by make_worked_case_pdf.py, so every number in the document
is a computed number, not a transcription.

Default case (confirmed decisions):
- Inlet: 15.00 deg C = 288.15 K, P_base 125 kPa abs, phi_in 1.00,
  pure-water saturation.
- Mixed acid: 20.00 deg C = 293.15 K; fresh acid: 20.00 deg C, 98%.
- f_purge 0.05, R_LG 8.0 kg kg-1, G_dry 5000 kg h-1.
- Geometry (assumed teaching values): Z 1.00 m, D 0.80 m,
  25 mm ceramic Raschig rings.
- Course target: 150 ppm by mass = about 590 ppm by mole.
"""
import json
import math

import numpy as np

import model
from model import CaseInputs, solve_case

OUT = "worked_reference_case.json"


def _profile_table(r, step_m=0.10):
    rows = []
    n = len(r.z_m)
    idx = [i for i in range(n) if abs(r.z_m[i] / step_m - round(r.z_m[i] / step_m)) < 1e-9]
    if idx[-1] != n - 1:
        idx.append(n - 1)
    for i in idx:
        rows.append({
            "z_m": round(float(r.z_m[i]), 3),
            "y_ppm_mol": round(float(r.y_w[i] * 1e6), 3),
            "y_star_ppm_mol": round(float(r.y_star[i] * 1e6), 3),
            "driving_force_ppm_mol": round(float(r.driving_force_ppm[i]), 3),
            "w_pct": round(float(r.w_acid[i] * 100), 4),
            "T_C": round(float(r.T_C[i]), 3),
            "P_kPa": round(float(r.P_kPa[i]), 3),
        })
    return rows


def _summary(r):
    return {
        "y_in_ppm_mol": round(float(r.y_w_in * 1e6), 1),
        "y_in_ppm_mass": round(float(model.ppm_mol_to_mass(r.y_w_in * 1e6)), 1),
        "y_out_ppm_mol": round(float(r.ppm_mol_out), 3),
        "y_out_ppm_mass": round(float(r.ppm_mass_out), 3),
        "target_ppm_mass": model.TARGET_PPM_MASS,
        "target_ppm_mol": round(float(model.ppm_mass_to_mol(model.TARGET_PPM_MASS)), 1),
        "target_pass": bool(r.target_pass),
        "margin_ppm_mass": round(float(r.margin_ppm_mass), 3),
        "w_M_pct": round(float(r.w_M * 100), 4),
        "w_B_pct": round(float(r.w_B * 100), 4),
        "w_F_pct": round(float(r.inputs.w_F * 100), 2),
        "F_kg_h": round(float(r.F_kg_h), 1),
        "R_kg_h": round(float(r.R_kg_h), 1),
        "M_kg_h": round(float(r.M_kg_h), 1),
        "B_kg_h": round(float(r.B_kg_h), 1),
        "Q_kg_h": round(float(r.Q_kg_h), 1),
        "W_trans_kg_h": round(float(r.W_trans_kg_h), 3),
        "T_B_C": round(float(r.T_B_C), 2),
        "T_cool_out_C": round(float(r.T_cool_out_C), 2),
        "Q_cool_kW": round(float(r.Q_cool_W / 1000.0), 2),
        "heating_required": bool(r.heating_required),
        "N_OG": round(float(r.N_OG), 3),
        "H_OG_eff_m": round(float(r.H_OG_eff_m), 4),
        "delta_P_Pa": round(float(r.delta_P_Pa), 1),
        "P_top_kPa": round(float(r.P_top_kPa), 2),
        "f_flood_max": round(float(r.f_flood_max), 3),
        "f_flood_z_m": round(float(r.f_flood_z_m), 2),
        "u_g_m_s": round(float(r.u_g_m_s), 3),
        "u_flood_m_s": round(float(r.u_flood_m_s), 3),
        "a_eff_m2_m3": round(float(r.a_eff_m2_m3), 1),
        "wetting_fraction": round(float(r.wetting_fraction), 3),
        "K_y_a": round(float(r.K_y_a_mol_m3_s), 1),
        "dew_point_C": r.dew_point_C,
        "residuals": {k: float(v) for k, v in r.residuals.items()},
    }



def _overall_energy_residual_W(r):
    """Whole tower-plus-loop energy balance, W (endpoint states only)."""
    from model import M_CL2, M_H2O, acid_enthalpy_J_kg, h_fg_water_J_kg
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
    return float(Hin - Hout - r.Q_cool_W), float(Hin), float(Hout)


def main():
    default_in = CaseInputs()
    r = solve_case(default_in)
    # Hand-check quantities, computed independently of solve().
    p_sat = model.p_sat_water_Pa(288.15)
    y_in_check = p_sat / 125000.0
    n_w_in = y_in_check / (1 - y_in_check) * (5000.0 / 3600.0 / model.M_CL2)
    water_in_kg_h = n_w_in * model.M_H2O * 3600.0
    water_out_kg_h = (r.y_w_out / (1 - r.y_w_out)
                      * (5000.0 / 3600.0 / model.M_CL2)) * model.M_H2O * 3600.0
    ln_check = math.log((r.y_w_in - float(np.mean(r.y_star)))
                        / max(r.y_w_out - float(np.mean(r.y_star)), 1e-12))
    # Enthalpy anchors for the h_mix model.
    h_mix_98 = model.h_mix_kJ_kg(0.98)
    h_mix_93 = model.h_mix_kJ_kg(0.93)
    h_mix_50 = model.h_mix_kJ_kg(0.50)
    data = {
        "title": "Chlorine drying tower — worked reference case (default case)",
        "inputs": {
            "G_dry_mass_kg_h": default_in.G_dry_mass_kg_h,
            "T_g_in_C": default_in.T_g_in_C,
            "T_g_in_K": 288.15,
            "P_base_kPa": default_in.P_base_kPa,
            "phi_in": default_in.phi_in,
            "w_F_pct": 98.0,
            "R_LG_kg_kg": default_in.R_LG,
            "f_purge": default_in.f_purge,
            "T_M_C": default_in.T_M_C,
            "T_M_K": 293.15,
            "T_F_C": default_in.T_F_C,
            "T_F_K": 293.15,
            "Z_m": default_in.Z_m,
            "D_m": default_in.D_m,
            "packing": model.PACKINGS[default_in.packing]["label"],
            "n_steps": default_in.n_steps,
        },
        "inlet_check": {
            "p_sat_Pa": round(float(p_sat), 1),
            "p_sat_NIST_Pa": 1704.0,
            "p_sat_deviation_pct": round(float((p_sat - 1704.0) / 1704.0 * 100), 2),
            "y_in_ppm_mol_from_NIST": 13632.0,
            "y_in_ppm_mol_model": round(float(y_in_check * 1e6), 1),
            "water_in_kg_h": round(float(water_in_kg_h), 3),
            "water_out_kg_h": round(float(water_out_kg_h), 4),
            "water_transferred_check_kg_h": round(float(water_in_kg_h - water_out_kg_h), 3),
        },
        "default": _summary(r),
        "profile_table": _profile_table(r),
        "endpoints": {
            "bottom": _profile_table(r)[0],
            "top": _profile_table(r)[-1],
        },
        "ntu_check": {
            "N_OG_model": round(float(r.N_OG), 3),
            "ln_ratio_approx": round(float(ln_check), 3),
            "note": "ln ratio uses the mean equilibrium value and is an "
                    "approximation; the model N_OG is the integral of "
                    "dy/(y - y_star) over the bed.",
        },
        "enthalpy_anchors": {
            "h_mix_98_kJ_kg": round(float(h_mix_98), 1),
            "h_mix_93_kJ_kg": round(float(h_mix_93), 1),
            "h_mix_50_kJ_kg": round(float(h_mix_50), 1),
            "heat_98_to_93_model_kJ_kg": round(float(-(h_mix_93 - h_mix_98)), 1),
            "heat_98_to_93_anchor_kJ_kg": 120.0,
            "heat_98_to_50_model_kJ_kg": round(float(-(h_mix_50 - h_mix_98)), 1),
            "heat_98_to_50_anchor_kJ_kg": 334.0,
        },
        "energy_balance": {},
        "temperature_peak": {
            "T_max_C": round(float(np.max(r.T_C)), 3),
            "z_T_max_m": round(float(r.z_m[int(np.argmax(r.T_C))]), 3),
            "T_bottom_C": round(float(r.T_C[0]), 3),
            "T_top_C": round(float(r.T_C[-1]), 3),
        },
        "driving_force_max": {
            "value_ppm_mol": round(float(np.max(r.driving_force_ppm)), 1),
            "z_m": round(float(r.z_m[int(np.argmax(r.driving_force_ppm))]), 3),
        },
        "comparisons": {},
        "parameter_status": [
            ["p_sat (Buck 1981)", "sourced", "NIST WebBook 1.704 kPa at 288.15 K"],
            ["p_star (EPA Table 1a)", "sourced", "US EPA EPA-745-R-97-007, App. 1, Table 1a"],
            ["Onda et al. 1968 (k_G, wetted area)", "sourced, extrapolated",
             "ChemSep Book ch. 18; correlated for water/organics, not for 24 mPa s acid"],
            ["GPDC flooding (Leva/Eckert)", "sourced", "Perry, GPDC curve fit"],
            ["Ergun pressure drop", "sourced, simplified",
             "Ergun equation; irrigated factor (1 + 10 holdup) assumed"],
            ["Enthalpy h_mix", "illustrative",
             "Fitted to two secondary anchors; see anchors above"],
            ["Acid density / viscosity / cp", "assumed", "Typical 20 deg C values"],
            ["Gas diffusivity H2O in Cl2", "assumed", "1.2e-5 m2 s-1 at 293.15 K, 125 kPa"],
            ["Z = 1.00 m, D = 0.80 m, R_LG = 8.0", "assumed",
             "Round teaching values, chosen before the outlet was computed"],
            ["G_dry = 5000 kg h-1", "assumed", "Nominal teaching stream"],
            ["Packing data", "assumed/typical", "Perry / vendor typical values"],
            ["Outlet target", "course criterion",
             "150 ppm by mass = about 590 ppm by mole"],
            ["Inlet basis", "confirmed", "Pure-water saturation"],
        ],
    }
    # Comparison cases for the Geometry page and the guided comparison.
    # Each holds the default stream fixed and changes one geometry or
    # operating item.
    cases = {
        "Z_0.45_m": CaseInputs(Z_m=0.45),
        "Z_2.00_m": CaseInputs(Z_m=2.00),
        "D_0.65_m": CaseInputs(D_m=0.65),
        "D_1.20_m": CaseInputs(D_m=1.20),
        "pall_25_pp": CaseInputs(packing="pall_25_pp"),
        "gas_150_pct": CaseInputs(G_dry_mass_kg_h=7500.0),
        "wF_85_pct": CaseInputs(w_F=0.85),
        "T_M_30_C": CaseInputs(T_M_C=30.00),
        "R_LG_4": CaseInputs(R_LG=4.0),
    }
    for name, inp in cases.items():
        try:
            rr = solve_case(inp)
            data["comparisons"][name] = _summary(rr)
        except Exception as e:  # noqa: BLE001 - record the failure class
            data["comparisons"][name] = {"failed": type(e).__name__, "message": str(e)}
    _resid, _hin, _hout = _overall_energy_residual_W(r)
    data["energy_balance"] = {
        "H_in_kW": round(_hin / 1000.0, 2),
        "H_out_kW": round(_hout / 1000.0, 2),
        "Q_cool_kW": round(float(r.Q_cool_W / 1000.0), 2),
        "residual_W": round(_resid, 2),
    }
    from dataclasses import asdict
    data["unrounded_reference"] = {key: value.tolist() if isinstance(value, np.ndarray) else value for key, value in asdict(r).items()}
    with open(OUT, "w") as f:
        json.dump(data, f, indent=2)
    print(f"wrote {OUT}")
    d = data["default"]
    for k in ("y_in_ppm_mol", "y_out_ppm_mol", "y_out_ppm_mass", "w_M_pct",
              "w_B_pct", "F_kg_h", "R_kg_h", "Q_kg_h", "W_trans_kg_h",
              "T_B_C", "T_cool_out_C", "Q_cool_kW", "N_OG", "H_OG_eff_m",
              "f_flood_max", "delta_P_Pa"):
        print(f"  {k}: {d[k]}")
    print("  residuals:", {k: round(v, 8) for k, v in d["residuals"].items()})
    for name, c in data["comparisons"].items():
        if "failed" in c:
            print(f"  {name}: FAILED {c['failed']}: {c['message']}")
        else:
            print(f"  {name}: y_out {c['y_out_ppm_mol']} ppm mol, "
                  f"N_OG {c['N_OG']}, f_flood {c['f_flood_max']}, "
                  f"dP {c['delta_P_Pa']} Pa, pass={c['target_pass']}")


if __name__ == "__main__":
    main()
