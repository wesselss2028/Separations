"""Translate measured inlet flows to the reference model's control basis."""
from dataclasses import replace

from model import (CaseInputs, InfeasibleStreamBalance, M_CL2, M_H2O,
                   SolverDidNotConverge, p_sat_water_Pa, solve_case)


def solve_inlets(wet, humidity, temperature, pressure, strength, fresh, recycle, Z_m=1.0, D_m=0.8,
                 packing="raschig_25_ceramic"):
    """Rates in kg/h, saturation and strength in %, temperature °C, pressure kPa abs."""
    y = humidity / 100 * p_sat_water_Pa(temperature + 273.15) / (1000 * pressure)
    if min(wet, fresh, recycle) <= 0 or not 0 < humidity <= 100 or not 0 < y < 1:
        raise InfeasibleStreamBalance("Enter positive stream rates and valid inlet saturation.")
    water_ratio = y / (1 - y) * M_H2O / M_CL2
    dry = wet / (1 + water_ratio)
    mixed = fresh + recycle
    absorbed = wet - dry
    inputs = CaseInputs(G_dry_mass_kg_h=dry, phi_in=humidity/100, T_g_in_C=temperature,
                        P_base_kPa=pressure, w_F=strength/100, R_LG=mixed/dry,
                        Z_m=Z_m, D_m=D_m, packing=packing)
    for _ in range(8):
        purge_fraction = (fresh + absorbed) / (mixed + absorbed)
        result = solve_case(replace(inputs, f_purge=purge_fraction))
        if max(abs(result.F_kg_h-fresh), abs(result.R_kg_h-recycle)) < 0.005:
            return result
        absorbed = result.W_trans_kg_h
    raise SolverDidNotConverge("Fresh and recycle flows did not close to 0.005 kg/h.")
