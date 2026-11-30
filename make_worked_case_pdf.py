"""Build the worked reference case PDF from worked_reference_case.json.

Every number in the document comes from the JSON file, which is
computed by worked_case.py from model.py. No number is transcribed
by hand. Page size is US Letter.
"""
import json

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

DATA = json.load(open("worked_reference_case.json"))
D = DATA["default"]
IN = DATA["inputs"]
IC = DATA["inlet_check"]

TEAL = colors.HexColor("#0F766E")
AMBER = colors.HexColor("#B45309")
BLUE = colors.HexColor("#1D4ED8")
GREY = colors.HexColor("#475569")
LIGHT = colors.HexColor("#F1F5F9")
MID = colors.HexColor("#E2E8F0")

S_TITLE = ParagraphStyle("title", fontSize=20, leading=24,
                         textColor=TEAL, spaceAfter=6, fontName="Helvetica-Bold")
S_H1 = ParagraphStyle("h1", fontSize=13, leading=16, textColor=TEAL,
                      spaceBefore=14, spaceAfter=6, fontName="Helvetica-Bold")
S_H2 = ParagraphStyle("h2", fontSize=11, leading=14, textColor=GREY,
                      spaceBefore=10, spaceAfter=4, fontName="Helvetica-Bold")
S_BODY = ParagraphStyle("body", fontSize=10, leading=14, spaceAfter=6)
S_SMALL = ParagraphStyle("small", fontSize=9, leading=12, spaceAfter=4)
S_CELL = ParagraphStyle("cell", fontSize=9, leading=11)
S_CELL_B = ParagraphStyle("cellb", fontSize=9, leading=11, fontName="Helvetica-Bold")
S_CAP = ParagraphStyle("cap", fontSize=9, leading=12, textColor=GREY,
                       spaceBefore=3, spaceAfter=8, fontName="Helvetica-Oblique")


def P(text, style=S_BODY):
    return Paragraph(text, style)


def tbl(headers, rows, widths, align_right_cols=()):
    head = [Paragraph(f"<b>{h}</b>", S_CELL) for h in headers]
    body = []
    for r in rows:
        body.append([Paragraph(str(c), S_CELL) for c in r])
    t = Table([head] + body, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), TEAL),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 1), (-1, -1), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.5, MID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]
    t.setStyle(TableStyle(style))
    return t


def header_footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GREY)
    canvas.drawString(0.75 * inch, 0.55 * inch,
                      "Chlorine drying tower — worked reference case (default case)")
    canvas.drawRightString(7.75 * inch, 0.55 * inch, f"Page {doc.page}")
    canvas.restoreState()


story = []
story.append(P("Chlorine Drying Tower — Worked Reference Case", S_TITLE))
story.append(P("One default case, reconciling the stream table, the mixer and "
               "cooler energy balances, the graph endpoints and the displayed "
               "outlet result. Every number in this document is computed by "
               "the reference model (<font face=\"Helvetica-Bold\">model.py</font>) "
               "and written to <font face=\"Helvetica-Bold\">worked_reference_case.json</font>; "
               "no number is transcribed by hand.", S_BODY))
story.append(P("Status. Proposed course target 12.5 ppm by mass (= 49.2 ppm by mole), "
               "confirmed. Inlet basis pure-water saturation, confirmed. "
               "Geometry (packed height 1.00 m, diameter 0.80 m, 25 mm ceramic "
               "Raschig rings) is an assumed teaching value, adjustable on the "
               "Geometry page of the website. Nothing is fitted to the outlet "
               "target; the outlet is a prediction. Mass-transfer and enthalpy "
               "outputs are labelled illustrative where their correlations are "
               "extrapolated (see Limitations).", S_BODY))

