"""Format a solved Python case for the teaching dashboard."""
import model


def dashboard_result(r):
    keys = ["ppm_mass_out", "W_trans_kg_h", "delta_P_Pa", "Q_cool_W", "target_pass",
            "z_m", "y_w", "y_star", "w_acid", "T_C", "P_kPa", "driving_force_ppm"]
    values = {}
    for key in keys:
        value = getattr(r, key)
        values[key] = value[::4].tolist() if hasattr(value, "shape") and value.ndim else value
    dry = r.inputs.G_dry_mass_kg_h
    def water_rate(y):
        return dry * model.M_H2O / model.M_CL2 * y / (1 - y)
    values["flows"] = dict(dry=dry, waterIn=water_rate(r.y_w_in),
        waterOut=water_rate(r.y_w_out), absorbed=r.W_trans_kg_h, fresh=r.F_kg_h,
        mixed=r.M_kg_h, bottom=r.B_kg_h, recycle=r.R_kg_h, purge=r.Q_kg_h,
        purgeWater=r.Q_kg_h * (1 - r.w_B))
    values["stream_temps"] = dict(feed=r.inputs.T_g_in_C, fresh=r.inputs.T_F_C,
        mixed=r.inputs.T_M_C, bottom=r.T_B_C, cooled=r.T_cool_out_C)
    return values
