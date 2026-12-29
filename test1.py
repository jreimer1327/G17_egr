from g17_stoich import balance, G17_FUEL, RefpropWater

water = RefpropWater(r"C:\Program Files (x86)\REFPROP")

air = water.air(
    temp_c=0,
    rh=0.30,
    pressure_pa=100000
)

result = balance(G17_FUEL, air, lam=1.00)

print(result["wet"])