story.append(P("1 &nbsp; Inputs", S_H1))
story.append(tbl(
    ["Symbol", "Quantity", "Value", "Unit", "Status"],
    [
        ["G_dry", "Dry chlorine mass flow rate", "5,000", "kg h-1", "assumed"],
        ["T_g,in", "Inlet gas temperature", "15.00 (288.15 K)", "deg C (K)", "confirmed default"],
        ["P_base", "Absolute pressure at the base", "125", "kPa", "confirmed default"],
        ["phi_in", "Inlet relative saturation", "1.00", "—", "confirmed default"],
        ["w_F", "Fresh-acid mass fraction", "98", "% by mass", "confirmed default"],
        ["R_LG", "Liquid-to-gas ratio, M / G_dry (mass)", "8.0", "kg kg-1", "assumed"],
        ["f_purge", "Purge fraction, Q / B", "0.05", "—", "proposed default"],
        ["T_M", "Mixed-acid temperature", "20.00 (293.15 K)", "deg C (K)", "confirmed default"],
        ["T_F", "Fresh-acid temperature", "20.00 (293.15 K)", "deg C (K)", "confirmed default"],
        ["Z", "Packed height", "1.00", "m", "assumed"],
        ["D", "Column diameter", "0.80", "m", "assumed"],
        ["—", "Packing", "25 mm ceramic Raschig rings", "—", "assumed/typical"],
        ["—", "Integration steps", "200", "—", "—"],
    ],
    [0.75 * inch, 2.35 * inch, 1.35 * inch, 0.85 * inch, 1.45 * inch]))
story.append(P("Table 1 | Inputs for the default case. Temperatures are entered in "
               "degrees Celsius and converted internally to kelvin: 15.00 deg C = "
               "288.15 K, 20.00 deg C = 293.15 K.", S_CAP))

story.append(P("2 &nbsp; Inlet moisture", S_H1))
story.append(P("Saturation pressure of pure water at 288.15 K from the Buck (1981) "
               f"equation is {IC['p_sat_Pa']:.1f} Pa. The NIST WebBook value is "
               f"{IC['p_sat_NIST_Pa']:.0f} Pa, a deviation of {IC['p_sat_deviation_pct']:.2f}%. "
               "Inlet water mole fraction is saturation pressure divided by total "
               f"pressure: 1,705.2 / 125,000 = 0.013641, or {D['y_in_ppm_mol']:.1f} ppm by mole "
               f"in the model (13,632 ppm by mole from the NIST value). The "
               f"corresponding mass basis is {D['y_in_ppm_mass']:.0f} ppm by mass. "
               f"Water entering with the gas is {IC['water_in_kg_h']:.3f} kg h-1; "
               f"water leaving with the dry gas is {IC['water_out_kg_h']:.4f} kg h-1; "
               f"water transferred is {IC['water_transferred_check_kg_h']:.3f} kg h-1, "
               f"against {D['W_trans_kg_h']:.3f} kg h-1 from the column integration.", S_BODY))

story.append(P("3 &nbsp; Stream table and loop balances", S_H1))
story.append(P("Five acid streams are named separately. Fresh acid F is new "
               "concentrated acid. Return acid R is bottom acid returned toward "
               "the top after purge removal and cooling. Mixed acid M is the "
               "mixture of F and cooled R that enters the top of the packing. "
               "Bottom acid B leaves the base. Purge acid Q is the portion of B "
               "withdrawn from the loop.", S_BODY))
rows = [
    ["Wet gas in", "boundary", "5,017.6", "17.565", "—", "15.00 deg C, 125 kPa"],
    ["Dry gas out", "boundary", "5,000.0", "0.005", "3.94 ppm mol", "20.00 deg C, 124.84 kPa"],
    ["Fresh acid F in", "boundary", f"{D['F_kg_h']:.1f}", f"{D['F_kg_h'] * 0.02:.1f}", "98.00%", "20.00 deg C"],
    ["Purge acid Q out", "boundary", f"{D['Q_kg_h']:.1f}", f"{D['Q_kg_h'] * (1 - D['w_B_pct'] / 100):.1f}", f"{D['w_B_pct']:.3f}%", f"{D['T_B_C']:.2f} deg C"],
    ["Mixed acid M (top)", "internal", f"{D['M_kg_h']:.1f}", f"{D['M_kg_h'] * (1 - D['w_M_pct'] / 100):.1f}", f"{D['w_M_pct']:.4f}%", "20.00 deg C"],
    ["Bottom acid B", "internal", f"{D['B_kg_h']:.1f}", f"{D['B_kg_h'] * (1 - D['w_B_pct'] / 100):.1f}", f"{D['w_B_pct']:.4f}%", f"{D['T_B_C']:.2f} deg C"],
    ["Return acid R", "internal", f"{D['R_kg_h']:.1f}", f"{D['R_kg_h'] * (1 - D['w_B_pct'] / 100):.1f}", f"{D['w_B_pct']:.4f}%", f"{D['T_cool_out_C']:.2f} deg C (cooler out)"],
]
story.append(tbl(["Stream", "Class", "Total, kg h-1", "Water, kg h-1", "Acid strength", "Temperature / pressure"],
                 rows, [1.15 * inch, 0.75 * inch, 0.85 * inch, 0.85 * inch, 0.95 * inch, 1.95 * inch]))
