from ctREFPROP.ctREFPROP import REFPROPFunctionLibrary

# REFPROP installation directory
RP_PATH = r"C:\Program Files (x86)\REFPROP"

# Initialize REFPROP
RP = REFPROPFunctionLibrary(RP_PATH)
RP.SETPATHdll(RP_PATH)

# Check version
print(RP.RPVersion())

# Define unit system
MASS_BASE_SI = RP.GETENUMdll(0, "MASS BASE SI").iEnum

# State conditions
T = 25 + 273.15      # K
P = 101325            # Pa absolute

# Calculate properties
result = RP.REFPROPdll(
    "METHANE",
    "TP",
    "D;H;S;CP;CV;Z",
    MASS_BASE_SI,
    0,
    0,
    T,
    P,
    [1.0]
)

# Check for errors
if result.ierr > 0:
    raise RuntimeError(result.herr)

if result.ierr < 0:
    print("Warning:", result.herr)

# Extract results
rho, h, s, cp, cv, Z = result.Output[:6]

print(f"Density       = {rho:.5f} kg/m³")
print(f"Enthalpy      = {h:.2f} J/kg")
print(f"Entropy       = {s:.2f} J/kg-K")
print(f"Cp            = {cp:.2f} J/kg-K")
print(f"Cv            = {cv:.2f} J/kg-K")
print(f"Compressibility = {Z:.6f}")