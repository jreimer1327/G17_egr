# Volvo G17 | Stoichiometry and LP-EGR mixing

Use [g17_stoich.py](g17_stoich.py) to calculate wet exhaust composition. Use [lp_egr.py](lp_egr.py) to mix that recirculated gas with preheated fresh air and unburned natural gas just upstream of the compressor.

For a diagram-based introduction, read [WALKTHROUGH.md](WALKTHROUGH.md).
The owner-selected working boundary ignores dropout-pot separation: all air,
fuel and EGR mass reaches a common mixing point immediately before the
compressor. The current implementation supports this boundary only when the
incoming streams contain no liquid. Already-condensing EGR is rejected; it
requires a vapor/liquid inlet energy balance with no credited water removal.

For the current study, the owner expects EGR outlet temperature to remain well
above its own all-vapor dew point at EGR pressure. Retain that rejection check;
cooler-generated liquid, dropout-pot separation and mist carryover are outside
scope. Condensation caused by mixing the initially gaseous streams remains
part of the model. This operating expectation is not a measured calibration.

**For preheater sizing, plot `margin_c` against `preheat_c`.** For compressor inlet temperature, read `inlet_c` together with `status`. Negative margin measures the initial tendency to condense. Condensation releases heat and changes the gas composition, so the corrected inlet temperature can exceed the all-vapor estimate.

## Run the examples

Keep the Python files in the same directory. Use Python 3.9+ with the same architecture as the installed REFPROP 10 DLL. In PowerShell, from that directory, adjust the installation path if needed.

~~~powershell
python g17_stoich.py
python -m pip install ctREFPROP matplotlib
$env:RPPREFIX = 'C:\Program Files (x86)\REFPROP'
python lp_egr.py
~~~

The first example uses a stored water saturation pressure and runs with the standard library. The mixer needs the local REFPROP installation and `ctREFPROP`. Matplotlib is optional. Running the mixer writes `lp_egr_sweep.csv` and, when plotting is available, `lp_egr_sweep.png` in the working directory. Repeated runs overwrite those outputs.

~~~python
from g17_stoich import G17_FUEL, balance, moist_air
from lp_egr import Mixer

# Independent spreadsheet check at 25 °C and 100 kPa absolute
air = moist_air(rh=0.30, pressure_pa=100000, psat_pa=3169.929338872039)
result = balance(G17_FUEL, air, lam=1.05)
print(result["afr_st"], result["wet"]["H2O"])

# Separate illustrative weather hour. The mixer computes its own air composition.
mixer = Mixer()
rows = mixer.sweep(
    range(31), ambient_c=0, rh=0.80, pressure_pa=85000,
    fuel_c=20, egr_c=80, egr_fraction=0.15, lam=1.0,
)
for row in rows:
    print(row["preheat_c"], row["margin_c"], row["inlet_c"], row["status"])
~~~

## 1. Basis and units

The basis is **one mole of fresh fuel mixture**, including fuel diluents. Subscripts $a,f,e,m$ denote moist fresh air, fuel, recirculated exhaust and the combined inlet. $X$ is mole fraction and $n$ is mol per mol of fresh fuel.

| Quantity | Convention |
|---|---|
| Composition, RH, EGR rate | Fractions on 0–1 scale. EGR uses mass, gas compositions use moles. |
| Temperatures | External °C, REFPROP K with $T_K=T_C+273.15$. Temperature differences in K have the same numerical value in °C. |
| Pressures | Pa absolute. Multiply kPa by 1,000 or hPa by 100. Use local station pressure for ambient humidity. |
| Molar mass $M$ | kg/kmol, numerically equal to g/mol. Thus $nM$ is g per mol fresh fuel. |
| Stream energy $H$ | J per mol fresh fuel. Species molar enthalpy $h_i$ is J/mol species. |
| AFR | kg moist fresh air/kg fresh fuel. Recirculated gas is excluded. |

## 2. Fresh-air humidity