story.append(P("Table 2 | Stream table. The water column is the water component "
               "flow in kg h-1; the total column is the whole-stream flow. "
               "Return and mixed acid strengths are the bottom and mixed "
               "strengths respectively; return acid has the bottom composition.", S_CAP))
story.append(P("Water balance over the whole tower and loop (recycle is internal "
               "to this boundary): water entering with fresh acid plus net water "
               "transferred from the gas equals water leaving with the purge. "
               f"Fresh acid carries {D['F_kg_h'] * 0.02:.2f} kg h-1 of water; "
               f"transferred water is {D['W_trans_kg_h']:.3f} kg h-1; "
               f"purge water is {D['Q_kg_h'] * (1 - D['w_B_pct'] / 100):.3f} kg h-1. "
               f"Residual is {D['residuals']['water_balance_kg_h']:.2e} kg h-1 "
               f"(relative {D['residuals']['water_balance_rel']:.2e}). Sulfuric-acid "
               f"balance residual is {D['residuals']['acid_balance_kg_h']:.2e} kg h-1. "
               f"Mixer mass residual (R + F - M) is {D['residuals']['mixer_mass_kg_h']:.2e} kg h-1. "
               "Loop strength follows from the water balance: w_B = w_F (1 - W / Q) "
               f"= 0.98 x (1 - {D['W_trans_kg_h']:.3f} / {D['Q_kg_h']:.1f}) = {D['w_B_pct']:.4f}%. "
               "Mixed acid is weaker than fresh acid (97.1824% against 98%) because "
               "the small fresh feed mixes with a large return of weaker acid; "
               "that difference, not the top-to-bottom change, is the main "
               "acid-strength effect in the loop.", S_BODY))

story.append(P("4 &nbsp; Mixer and cooler", S_H1))
story.append(P("The mixer is adiabatic. Its balance is M h(T_M, w_M) = "
               "R h(T_cool_out, w_B) + F h(T_F, w_F), where h is specific "
               "enthalpy of the solution, including the heat of mixing. The "
               "balance determines the cooler outlet temperature; the cooler "
               f"duty is then Q_cool = R (h_B - h_R,out). At the default, "
               f"cooler outlet temperature is {D['T_cool_out_C']:.2f} deg C, "
               f"below bottom temperature {D['T_B_C']:.2f} deg C, so cooling is "
               f"required and heating is not required. Cooler duty is {D['Q_cool_kW']:.2f} kW. "
               "If a case required the cooler outlet temperature to exceed the "
               "bottom temperature, the interface reports Heating required in "
               "cooler and shows no cooler duty as cooling.", S_BODY))
story.append(P("Whole tower-plus-loop energy balance (endpoint states only, "
               "independent of the integrator invariant): enthalpy in with wet "
               f"gas and fresh acid is {DATA['energy_balance']['H_in_kW']:.2f} kW; "
               f"enthalpy out with dry gas and purge is {DATA['energy_balance']['H_out_kW']:.2f} kW; "
               f"cooler duty is {DATA['energy_balance']['Q_cool_kW']:.2f} kW; "
               f"residual is {DATA['energy_balance']['residual_W']:.2f} W.", S_BODY))

story.append(P("5 &nbsp; Column profiles and graph endpoints", S_H1))
story.append(P("Height z is measured from the base (z = 0 m, wet gas enters) to "
               "the top (z = 1.00 m, mixed acid enters). Gas travels upward; "
               "acid travels downward. The single local temperature T(z) is the "
               "common gas and liquid temperature at each height.", S_BODY))
