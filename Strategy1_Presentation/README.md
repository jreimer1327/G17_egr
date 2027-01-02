# Overview

The objective is to produce a quarto rendered pdf that requestes detailed engine specific operating parameters from Volvo (the manufacture of the G17 engine) and presents the 'CPS Proposed Stratgey 1'  (lp_egr_strategy1) for review by both Volvo and CPS engineering.  Volvo is the engine manufacture and CPS procures the engine from Volo and packages the engine into a complete genset for use in the particular applcation.

## Application Details

This application is a prime/continious power behind-the-meter power generation facality located in Utah at approx 5,200 ft elevation.  Generally, the engine generators are packaged by CPS in enclosures containing 6 engine generator sets.  The temperature range and selected amb pressure are represenative of this location, the open-meteo data is generated using the project location.

## Document Guidelines

The presentation of the results does not need to include the decision tree but it should clearly define the results and assumptions and basis as applicable.  Attachments should be listed, these are separate files expected to be include with the rendered report.  References to project decisions and other files are not required, in liue, provide the final assumption and basis if applicable.  At the conclusion, this report and any selected Attachments should appear as a complete deliverable but are not required to reveal the project evolution, just a self contained snapshot of the lp_egr_strategy1 findings and the addational items as outlined below.

## Document Outline

Major points are outlined below in the desired order.  Consider the language draft and improve the flow and/or clarity as applicable.

### Abstract

Previously, guidlines have been requested from Volvo for succesful implimentation of the G17 stochiometric, natural gas engine with low pressure EGR, however, information has not been delivered convering compressor protection from egr condensation droplets.  The field test engine compressor blades showed signs of erosion the week of Dec 7th 2026; this is presumed by CPS to be due to impact with egr condensation droplets as this single test engine assembly does not employ any intake air pre-heat strategy.  In effort to drive towards a succesful package design with the preceived limitations of the G17 EGR design CPS has assembled this document presenting a preliminary intake air pre-heating strategy.  In order to more fully vet the proposed strategy addational engine information and guaidance from Volvo is requested.

### Requested Information From Volvo

- EGR Fraction Map:  Provide a map of target EGR fraction vs load or air/fuel inlet mass flow applicable to steady state operation.  Define the calculation basis for EGR fraction (fresh air, or fresh air + fuel basis).
  - CAN Parameters: Via J1939, CAN XCP, CAN CCP as applicable, provide the following parameters:
    - Inlet air Mass Flow
    - Inlet Fuel Mass Flow
    - Calculated EGR fraction, if available, and/or
    - Intake manifold absolute pressure, temperature and 
    - Speed density function, so that EGR fraction can be reliable estimated.
- EGR Outlet Temperature/Pressure: Provide a map or corelation of pressure drop across the EGR cooler vs EGR mass flow, and EGR outlet tempurature as a function of EGR mass flow and engine jacket water coolant temperatue.
  - CAN Parameters: Via J1939, CAN XCP, CAN CCP as applicable, provide the following parameters:
    - EGR outlet temperature, that is temperature directly before the EGR throttle valve.
- Compressor Inlet Pressure Depression (final mixing pressure): provide a map or corelation of the expected pressure differential between the compressor inlet and the freah air supply (post air filter) against fresh air mass flow.
- Intake air Sensors: Does the engine have an intake air temperature and humdity sensor?  If so describe the sensor location.
  - CAN Parameters: Via J1939, CAN XCP, CAN CCP as applicable, provide the following parameters:
    - Intake air pressure, temperature, humidity, if availible

As it relates to cold engine startup and load acceptance please provide the following:

- General guidelines for engine block preheating, starting and warmup, cooldown etc.
- Describe the strategy, if any, that is employed in the ecu to protect the compressor upon cold startup.
  - How does this affect available power?
  - From a 0C engine block, engine stoped, what is the estimated time until rated power can be delivered?  What is the recomended control strategy?
  - Same as above, just starting at 38C (with jacket water block heater)
- What is the coldest EGR outlet temperature allowed by the ECU durring start-up/ warm-up? 
- How do you recomend the intake air pre-heating strategy propose by CPS be modified in include this warm-up case?

### CPS System Model

The simplified diagram below depicts the model used by CPS to create and evaluate the CPS Proposed Stratgey 1.
{Insert the system diagram from WALKTHROUGH.md}

Include the state definitions used in the schematic.

### CPS Proposed Stratgey 1

The following strategy proposed by CPS is to apply a sensible heat preheater to the incoming fresh air stream in such a way as to provide final mixture (air + fuel + egr) temperature margin of 5C above the mixture dew-point.

{Insert assumptions, results, limitation of the model from lp_egr_strategy1}

{csv outputs should be Attachments, plot outputs should be directly incorporated and described.  All parameter names should be fully described as establish in LP_EGR_STRATEGY1_DOC.md}

### PreHeater Duty - Preliminary

{Using the already establshed output from lp_egr_strategy1, assume a fuel heat rate of 1070kW (LHV basis) when the engine produces 414kWm, using 50.03 MJ/kg (LHV) for the methane fuel to establish a sensible heat input curve according to the proposed strategy 1.  

Clearly, this is preliminary and improved guidance from Volvo on EGR fraction vs load/fresh air mass flow should be reviewed before final design.

Use this oportunity to illistrate correct usage of the csv output for this calculation from fuel consumption, given the csv uses the correct lambda.}

### Modeling Details

{Use this section to describe the concepts presented in MODEL.md (and possibly elsewhere).  In generally this section should reveal the dew point conectps and mixing formula and other formula and modeling approaches employed }

### Example Stochiometric Results

For review the stochiometric results for air + fuel + egr and pure exhaust are presented below.  These cases are presented to allow independent review of mixtures used for dew point evaluation.

{calculate and tabulate the mixture as mole %, 1 mole fuel basis and pure exhaust, and compressor inlet mix:
 0% egr, 25C air, 100% RH, lambda = 1.0, fuel = pure methane;
 20% egr, 25C air, 100% RH, lambda = 1.0 fuel = pure methan}