`moist_air(rh, pressure_pa, psat_pa)` accepts saturation pressure at the **original ambient temperature**. `RefpropWater(path=None).air(temp_c, rh, pressure_pa)` obtains it from REFPROP for $0.01\le T_C<373.946$. The mixer also handles cold ambient air.

$$
p_w=RH\,p_{sat}(T_{amb}),\qquad
w=X_{a,H_2O}=\frac{p_w}{P_{amb}},\qquad
X_{a,i}=(1-w)X_{dry,i}.
$$

Dry air contains 0.7809 N₂, 0.2095 O₂, 0.0093 Ar and 0.0003 CO₂ by mole. Require $0\le RH\le1$ and $p_w<P_{amb}$. Apply sensible preheat as $T_a=T_{amb}+\Delta T$. Keep $w$ fixed for every rise in that hour. If pressure is unchanged, heated RH is $p_w/p_{sat}(T_a)$.

For cold conditions `cold_psat` uses Murphy–Koop equations 7 and 10. With $T$ in K and natural logarithms, the following give the log of pressure expressed in Pa.

$$
\ln p_{ice}=9.550426-5723.265/T+3.53068\ln T-0.00728332T
$$

$$
\begin{aligned}
\ln p_{water}={}&54.842763-6763.22/T-4.210\ln T+0.000367T\\
&+\tanh[0.0415(T-218.8)]\\
&\quad\cdot(53.878-1331.22/T-9.44523\ln T+0.014025T).
\end{aligned}
$$

`rh_basis="ice"` applies only to incoming ambient RH below 0 °C. The mixed-stream dew point always uses liquid or supercooled water. A frost-point or ice-deposition calculation would require a separate model.

## 3. Fresh-fuel combustion

`balance(fuel, air, *, lam=None, afr=None, rich_co_fraction=None)` accepts mole-fraction dictionaries. Values must be finite, nonnegative and sum to unity within relative tolerance $10^{-9}$. Supply either `lam` or `afr`, or omit both for $\lambda=1$.

| G17_FUEL key | CH4 | C2H6 | C3H8 | C4H10 | CO2 | N2 |
|---|---:|---:|---:|---:|---:|---:|
| Mole fraction | 0.89511 | 0.07037 | 0.00718 | 0.00224 | 0.00517 | 0.01993 |

Use explicit C/H/O formulas such as `C7H16` or `CH3OH`. `N2` and `Ar` pass through. The parser accepts `n-` and `i-` prefixes on carbon formulas. Assign a representative formula to a lumped C6+ fraction before use. `molar_mass(x)` evaluates $M=\sum_i X_iM_i$. The `MW` dictionary uses worksheet values. For other formulas the fallback is $12.0107x+1.00794y+15.9994z$ g/mol for $C_xH_yO_z$. Small mass discrepancies can arise from different atomic-weight conventions.

### Oxygen demand and air supply

Let $(C,H,O)=\sum_i X_{f,i}(x_i,y_i,z_i)$ be atom totals in the fresh fuel. Fuel CO₂ contributes carbon and oxygen, so its net oxygen demand is zero.

$$
s=C+\frac H4-\frac O2,\quad
a_{st}=\frac{s}{X_{a,O_2}},\quad
AFR_{st}=a_{st}\frac{M_a}{M_f},\quad
\lambda=\frac{AFR}{AFR_{st}},\quad n_a=\lambda a_{st}.
$$

Require $s>0$ and $X_{a,O_2}>0$. Excess oxygen is $(\lambda-1)s$. The oxygen deficit is $D=\max(0,(1-\lambda)s)$ in mol O₂/mol fuel.

### Product amounts

$$
\begin{aligned}
n_{CO_2}&=C+n_aX_{a,CO_2}\\
n_{H_2O}&=H/2+n_aX_{a,H_2O}\\
n_{O_2}&=\max(0,(\lambda-1)s)\\
n_j&=X_{f,j}+n_aX_{a,j},\quad j\in\{N_2,Ar\}.
\end{aligned}
$$