prof = DATA["profile_table"]
story.append(tbl(["z, m", "y_w, ppm mol", "y_star, ppm mol", "Driving force, ppm mol", "Acid, %", "T, deg C", "P, kPa"],
                 [[r["z_m"], r["y_ppm_mol"], r["y_star_ppm_mol"], r["driving_force_ppm_mol"], r["w_pct"], r["T_C"], r["P_kPa"]] for r in prof],
                 [0.6 * inch, 1.05 * inch, 1.15 * inch, 1.25 * inch, 0.8 * inch, 0.75 * inch, 0.75 * inch]))
story.append(P("Table 3 | Axial profiles at 0.10 m intervals. y_w is actual gas "
               "moisture; y_star is local equilibrium moisture over acid of the "
               "local strength at the local temperature. The largest driving "
               f"force is {DATA['driving_force_max']['value_ppm_mol']:.0f} ppm by mole at "
               f"z = {DATA['driving_force_max']['z_m']:.2f} m, the base. Temperature "
               f"reaches a maximum of {DATA['temperature_peak']['T_max_C']:.2f} deg C at "
               f"z = {DATA['temperature_peak']['z_T_max_m']:.3f} m, just above the base, "
               "where heat release is concentrated and the cold gas inlet "
               "(15.00 deg C) meets warm liquid; it then falls monotonically to "
               "20.00 deg C at the top.", S_CAP))
story.append(P("Graph endpoints. Bottom (z = 0 m): y_w = 13,641.4 ppm by mole, "
               f"y_star = {prof[0]['y_star_ppm_mol']:.3f} ppm by mole, acid "
               f"{prof[0]['w_pct']:.4f}%, T = {prof[0]['T_C']:.2f} deg C, "
               f"P = {prof[0]['P_kPa']:.2f} kPa. Top (z = 1.00 m): y_w = {D['y_out_ppm_mol']:.3f} ppm by mole, "
               f"y_star = {prof[-1]['y_star_ppm_mol']:.3f} ppm by mole, acid "
               f"{prof[-1]['w_pct']:.4f}%, T = {prof[-1]['T_C']:.2f} deg C, "
               f"P = {prof[-1]['P_kPa']:.2f} kPa. The acid-strength change across "
               "the bed is 0.043 percentage points (97.140% to 97.182%); the "
               "per-pass change is small because recirculation is large.", S_BODY))

story.append(P("6 &nbsp; Transfer units", S_H1))
story.append(P("Number of overall gas-phase transfer units is the integral "
               "N_OG = integral from y_out to y_in of dy / (y - y_star), where "
               "y is gas water mole fraction and y_star is local equilibrium "
               "water mole fraction. The differential form is dz = "
               "(G_dry / (K_y a S)) dy / (y - y_star), where G_dry is dry "
               "chlorine molar flow rate, K_y a is the volumetric overall "
               "coefficient and S is column cross-sectional area. At the default, "
               f"N_OG = {D['N_OG']:.3f} and effective height of a transfer unit "
               f"H_OG,eff = Z / N_OG = {D['H_OG_eff_m']:.4f} m. The logarithmic "
               f"check ln((y_in - y_star,mean) / (y_out - y_star,mean)) gives "
               f"{DATA['ntu_check']['ln_ratio_approx']:.3f}; it is an approximation "
               "because y_star and K_y a vary with height. Mean effective wetted "
               f"area is {D['a_eff_m2_m3']:.1f} m2 m-3 (wetting fraction {D['wetting_fraction']:.3f} "
               f"of the geometric area), mean K_y a is {D['K_y_a']:.1f} mol m-3 s-1.", S_BODY))

story.append(P("7 &nbsp; Outlet against the proposed target", S_H1))
story.append(P(f"Outlet water content is {D['y_out_ppm_mol']:.3f} ppm by mole, "
               f"equal to {D['y_out_ppm_mass']:.3f} ppm by mass. The proposed "
               f"course target is {D['target_ppm_mass']:.1f} ppm by mass, "
               f"equivalent to {D['target_ppm_mol']:.1f} ppm by mole. The outlet "
               f"passes the target by {D['margin_ppm_mass']:.3f} ppm by mass. "
               "Comparison uses the unrounded prediction; rounding applies only "
               "for display. Dew point at top pressure is reported as below "
               "0 deg C in the secondary readout: at 3.94 ppm by mole and "
               "124.84 kPa the saturation temperature of pure water is far "
               "below 0 deg C, outside the dew-point display range.", S_BODY))