For $\lambda<1$ these amounts need a closure. By default `model="rich_unresolved"` and product fields are `None`. With `rich_co_fraction` $b\in[0,1]$, the model assigns the missing oxygen **atoms** as follows.

$$
n_{CO}=2Db,\quad n_{H_2}=2D(1-b),\quad
n_{CO_2}\gets n_{CO_2}-n_{CO},\quad n_{H_2O}\gets n_{H_2O}-n_{H_2}.
$$

Negative remaining CO₂ or H₂O raises an error. Use this split for sensitivity studies. It cannot predict measured CO, H₂, NOx, unburned hydrocarbons or catalyst conversion.

Sum all product amounts to get $N_w$. Exclude water to get $N_d$. Wet fractions are $n_i/N_w$ and dry fractions are $n_i/N_d$ for nonwater species. The wet exhaust molar mass uses the wet fractions.

| `balance` output keys | Units or meaning |
|---|---|
| `lam`, `afr`, `afr_st` | Dimensionless lambda, actual and stoichiometric mass AFR |
| `o2_st`, `o2_deficit` | $s,D$ in mol O₂/mol fuel |
| `air_st`, `air_mol_per_mol_fuel` | $a_{st},n_a$ in mol moist air/mol fuel |
| `mw_fuel`, `mw_air`, `mw_exhaust` | kg/kmol |
| `products_mol_per_mol_fuel` | Species dictionary in mol/mol fuel |
| `wet_mol_per_mol_fuel`, `dry_mol_per_mol_fuel` | $N_w,N_d$ in mol/mol fuel |
| `wet`, `dry` | Mole-fraction dictionaries. Dry is undefined if $N_d=0$. |
| `model` | `complete`, `rich_unresolved` or `assumed_CO_H2_split` |

## 4. Compressor inlet mixing

`Mixer(path=None, fluid_names=None)` takes a REFPROP installation directory, then falls back to `RPPREFIX` or `C:\Program Files (x86)\REFPROP`. Extend `FLUIDS` with a dictionary mapping formula keys to REFPROP file stems without `.FLD`. A stoichiometrically valid fuel still needs a property file for every nonzero species.

| `sweep` input | Units and default |
|---|---|
| `preheat_c` | Iterable of finite, nonnegative rises in K. Include zero for baseline. |
| `ambient_c`, `rh`, `pressure_pa` | Original °C, fraction, station Pa absolute |
| `fuel_c`, `egr_c` | Gas temperatures in °C at mixing, after regulation or cooling |
| `egr_fraction` | $r=m_e/(m_a+m_f+m_e)$, $0\le r<1$. Includes all three inlet streams. |
| `inlet_pa`, `egr_pa` | Inlet defaults to ambient pressure. EGR defaults to inlet pressure. Both Pa absolute. |
| `fuel`, `lam`, `rich_co_fraction` | `G17_FUEL`, 1.0, `None`. Mixer requires positive lambda and resolved exhaust if EGR flows. |
| `rh_basis`, `phase_correct` | `"water"` or `"ice"`, default water. Liquid correction defaults to `True`. |

### Stream quantities and dew point

At steady state, recirculated products cancel from the overall species balance if there is no net removal or addition in the loop. The model takes $X_e$ directly from `wet`. Check the EGR stream at its own pressure before mixing.

The EGR mass fraction includes moist fresh air, the entire fresh fuel mixture and recirculated exhaust. With one mole of fresh fuel, the stream masses in g/mol fresh fuel are

$$
m_a=n_aM_a,\qquad m_f=M_f,\qquad
r=\frac{m_e}{m_a+m_f+m_e}.
$$

Solving for the EGR mass gives

$$
m_e=(m_a+m_f)\frac{r}{1-r}
=m_a\left(1+\frac{1}{AFR}\right)\frac{r}{1-r}.
$$