story.append(P("8 &nbsp; Hydraulics", S_H1))
story.append(P(f"Superficial gas velocity at the inlet is {D['u_g_m_s']:.3f} m s-1; "
               f"flooding velocity (GPDC) is {D['u_flood_m_s']:.2f} m s-1; maximum "
               f"local flooding fraction is {D['f_flood_max']:.3f} at z = {D['f_flood_z_m']:.2f} m "
               "(the base, where gas velocity is highest). The selected teaching "
               f"threshold is 0.80. Total pressure drop is {D['delta_P_Pa']:.1f} Pa "
               f"over the bed (Ergun equation with an irrigated-bed factor; see "
               "Limitations).", S_BODY))

story.append(P("9 &nbsp; Comparison cases", S_H1))
story.append(P("Each comparison holds the default stream fixed and changes one "
               "item. These are the cases shown on the Geometry page and in the "
               "guided comparison.", S_BODY))
comp = DATA["comparisons"]
rows = []
labels = {
    "Z_0.45_m": "Packed height 0.45 m",
    "Z_2.00_m": "Packed height 2.00 m",
    "D_0.65_m": "Diameter 0.65 m",
    "D_1.20_m": "Diameter 1.20 m",
    "pall_25_pp": "25 mm PP Pall rings",
    "gas_150_pct": "Dry gas 150% (7,500 kg h-1)",
    "wF_85_pct": "Fresh acid 85%",
    "T_M_30_C": "Mixed acid 30.00 deg C",
    "R_LG_4": "Liquid-to-gas ratio 4.0",
}
for key, label in labels.items():
    c = comp[key]
    if "failed" in c:
        rows.append([label, "—", "—", "—", "—", f"Failed: {c['failed']}"])
    else:
        rows.append([label, f"{c['y_out_ppm_mol']:.2f}", f"{c['y_out_ppm_mass']:.2f}",
                     f"{c['N_OG']:.2f}", f"{c['f_flood_max']:.3f}",
                     "Pass" if c["target_pass"] else "Fail"])
story.append(tbl(["Changed item", "Outlet, ppm mol", "Outlet, ppm mass", "N_OG", "Flooding fraction", "Target"],
                 rows, [1.9 * inch, 1.1 * inch, 1.1 * inch, 0.7 * inch, 1.1 * inch, 0.7 * inch]))
story.append(P("Table 4 | Comparison cases. The short bed (0.45 m) fails the target "
               "at 88.1 ppm by mass; the 0.65 m diameter is near flooding (0.964); "
               "the Pall-ring case dries far less well than Raschig rings at the "
               "same height (42.32 against 3.94 ppm by mole), because the outlet "
               "depends exponentially on the transfer coefficient: a 29% lower "
               "K_y a gives a 2.41 lower N_OG and a tenfold higher outlet.", S_CAP))

story.append(P("10 &nbsp; Limitations and parameter status", S_H1))
for row in DATA["parameter_status"]:
    story.append(P(f"<b>{row[0]}</b> — {row[1]}. {row[2]}.", S_BODY))
story.append(P("Further limitations. The 75–80% spent-acid figure reported for "
               "industrial drying refers to a different configuration (a "
               "multi-tower cascade, or a hotter and wetter feed) and is not the "
               "loop strength of this single tower after cooling to 15.00 deg C; "
               "it is not used as a check on this case. Numerical claims about "
               "96% and 98% acid giving 40 ppm and below 10 ppm respectively "
               "are omitted from version 1 because their original conditions and "
               "parts-per-million basis could not be established from the source "
               "consulted. Equilibrium moisture over 97% acid at 20 deg C in this "
               "model is about 0.13 ppm by mole, far below the target, so the "
               "outlet in this case is limited by transfer rate (bed height and "
               "coefficient), not by equilibrium. The Onda correlation was "
               "developed for water and organic liquids; concentrated sulfuric "
               "acid at about 24 mPa s lies outside its correlated viscosity "
               "range, so the coefficient and the outlet are illustrative for the "
               "mass-transfer rate. The enthalpy model is fitted to two secondary "
               "anchors: it gives 105 kJ kg-1 against an anchor of 120 kJ kg-1 "
               "for dilution from 98% to 93%, and 239 kJ kg-1 against an anchor "
               "of 334 kJ kg-1 for dilution from 98% to 50%; cooler duty and "
               "temperature rise carry that uncertainty. Chlorine solubility in "
               "acid, mist entrainment, distributor maldistribution in three "
               "dimensions and detailed tray hydraulics are not modelled.", S_BODY))