$$
m_{tot}=m_a+m_f+m_e=\frac{m_a+m_f}{1-r},\qquad n_e=\frac{m_e}{M_e}.
$$

Here $AFR=m_a/m_f$ is the actual fresh-air ratio. The mixer checks $m_e/m_{tot}$ against the supplied fraction. The same numerical EGR input now implies a higher EGR flow than the earlier fuel-excluded convention. To preserve a physical flow reported on the older basis $q=m_e/(m_a+m_e)$, use $r=q/[1+(1-q)/AFR]$. Confirm the ECU convention before converting measurements.

$$
n_{m,i}=n_a X_{a,i}+X_{f,i}+n_e X_{e,i},\qquad
N=\sum_i n_{m,i},\qquad W=n_{m,H_2O}.
$$

For water partial pressure $p$, write $T_d(p)$ for the inverse of water saturation pressure. The code uses REFPROP `PQ` at quality 1 for $p\ge611.657$ Pa, a cold-water inversion below that and $-\infty$ for zero vapor pressure.

$$
T_{dew}=T_d(P_{in}W/N),\qquad
\Delta T_e=T_e-T_d(P_eX_{e,H_2O}).
$$

An EGR margin below $-10^{-6}$ K stops the sweep. Determine cooler drainage, liquid carryover and revised vapor composition before modeling such a case. Wet fuel is checked at inlet pressure. No hydrocarbon dew point is calculated.

### All-vapor energy balance

`THERM0dll` supplies pure ideal-gas molar enthalpy at temperature in K and a dummy density of 0.001 mol/L. Ideal-gas enthalpy depends only on temperature. The mixer subtracts each species value at −60 °C and linearly interpolates a cached 2 K grid through 220 °C. Gas temperatures outside the grid raise an error. Reference offsets cancel because species are conserved in the mixer.

$$
H_j(T)=\sum_i n_{j,i}[h_i^0(T)-h_i^0(T_{ref})],\qquad
H_{in}=H_a(T_a)+H_f(T_f)+H_e(T_e).
$$

Bisection between the coolest and hottest active stream temperatures solves $H_m(T_v)=H_{in}$. Then

$$
\boxed{\Delta T_{margin}=T_v-T_{dew}},\qquad
q_{heat}=\frac{H_a(T_a)-H_a(T_{amb})}{m_a}.
$$

The numerical units of $q_{heat}$ are J/g or kJ/kg. Multiply by actual moist fresh-air flow in kg/s for thermal kW. The example has no absolute flow input. At fixed pressure and composition, preheat raises $T_v$ while the initial dew point stays constant.

### Liquid-water correction

For margins below $-10^{-6}$ K, define $p_s=p_{sat}(T)$. The remaining dry gas amount is $N-W$. For $p_s<P_{in}$, the liquid amount in mol/mol fuel is

$$
L(T)=\max\left(0,W-(N-W)\frac{p_s}{P_{in}-p_s}\right).
$$

Set $L=0$ if $p_s\ge P_{in}$. REFPROP `TQ` returns saturated vapor and liquid enthalpies in J/kg using `MASS BASE SI`. The model approximates the molar latent heat by $\ell(T)=0.018015268[h_g(T)-h_l(T)]$ J/mol. Solve

$$
H_m(T_{in})-L(T_{in})\ell(T_{in})=H_{in},\qquad
c_{liq}=\frac{1000\,L(T_{in})\,18.015268}{m_{tot}}\quad\text{g/kg}.
$$

The solver brackets the root from $\max(0.011, T_v)$ in °C to $T_{dew}$. If no liquid solution is bracketed, the cold phase remains unresolved. With liquid present the remaining gas is saturated at $T_{in}$. The reported `dew_point_c` and `margin_c` retain the original all-vapor basis.

### Reading a sweep row

| Output | Unit and interpretation |
|---|---|
| `preheat_c`, `air_c` | Rise in K and preheated air °C |
| `vapor_only_c`, `dew_point_c` | All-vapor mixed temperature and initial water dew point, °C |
| `margin_c`, `egr_margin_c` | Signed differences in K. EGR margin is `None` with zero EGR. |
| `inlet_c` | Estimated bulk inlet °C, including phase correction if solved |
| `condensate_g_per_kg` | g liquid/kg total incoming mixture |
| `air_water_x`, `mix_water_x` | Initial water mole fractions in fresh air and combined gas |
| `inlet_pa` | Absolute compressor inlet pressure, Pa |
| `heat_kj_per_kg_air` | Sensible heat per kg moist fresh air, kJ/kg |
| `mass_air_g`, `mass_fuel_g`, `mass_egr_g`, `mass_total_g` | Inlet masses and total in g/mol fresh fuel |
| `egr_fraction_actual` | EGR mass divided by total inlet mass including fuel |
| `afr`, `afr_st`, `lam` | Actual and stoichiometric moist fresh-air/fuel mass ratios and lambda |
| `mw_air`, `mw_fuel`, `mw_exhaust` | kg/kmol. Exhaust can be undefined for unresolved rich combustion at zero EGR. |
| `status` | Interpretation below |

| Status | How to interpret the result |
|---|---|
| `vapor` | Within tolerance or above saturation temperature. Inlet equals $T_v$, condensate zero. |
| `liquid_equilibrium` | Approximate phase-corrected temperature and liquid amount available. |
| `condensation_screen_only` | Negative margin with correction disabled. Inlet and liquid amount are `None`. |
| `cold_phase_unresolved` | No liquid root in the allowed interval. Same two fields are `None`. |

## 5. Reproducibility and limits

The lambda 1.05 stoichiometry example above gives `afr_st` ≈ 16.390588 and wet H₂O ≈ 0.18453285. The owner's original workbook uses lambda ≈ 1.000001 and wet H₂O ≈ 0.192459628; the local standalone script currently uses that near-stoichiometric lambda. Tests cover both cases explicitly. The mixer example is a separate illustrative operating point. For the 0 °C example above, a 15% total-inlet EGR fraction gives 289.5708 g air, 17.7087 g fuel and 54.2258 g EGR per mole of fresh fuel. The check is 54.2258 / 361.5053 ≈ 0.1500.

An earlier independent run with CoolProp 8.2.0 supplying the properties gave the following comparison points. A live REFPROP 10.0 run on 2026-12-31 reproduced these rounded results; see [VALIDATION.md](VALIDATION.md) for the installed-DLL checks and test scope.

| Preheat (K) | All-vapor (°C) | Initial dew point (°C) | Margin (K) | Corrected inlet (°C) | Liquid (g/kg) |
|---:|---:|---:|---:|---:|---:|
| 0 | 14.28 | 22.96 | −8.68 | 20.71 | 2.82 |
| 15 | 25.54 | 22.96 | +2.57 | 25.54 | 0 |

This is a steady, adiabatic, homogeneous gas mixing model. It neglects real-gas departures, changes in kinetic energy, wall heat transfer, local mixing trajectories, droplet transport, ice formation and finite-rate chemistry. A positive bulk margin alone cannot rule out local condensation. See [AGENTS.md](AGENTS.md) for the historical weather study and remaining checks.

## 6. Fuel / RH / EGR sensitivity study

Run `.\.venv\Scripts\python.exe lp_egr_sensitivity1.py` for the requested
24-case study: original `G17_FUEL` versus pure methane, ambient RH 5% versus
95%, and EGR mass fractions 0%, 5%, 10%, 15%, 20%, 25% on the total inlet basis.
Ambient, EGR and mixer pressures are all 84,270 Pa absolute. Ambient and fuel
temperatures are 0 °C and EGR temperature is 83 °C. Lambda is held at 1.0;
fresh-air preheat uses the existing 0–30 K range in 1 K increments. Ambient RH
sets the original water inventory, which stays fixed through each preheat sweep.