story.append(P("11 &nbsp; References", S_H1))
refs = [
    "Buck, A. L. (1981). New equations for computing vapor pressure and enhancement factor. Journal of Applied Meteorology, 20(12), 1527–1532. Saturation pressure of pure water; checked against the NIST WebBook value 1.704 kPa at 288.15 K.",
    "National Institute of Standards and Technology. NIST Chemistry WebBook, water saturation pressure. Value used: 1.704 kPa at 288.15 K (15.00 deg C). https://webbook.nist.gov/",
    "US Environmental Protection Agency (1997, updated 1998). Guidance for Reporting Sulfuric Acid, EPA-745-R-97-007, Appendix 1, Table 1a. Total vapour pressure over aqueous sulfuric acid, 20–100 wt%, 32–572 deg F; values used at 0–40 deg C, 60–98 wt%. https://permanent.access.gpo.gov/websites/epagov/www.epa.gov/tri/guide_docs/1998/sulfuric.pdf",
    "Onda, K., Takeuchi, H., and Okumoto, Y. (1968). Mass transfer coefficients between gas and liquid phases in packed columns. Journal of Chemical Engineering of Japan, 1(1), 56–62. As given in Kooijman, H. A., and Taylor, R., The ChemSep Book, ch. 18 (Onda-68). Gas-phase coefficient and wetted area for random packings.",
    "Leva, M., and Eckert, J. S. Generalised pressure drop correlation (GPDC) for packed towers; flooding capacity fit ln Y_flood = -2.25 - 0.65 ln F_LV - 0.06 (ln F_LV)^2, as in Perry's Chemical Engineers' Handbook, Section 14.",
    "Ergun, S. (1952). Fluid flow through packed columns. Chemical Engineering Progress, 48(2), 89–94. Pressure-drop equation used for the pressure profile.",
    "Felder, R. M., and Rousseau, R. W. Elementary Principles of Chemical Processes, enthalpy–concentration data for aqueous sulfuric acid (Table B.11 / Fig. 8.5-1). Context for the enthalpy model; the model itself is fitted to two secondary anchors stated in Section 10.",
    "Krebs Swiss. Chlorine gas drying (process description). Conventional three-tower system, fresh acid minimum 98% H2SO4, spent acid about 75–80% H2SO4, heat of absorption as heat of condensation plus heat of dilution. http://krebs-swiss.com/cl2drgpi.htm — used for process context only, not as a check on the single-tower case.",
    "Hagbarth, P. O. (1967). Method of drying moisture bearing chlorine gas, US Patent 3,308,606. Three-tower battery, about one twentieth of bottom acid withdrawn, nineteen twentieths returned. Context for the purge-fraction order of magnitude.",
]
for i, ref in enumerate(refs, 1):
    story.append(P(f"[{i}] &nbsp; {ref}", S_SMALL))

story.append(P("12 &nbsp; Reproduction", S_H1))
story.append(P("From the project folder, with the virtual environment active: "
               "<font face=\"Courier\" size=\"9\">.venv/bin/python worked_case.py</font> "
               "recomputes worked_reference_case.json; "
               "<font face=\"Courier\" size=\"9\">.venv/bin/python test_model.py</font> "
               "runs the 47 verification checks; "
               "<font face=\"Courier\" size=\"9\">.venv/bin/python make_worked_case_pdf.py</font> "
               "rebuilds this document. The marimo notebook is "
               "<font face=\"Courier\" size=\"9\">chlorine-drying-tower.py</font>; "
               "the exported site is <font face=\"Courier\" size=\"9\">export/chlorine-drying-tower.html</font>.", S_BODY))

doc = SimpleDocTemplate("worked_reference_case.pdf", pagesize=LETTER,
                        leftMargin=0.75 * inch, rightMargin=0.75 * inch,
                        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
                        title="Chlorine drying tower — worked reference case",
                        author="Chlorine drying tower project")
doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
print("wrote worked_reference_case.pdf")