The script reuses one `Mixer`, runs serially, and uses `phase_correct=False` to
compare the **all-vapor** temperature, initial mixed dew point and margin.
It preserves the upstream-condensing EGR exception. Negative-margin rows have
status `condensation_screen_only` with missing corrected inlet and liquid
fields; those missing values are not zero condensation. No production mixer
equations are changed, and importing this driver does not execute the study.

Outputs are written beside the script by default; `--output-dir` changes the
destination and `--refprop-path` overrides the configured property directory.
Rerunning replaces these sensitivity outputs, leaving `lp_egr_sweep.*` intact:

- `lp_egr_sensitivity1.csv`: 744 rows, all original sweep fields plus input
  metadata (`fuel_name`, JSON `fuel_mole_fractions`, `rh`, requested
  `egr_fraction`, `ambient_c`, `fuel_c`, `egr_c`, `pressure_pa`, `egr_pa`,
  `rh_basis`, `phase_correct`, `refprop_version`). Pressure, lambda and stream
  mass fields retain the conventions above.
- `lp_egr_sensitivity1_summary.csv`: 24 cases with dew point, EGR margin,
  all-vapor temperatures and margins at 0, 15 and 30 K preheat, and
  `first_nonnegative_margin_preheat_c`. This is the first passing **1 K grid
  setting**, not an exact minimum or a selected design margin. A missing
  setting is labeled `not_reached_within_30_K`.
- `lp_egr_sensitivity1_differences.csv`: paired RH95-minus-RH5 and
  methane-minus-G17 changes in all-vapor temperature and dew point, at each
  EGR/preheat setting. Temperature differences are numerically K or °C.
- `lp_egr_sensitivity1.png`: four fuel/RH panels, with EGR identified by color;
  solid lines show all-vapor temperature and dotted lines show initial dew point.
- `lp_egr_sensitivity1_margin.png`: corresponding condensation-margin curves.
- `lp_egr_sensitivity1_differences.png`: magnified all-vapor temperature effects
  of RH and fuel; each panel uses its own vertical scale.

The REFPROP 10.0 run on 2026-12-31 found RH-induced all-vapor changes of
-0.00343 to +0.02257 K, and methane-minus-G17 changes of -0.01443 to 0 K over
this grid. These small modeled differences are not established measurement
accuracy. Dew point changes are larger: RH95-minus-RH5 ranges from +1.94389
to +34.23978 K (the largest shift is at zero EGR); methane-minus-G17 ranges
from -0.05324 to +0.32967 K. All cases reach a nonnegative bulk margin by
15 K on the sampled grid. No droplet-impact guarantee or design margin is
inferred from that crossing.

## 7. Candidate preheat strategy

The owner proposed a provisional 5 K bulk margin, 99% ambient RH, pure methane
and 25% EGR for preheat as a function of ambient temperature. See
[PREHEAT_STRATEGY.md](PREHEAT_STRATEGY.md) for the initial REFPROP check, its
fixed operating inputs and illustrative ambient checkpoints. At 0 °C ambient,
84.27 kPa, 0 °C fuel, 83 °C EGR and lambda 1, the 25% EGR case needs about
22.35 K preheat. The initial mixed dew point is 31.0792 °C and the targeted
all-vapor temperature is 36.0792 °C.

25% EGR is not a universal worst case across the 0–25% range because EGR
supplies both water and heat. If the strategy must cover that range, select
the greatest required rise over EGR at each ambient temperature. The proposed
5 K margin is not a validated compressor-protection margin, and 99% RH is not
a bound on fully saturated air. Existing sensitivity results remain the
original zero-margin screening study.

### Equation references

- [REFPROP 10 legacy API, THERM0dll](https://refprop-docs.readthedocs.io/en/latest/DLL/legacy.html#f/_/THERM0dll)
- [REFPROP 10 high-level API and units](https://refprop-docs.readthedocs.io/en/latest/DLL/high_level.html)
- [Murphy and Koop (2005), water and ice vapor pressure](https://doi.org/10.1256/qj.04.94)
