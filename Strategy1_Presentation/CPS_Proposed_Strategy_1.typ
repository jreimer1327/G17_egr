// Simple numbering for non-book documents
#let equation-numbering = "(1)"
#let callout-numbering = "1"
#let subfloat-numbering(n-super, subfloat-idx) = {
  numbering("1a", n-super, subfloat-idx)
}

// Theorem configuration for theorion
// Simple numbering for non-book documents (no heading inheritance)
#let theorem-inherited-levels = 0

// Theorem numbering format (can be overridden by extensions for appendix support)
// This function returns the numbering pattern to use
#let theorem-numbering(loc) = "1.1"

// Default theorem render function
#let theorem-render(prefix: none, title: "", full-title: auto, body) = {
  if full-title != "" and full-title != auto and full-title != none {
    strong[#full-title.]
    h(0.5em)
  }
  body
}
// Some definitions presupposed by pandoc's typst output.
#let content-to-string(content) = {
  if content.has("text") {
    content.text
  } else if content.has("children") {
    content.children.map(content-to-string).join("")
  } else if content.has("body") {
    content-to-string(content.body)
  } else if content == [ ] {
    " "
  }
}

#let horizontalrule = line(start: (25%,0%), end: (75%,0%))

#let endnote(num, contents) = [
  #stack(dir: ltr, spacing: 3pt, super[#num], contents)
]

#show terms.item: it => block(breakable: false)[
  #text(weight: "bold")[#it.term]
  #block(inset: (left: 1.5em, top: -0.4em))[#it.description]
]

// Some quarto-specific definitions.

#show raw.where(block: true): set block(
    fill: luma(230),
    width: 100%,
    inset: 8pt,
    radius: 2pt
  )

#let block_with_new_content(old_block, new_content) = {
  let fields = old_block.fields()
  let _ = fields.remove("body")
  if fields.at("below", default: none) != none {
    // TODO: this is a hack because below is a "synthesized element"
    // according to the experts in the typst discord...
    fields.below = fields.below.abs
  }
  block.with(..fields)(new_content)
}

#let empty(v) = {
  if type(v) == str {
    // two dollar signs here because we're technically inside
    // a Pandoc template :grimace:
    v.matches(regex("^\\s*$")).at(0, default: none) != none
  } else if type(v) == content {
    if v.at("text", default: none) != none {
      return empty(v.text)
    }
    for child in v.at("children", default: ()) {
      if not empty(child) {
        return false
      }
    }
    return true
  }

}

// Subfloats
// This is a technique that we adapted from https://github.com/tingerrr/subpar/
#let quartosubfloatcounter = counter("quartosubfloatcounter")

#let quarto_super(
  kind: str,
  caption: none,
  label: none,
  supplement: str,
  position: none,
  subcapnumbering: "(a)",
  body,
) = {
  context {
    let figcounter = counter(figure.where(kind: kind))
    let n-super = figcounter.get().first() + 1
    set figure.caption(position: position)
    [#figure(
      kind: kind,
      supplement: supplement,
      caption: caption,
      {
        show figure.where(kind: kind): set figure(numbering: _ => {
          let subfloat-idx = quartosubfloatcounter.get().first() + 1
          subfloat-numbering(n-super, subfloat-idx)
        })
        show figure.where(kind: kind): set figure.caption(position: position)

        show figure: it => {
          let num = numbering(subcapnumbering, n-super, quartosubfloatcounter.get().first() + 1)
          show figure.caption: it => block({
            num.slice(2) // I don't understand why the numbering contains output that it really shouldn't, but this fixes it shrug?
            [ ]
            it.body
          })

          quartosubfloatcounter.step()
          it
          counter(figure.where(kind: it.kind)).update(n => n - 1)
        }

        quartosubfloatcounter.update(0)
        body
      }
    )#label]
  }
}

// callout rendering
// this is a figure show rule because callouts are crossreferenceable
#show figure: it => {
  if type(it.kind) != str {
    return it
  }
  let kind_match = it.kind.matches(regex("^quarto-callout-(.*)")).at(0, default: none)
  if kind_match == none {
    return it
  }
  let kind = kind_match.captures.at(0, default: "other")
  kind = upper(kind.first()) + kind.slice(1)
  // now we pull apart the callout and reassemble it with the crossref name and counter

  // when we cleanup pandoc's emitted code to avoid spaces this will have to change
  let old_callout = it.body.children.at(1).body.children.at(1)
  let old_title_block = old_callout.body.children.at(0)
  let children = old_title_block.body.body.children
  let old_title = if children.len() == 1 {
    children.at(0)  // no icon: title at index 0
  } else {
    children.at(1)  // with icon: title at index 1
  }

  // TODO use custom separator if available
  // Use the figure's counter display which handles chapter-based numbering
  // (when numbering is a function that includes the heading counter)
  let callout_num = it.counter.display(it.numbering)
  let new_title = if empty(old_title) {
    [#kind #callout_num]
  } else {
    [#kind #callout_num: #old_title]
  }

  let new_title_block = block_with_new_content(
    old_title_block,
    block_with_new_content(
      old_title_block.body,
      if children.len() == 1 {
        new_title  // no icon: just the title
      } else {
        children.at(0) + new_title  // with icon: preserve icon block + new title
      }))

  align(left, block_with_new_content(old_callout,
    block(below: 0pt, new_title_block) +
    old_callout.body.children.at(1)))
}

// 2023-10-09: #fa-icon("fa-info") is not working, so we'll eval "#fa-info()" instead
#let callout(body: [], title: "Callout", background_color: rgb("#dddddd"), icon: none, icon_color: black, body_background_color: white) = {
  block(
    breakable: false, 
    fill: background_color, 
    stroke: (paint: icon_color, thickness: 0.5pt, cap: "round"), 
    width: 100%, 
    radius: 2pt,
    block(
      inset: 1pt,
      width: 100%, 
      below: 0pt, 
      block(
        fill: background_color,
        width: 100%,
        inset: 8pt)[#if icon != none [#text(icon_color, weight: 900)[#icon] ]#title]) +
      if(body != []){
        block(
          inset: 1pt, 
          width: 100%, 
          block(fill: body_background_color, width: 100%, inset: 8pt, body))
      }
    )
}


// syntax highlighting functions from skylighting:
/* Function definitions for syntax highlighting generated by skylighting: */
#let EndLine() = raw("\n")
#let Skylighting(fill: none, number: false, start: 1, sourcelines) = {
   let blocks = []
   let lnum = start - 1
   let bgcolor = rgb("#f1f3f5")
   for ln in sourcelines {
     if number {
       lnum = lnum + 1
       blocks = blocks + box(width: if start + sourcelines.len() > 999 { 30pt } else { 24pt }, text(fill: rgb("#aaaaaa"), [ #lnum ]))
     }
     blocks = blocks + ln + EndLine()
   }
   block(fill: bgcolor, width: 100%, inset: 8pt, radius: 2pt, blocks)
}
#let AlertTok(s) = text(fill: rgb("#ad0000"),raw(s))
#let AnnotationTok(s) = text(fill: rgb("#5e5e5e"),raw(s))
#let AttributeTok(s) = text(fill: rgb("#657422"),raw(s))
#let BaseNTok(s) = text(fill: rgb("#ad0000"),raw(s))
#let BuiltInTok(s) = text(fill: rgb("#003b4f"),raw(s))
#let CharTok(s) = text(fill: rgb("#20794d"),raw(s))
#let CommentTok(s) = text(fill: rgb("#5e5e5e"),raw(s))
#let CommentVarTok(s) = text(style: "italic",fill: rgb("#5e5e5e"),raw(s))
#let ConstantTok(s) = text(fill: rgb("#8f5902"),raw(s))
#let ControlFlowTok(s) = text(weight: "bold",fill: rgb("#003b4f"),raw(s))
#let DataTypeTok(s) = text(fill: rgb("#ad0000"),raw(s))
#let DecValTok(s) = text(fill: rgb("#ad0000"),raw(s))
#let DocumentationTok(s) = text(style: "italic",fill: rgb("#5e5e5e"),raw(s))
#let ErrorTok(s) = text(fill: rgb("#ad0000"),raw(s))
#let ExtensionTok(s) = text(fill: rgb("#003b4f"),raw(s))
#let FloatTok(s) = text(fill: rgb("#ad0000"),raw(s))
#let FunctionTok(s) = text(fill: rgb("#4758ab"),raw(s))
#let ImportTok(s) = text(fill: rgb("#00769e"),raw(s))
#let InformationTok(s) = text(fill: rgb("#5e5e5e"),raw(s))
#let KeywordTok(s) = text(weight: "bold",fill: rgb("#003b4f"),raw(s))
#let NormalTok(s) = text(fill: rgb("#003b4f"),raw(s))
#let OperatorTok(s) = text(fill: rgb("#5e5e5e"),raw(s))
#let OtherTok(s) = text(fill: rgb("#003b4f"),raw(s))
#let PreprocessorTok(s) = text(fill: rgb("#ad0000"),raw(s))
#let RegionMarkerTok(s) = text(fill: rgb("#003b4f"),raw(s))
#let SpecialCharTok(s) = text(fill: rgb("#5e5e5e"),raw(s))
#let SpecialStringTok(s) = text(fill: rgb("#20794d"),raw(s))
#let StringTok(s) = text(fill: rgb("#20794d"),raw(s))
#let VariableTok(s) = text(fill: rgb("#111111"),raw(s))
#let VerbatimStringTok(s) = text(fill: rgb("#20794d"),raw(s))
#let WarningTok(s) = text(style: "italic",fill: rgb("#5e5e5e"),raw(s))



#let article(
  title: none,
  subtitle: none,
  authors: none,
  keywords: (),
  date: none,
  abstract-title: none,
  abstract: none,
  thanks: none,
  cols: 1,
  lang: "en",
  region: "US",
  font: none,
  fontsize: 11pt,
  title-size: 1.5em,
  subtitle-size: 1.25em,
  heading-family: none,
  heading-weight: "bold",
  heading-style: "normal",
  heading-color: black,
  heading-line-height: 0.65em,
  mathfont: none,
  codefont: none,
  linestretch: 1,
  sectionnumbering: none,
  linkcolor: none,
  citecolor: none,
  filecolor: none,
  toc: false,
  toc_title: none,
  toc_depth: none,
  toc_indent: 1.5em,
  doc,
) = {
  // Set document metadata for PDF accessibility
  set document(title: title, keywords: keywords)
  set document(
    author: authors.map(author => content-to-string(author.name)).join(", ", last: " & "),
  ) if authors != none and authors != ()
  set par(
    justify: true,
    leading: linestretch * 0.65em
  )
  set text(lang: lang,
           region: region,
           size: fontsize)
  set text(font: font) if font != none
  show math.equation: set text(font: mathfont) if mathfont != none
  show raw: set text(font: codefont) if codefont != none

  set heading(numbering: sectionnumbering)

  show link: set text(fill: rgb(content-to-string(linkcolor))) if linkcolor != none
  show ref: set text(fill: rgb(content-to-string(citecolor))) if citecolor != none
  show link: this => {
    if filecolor != none and type(this.dest) == label {
      text(this, fill: rgb(content-to-string(filecolor)))
    } else {
      text(this)
    }
   }

  let has-title-block = title != none or (authors != none and authors != ()) or date != none or abstract != none
  if has-title-block {
    place(
      top,
      float: true,
      scope: "parent",
      clearance: 4mm,
      block(below: 1em, width: 100%)[

        #if title != none {
          align(center, block(inset: 2em)[
            #set par(leading: heading-line-height) if heading-line-height != none
            #set text(font: heading-family) if heading-family != none
            #set text(weight: heading-weight)
            #set text(style: heading-style) if heading-style != "normal"
            #set text(fill: heading-color) if heading-color != black

            #text(size: title-size)[#title #if thanks != none {
              footnote(thanks, numbering: "*")
              counter(footnote).update(n => n - 1)
            }]
            #(if subtitle != none {
              parbreak()
              text(size: subtitle-size)[#subtitle]
            })
          ])
        }

        #if authors != none and authors != () {
          let count = authors.len()
          let ncols = calc.min(count, 3)
          grid(
            columns: (1fr,) * ncols,
            row-gutter: 1.5em,
            ..authors.map(author =>
                align(center)[
                  #author.name \
                  #author.affiliation \
                  #author.email
                ]
            )
          )
        }

        #if date != none {
          align(center)[#block(inset: 1em)[
            #date
          ]]
        }

        #if abstract != none {
          block(inset: 2em)[
          #text(weight: "semibold")[#abstract-title] #h(1em) #abstract
          ]
        }
      ]
    )
  }

  if toc {
    let title = if toc_title == none {
      auto
    } else {
      toc_title
    }
    block(above: 0em, below: 2em)[
    #outline(
      title: toc_title,
      depth: toc_depth,
      indent: toc_indent
    );
    ]
  }

  doc
}

#set table(
  inset: 6pt,
  stroke: none
)
#set page(footer: context [
  #set text(size: 8pt, fill: rgb("586773"))
  CPS / Volvo engineering review · Preliminary #h(1fr) #counter(page).display("1")
])
#show link: set text(fill: rgb("00695c"))
#let brand-color = (:)
#let brand-color-background = (:)
#let brand-logo = (:)

#set page(
  paper: "us-letter",
  margin: (bottom: 0.65in,left: 0.65in,right: 0.65in,top: 0.65in,),
  numbering: "1",
  columns: 1,
)

#show: doc => article(
  title: [CPS Proposed Strategy 1 - G17 Compressor Inlet Protection],
  subtitle: [Volvo G17 LP-EGR • Compressor-inlet preheating],
  authors: (
    ( name: [J.Reimer, CPS],
      affiliation: [],
      email: [] ),
    ),
  date: [2 January 2027],
  lang: "en",
  font: ("Calibri",),
  fontsize: 10pt,
  heading-family: ("Calibri",),
  sectionnumbering: "1.1.a",
  toc_title: [Table of contents],
  toc_depth: 3,
  doc,
)

= Abstract
<abstract>
CPS packages Volvo G17 stoichiometric natural-gas engines for prime/continuous, behind-the-meter generation in Utah at approximately 5,200 ft elevation. The proposed enclosures each contain six generator sets. CPS has requested engine operating guidance from Volvo; guidance specifically addressing compressor protection from LP-EGR condensation droplets remains outstanding.

CPS reports that the field-test engine's compressor blades showed signs of erosion during the week of 7 December 2026. That installation has no intake-air preheat strategy. CPS suspects droplet impact associated with EGR condensation, but the reported damage does not by itself establish that mechanism. Inspection findings and engine operating data are needed to assess the cause.

This report presents a preliminary fresh-air preheat strategy and requests the Volvo information needed to assess it. The calculation mixes moist air, fresh methane fuel and cooled wet exhaust immediately before the compressor. At each ambient temperature, the strategy selects the largest required preheat over 0--25% EGR mass fraction to maintain a #strong[5 K bulk mixed-gas temperature margin above the initial mixture dew point]. It assumes 100% ambient RH relative to water, 84.27 kPa absolute pressure, stoichiometric combustion and 83 °C incoming EGR during warmed-up operation.

Across the −28 to 40 °C ambient grid, the largest required air-temperature rise is #strong[47.46 K at −28 °C], producing heated fresh air at #strong[19.46 °C]. With the specified 1,070 kW LHV fuel input, preliminary sensible air-heater duty peaks at #strong[17.57 kW per engine], or #strong[105.44 kW for six engines] at that condition. These are heat delivered to the fresh air, before equipment losses or design allowances.

CPS proposes evaluating a blend door selecting cool fresh air or air warmed around the engine block, followed by an #strong[18 kW electric grid heater per engine]. Recovered heat would be used first, with electric heat supplying the remaining demand. Historical temperature exposure and this preliminary arrangement are presented with the heater-duty results.

The result is a proposed steady operating guideline for review. The 5 K margin is a selected calculation target, not an established compressor-durability criterion. Startup, wet EGR entering the mixer, local cold surfaces and droplet transport require additional assessment. Volvo's EGR operating maps, sensor information and cold-start guidance are central to that review.

#strong[Review requested:] confirm the operating assumptions, identify necessary changes to the margin and control strategy, and provide the engine-specific information in the next section. Numerical CSV attachments and complete field definitions accompany this report.

#pagebreak()
= Requested information from Volvo
<requested-information-from-volvo>
== Steady operation and available signals
<steady-operation-and-available-signals>
Please provide data applicable to the G17 engine and ECU calibration used in this application, including operating limits and validity ranges.

#table(
  columns: (25%, 75%),
  align: (auto,auto,),
  table.header([Requested item], [Information needed for the CPS model and controls],),
  table.hline(),
  [#strong[EGR fraction map]], [Target and achieved EGR versus engine load, speed and/or fresh air and fuel mass flows. Give the exact numerator and denominator, whether air is dry or moist, and whether fuel is included. This report uses EGR / (moist fresh air + fresh fuel + EGR).],
  [#strong[Mass-flow and EGR signals]], [Availability of fresh-air mass flow, fresh-fuel mass flow and calculated EGR fraction via J1939, CAN XCP or CAN CCP. If EGR is not available directly, provide intake manifold absolute pressure, manifold temperature, engine speed and the calibrated speed-density/volumetric-efficiency relationship needed to infer total charge flow and EGR.],
  [#strong[EGR cooler performance]], [Cooler pressure drop versus EGR mass flow, and gas outlet temperature versus EGR flow and engine jacket-water temperature; state coolant-flow and other boundary conditions. Identify the lowest credible gas outlet temperature in warmed-up service.],
  [#strong[EGR temperature signal]], [Availability and physical location of gas-temperature measurement directly before the EGR throttle valve. Distinguish this location from the model's cooled EGR state at final mixing. Provide pressure information where available.],
  [#strong[Compressor-inlet pressure]], [Pressure depression from the post-filter fresh-air supply to the compressor inlet versus fresh-air mass flow, with the associated EGR flow. This determines the final mixing pressure.],
  [#strong[Intake sensors]], [Presence and exact location of air temperature, RH and absolute-pressure sensors relative to the filter, proposed heater, fuel entry, EGR entry and compressor. Identify available CAN signals.],
)
For each signal, please provide its identifier/address, units, scale and offset, update rate, valid range, accuracy, fault/invalid indication and access requirements. Distinguish measured values from ECU estimates. For maps, identify the hardware and software calibration, test conditions, interpolation guidance and any restrictions at the site's elevation.

Confirm any allowable compressor-inlet temperature range and the dew-point margin or other compressor-protection criterion recommended by Volvo. Please also advise what inspection evidence or operating records are needed to determine the cause of the reported blade erosion.

== Cold starting, warm-up and load acceptance
<cold-starting-warm-up-and-load-acceptance>
Please provide:

+ Recommended block/jacket-water preheating, lubrication-temperature requirements, starting sequence, warm-up, minimum continuous load and cooldown guidance.
+ The ECU strategy, if any, for protecting the compressor during cold starting and warm-up, including EGR enable/inhibit logic and its effect on available power.
+ For a stopped engine with a #strong[0 °C block], the recommended control sequence and estimated time to full rated power. State required ambient, oil, coolant and intake conditions.
+ The same information for a stopped engine with a #strong[38 °C block maintained by a jacket-water heater].
+ The coldest EGR gas outlet temperature permitted by the ECU during startup/warm-up, the measurement or estimate used, and the action taken below that limit.
+ Recommended changes to CPS's proposed intake-air preheat strategy during warm-up, including heater sequencing, EGR restrictions, load limits and transition to normal operation.
+ The earliest stage after starting at which the engine can support an #strong[18 kW electrical heater load per generator], including allowable load steps and effects on other available power. CPS will coordinate alternator and electrical-supply capability; no pre-start power source is assumed here.

The 83 °C EGR assumption in this report applies to warmed-up operation. It does not answer these startup questions. Please identify any conditions under which liquid can reach the compressor despite acceptable bulk mixed temperature.

#pagebreak()
= CPS system model
<cps-system-model>
The schematic shows the flow connections and property locations used in the calculation. Air, fuel and EGR mix at a common point immediately before the compressor. Downstream components establish the EGR source composition; their temperature and pressure histories are not solved.

#figure([
#box(image("assets/system_diagram.png", width: 100.0%))
], caption: figure.caption(
position: bottom, 
[
Simplified LP-EGR system and calculation states. Green boxes identify the inlet-model streams and heater. No water separation is credited.
]), 
kind: "quarto-float-fig", 
supplement: "Figure", 
)
<fig-system>


#table(
  columns: (25%, 75%),
  align: (auto,auto,),
  table.header([State], [Location and modeled properties],),
  table.hline(),
  [#strong[A --- Ambient air]], [Original fresh air before sensible heating. Temperature, water-basis RH and local absolute pressure determine water mole fraction and the stoichiometric fresh-air requirement. Filter pressure loss is not modeled.],
  [#strong[B --- Heated moist air]], [Fresh air leaving the heater, before fuel/EGR addition. Temperature is ambient plus preheat rise. Water mole fraction and air mass remain those at A. At equal pressure, RH falls as temperature rises.],
  [#strong[F --- Fresh fuel]], [Regulated fuel entering the common mixer. Pure methane; temperature follows the bounded ambient rule below. Fuel heating/pressure regulation is outside the air-heater energy balance.],
  [#strong[E --- Cooled EGR]], [Gas entering the mixer after the cooler/valve path. Temperature 83 °C, pressure 84.27 kPa; wet composition from the combustion balance. Its mass is set by the total-inlet EGR fraction.],
  [#strong[M --- Mixed inlet]], [Homogeneous air + fuel + EGR immediately before the compressor. Calculate initial water fraction, water dew point, all-vapor enthalpy-balance temperature and their difference. The modeled boundary ends here.],
)
The EGR branch retains all exhaust water as vapor. The model gives no credit for a dropout pot, drain or other separation. If the incoming EGR is below its own water dew point, the calculation stops with an error; it does not assume that droplets disappear or that the pot removes them. For the present warmed-up case, incoming EGR stays above its dew point throughout the evaluated grid.

#pagebreak()
= CPS Proposed Strategy 1
<cps-proposed-strategy-1>
Using the CPS system model, CPS has devised a simple target pre-heat strategy to protect the compressor from errosion caused by droplet impact for steady operation. In general, this concept simply proposes to supply adaquate sensible heat addation to the fresh air supply to acheive a final mixture of EGR, fuel, and pre-heated air at a temperature that is above the final mixture dew point. Local droplet formation due to factors such as uneven initial mixing and mixing wall heat transfer are possible concerns even if the calculated final mixture temperature is above the dew point. Therefore, the target final mixture temperatue is elevated above the dew point by a margin of $5^compose upright(C)$. CPS has not independently validated that this proposed margin is sufficent.

The thermodynamic strategy provides the target for initial heating-system sizing. A preliminary waste-heat/electric arrangement is proposed in the heater-duty section; detailed hardware and control design remain to be developed. Generally, the approach taken is to assume what is believed to be conservative values for unknown parameters so as not to underestimate the preheating required. This strategy may be overly conservative; the requested information from Volvo is needed for a more detailed assessment.

== Operating Basis and Assumptions
<operating-basis-and-assumptions>
The engine is assumed to be operating in steady state in an ambient of any temperature within the selected range with an EGR fraction anywhere between 0-25%. The fresh air begins at the ambient temperature and 100% relative humidity and a pre-heat (change in temperature is applied) to the fresh air before calculating the mixture. For each $1^compose upright(C)$ ambient, the EGR fraction that requires the #strong[highest] pre-heat to acheive the final dew point margin is considered the controlling EGR fraction for pre-heat required at this starting ambient temperature. By this way, for each starting ambient temperature the controlling EGR fraction and required pre-heat are tabulated. The table below details parameters and assumptions.

#table(
  columns: (25%, 75%),
  align: (auto,auto,),
  table.header([Item], [Basis used in this report],),
  table.hline(),
  [Ambient range], [−28 to 40 °C inclusive, in 1 °C steps (69 points). This brackets the reported historical minimum of −27.1 °C.],
  [Ambient RH], [100% relative to liquid/supercooled water, including below freezing. No water is added or removed during heating.],
  [Pressure], [Ambient, EGR and final mixed inlet each 84.27 kPa absolute. Restriction and valve pressure drops are not resolved.],
  [Fuel], [100% methane by mole. Its entering temperature is original ambient clipped to 0--7.2 °C.],
  [Combustion], [Lambda 1.0; complete stoichiometric products.],
  [EGR], [0--25% of total compressor-inlet mass, including moist fresh air and fuel. Incoming exhaust gas at 83 °C.],
  [Target], [All-vapor mixed temperature minus initial mixed water dew point ≥ 5 K.],
  [Mixing/properties], [Adiabatic homogeneous ideal-gas mixing; REFPROP 10.0 species enthalpies and water saturation properties.],
  [Incoming liquid], [None. Already-condensing EGR is rejected. No dropout-pot removal is assumed.],
  [Heater capacity], [No equipment rise limit imposed.],
)
The assumed fuel law is

$ T_f = min\(max\(T_(a m b)\,0\)\,7.2\)quad\[zws^compose upright(C)\]. $

Fuel arrives through underground piping, with some piping exposed in the enclosure. CPS assumes a 7.2 °C ground-exit temperature. Heat trace and insulation near the engine maintain a 0 °C minimum fuel temperature, based on CPS's reported manufacturer requirement. Between 0 and 7.2 °C ambient, fuel is assumed to follow ambient; above 7.2 °C, no further warming is credited. The rule uses #strong[original ambient], not the heated-air temperature. Fuel heat-trace duty is separate.

The EGR cooler uses engine jacket water, with thermostat cracking at 82 °C. CPS selects 83 °C gas temperature as a conservative warmed-up assumption on that basis. It is not a supplied measurement of EGR outlet temperature or a guarantee that the coolant circuit maintains that temperature during all operating conditions.

#pagebreak()
== Results and interpretation
<results-and-interpretation>
The strategy maximizes the required preheat over EGR at every ambient point. The most demanding EGR fraction changes with ambient temperature; using 25% EGR alone would miss interior maxima and the warm-end zero-EGR maximum.

#table(
  columns: (20%, 20%, 20%, 20%, 20%),
  align: (auto,auto,auto,auto,auto,),
  table.header([Ambient (°C)], [Fuel (°C)], [Required rise (K)], [Heated air (°C)], [Limiting EGR (%)],),
  table.hline(),
  [-28], [0.0], [47.4598], [19.4598], [25.0000],
  [-20], [0.0], [39.8154], [19.8154], [25.0000],
  [0], [0.0], [22.4079], [22.4079], [23.6491],
  [20], [7.2], [9.7749], [29.7749], [17.4670],
  [30], [7.2], [7.4293], [37.4293], [10.5897],
  [40], [7.2], [7.4726], [47.4726], [0.0000],
)
At 40 °C, the limiting case is zero EGR. Saturated fresh air is mixed with fuel at 7.2 °C, so its required preheat rise is #strong[7.47 K], greater than the requested 5 K mixed-stream margin. The heater's temperature rise and the final mixed-stream dew-point margin are different quantities.

The completed run has 16 upper-bound maxima, 52 interior maxima and one lower-bound maximum. All 6,969 verification cases meet the 5 K target at the selected ambient-only rise; the minimum recorded margin is 5.0000000028 K. The smallest incoming-EGR dew-point margin is 21.4283 K. No verification-grid adjustment was required. These values check the numerical model, not physical uncertainty.

#figure([
#box(image("assets/lp_egr_strategy1.png", width: 78.0%))
], caption: figure.caption(
position: bottom, 
[
Strategy results. Top: selected maximum preheat and fixed-EGR comparisons. Middle: heated fresh-air, ambient and fuel temperatures. Bottom: EGR fraction determining the maximum.
]), 
kind: "quarto-float-fig", 
supplement: "Figure", 
)
<fig-strategy>


#pagebreak()
#figure([
#box(image("assets/lp_egr_strategy1_surface.png", width: 100.0%))
], caption: figure.caption(
position: bottom, 
[
Individually required preheat over ambient temperature and EGR fraction. The white curve marks the maximizing EGR. Color shows each point's own minimum rise, not the ambient-only strategy applied everywhere.
]), 
kind: "quarto-float-fig", 
supplement: "Figure", 
)
<fig-surface>


== Application limits
<application-limits>
Pure methane and saturated ambient air are selected screening assumptions. Actual fuel composition, off-stoichiometric operation and conditions outside the stated pressure, EGR and temperature bounds require separate evaluation.

This strategy addresses the #strong[bulk thermodynamic tendency to condense] when initially gaseous streams mix. It does not resolve local mixing gradients, cold walls, icing, fog entering with fresh air, existing liquid in the EGR path, droplet size, transport or impact at the compressor wheel. A positive bulk margin alone cannot establish compressor durability or diagnose the reported erosion.

The 5 K target needs review against sensor error, spatial temperature differences, response time, operating variability and Volvo's requirements. The calculation does not provide a validated startup strategy or demonstrate allowable air-heater surface temperatures, packaging feasibility, intake pressure loss or engine power capability. Heater losses, control allowance and installed capacity remain to be selected.

Use full CSV precision for numerical reproduction: rounded temperatures can lie just below the passing result. Ambient interpolation and extrapolation are not validated for pre-heat controller functions. Volvo's load/EGR map could allow less preheat at particular operating points, subject to confirmed pressure, fuel and EGR temperature conditions. Any such reduction should be recalculated at the applicable operating point.

#pagebreak()
= Preheater Duty --- Preliminary
<preheater-duty-preliminary>
== Fuel-to-Airflow Calculation
<fuel-to-airflow-calculation>
Assume #strong[1,070 kW LHV fuel input per engine] at a stated #strong[414 kW mechanical output], and methane LHV #strong[50.03 MJ/kg = 50,030 kJ/kg]. These supplied values define a preliminary operating point. The corresponding implied shaft efficiency is 38.69%. The fuel mass flow is then:

$ dot(m)_f = frac(1070 med upright(k J\/s), 50030 med upright(k J\/k g)) = 0.02138717 med upright(k g\/s) . $

For each ambient row in the strategy summary CSV, use the row's #strong[actual moist fresh-air/fuel ratio] #NormalTok("afr"); and specific fresh-air heater energy #NormalTok("heat_kj_per_kg_air");:

$ dot(m)_a = A F R thin dot(m)_f\,#h(2em) dot(Q)_(a i r) = dot(m)_a thin q_(h e a t) . $

Here $dot(m)_a$ is kg/s of #strong[moist fresh air only], and $q_(h e a t)$ is kJ/kg of that same stream; their product is thermal kW. EGR and fuel do not pass through this air heater. Do not multiply by total compressor-inlet mass or apply lambda a second time: #NormalTok("afr"); already includes the selected lambda. For this run, #NormalTok("lam = 1.0");, so #NormalTok("afr = afr_st");.

Although the fuel mass flow is fixed in this duty estimate, moist-air AFR changes with original ambient water content. Use each row's value rather than a constant dry-air AFR. The specific heater energy also includes the row's humid-air composition and temperature-dependent enthalpy.

At −28 °C, the CSV gives #NormalTok("afr = 17.243452"); and #NormalTok("heat_kj_per_kg_air = 47.652637");. Therefore:

$ dot(m)_a = 17.243452 times 0.02138717 = 0.36878859 #h(0em) upright(k g\/s)\, $

$ dot(Q)_h = 0.36878859 times 47.652637 = 17.5737 #h(0em) upright(k W) . $

Six engines simultaneously at that condition require approximately #strong[105.44 kW thermal] delivered to fresh air.

#pagebreak()
== Duty Curve and Design Use
<duty-curve-and-design-use>
#table(
  columns: (20%, 20%, 20%, 20%, 20%),
  align: (auto,auto,auto,auto,auto,),
  table.header([Ambient (°C)], [Moist air (kg/s)], [Specific heat input (kJ/kg)], [Per engine (kW)], [Six engines (kW)],),
  table.hline(),
  [-28], [0.36879], [47.653], [17.574], [105.442],
  [-20], [0.36896], [39.998], [14.758], [88.547],
  [0], [0.37030], [22.589], [8.364], [50.187],
  [20], [0.37517], [9.968], [3.740], [22.439],
  [30], [0.38079], [7.673], [2.922], [17.530],
  [40], [0.39064], [7.880], [3.078], [18.469],
)
The six-engine figure assumes all six engines simultaneously operate at this fuel input and ambient condition. It is an enclosure-level sum of delivered sensible heat, not a prediction of installed electrical demand or annual energy use. Fuel heating, block heating, warm-up, heat loss and equipment efficiency are excluded. If operating fuel input differs, airflow and duty must be evaluated using the applicable fuel, lambda and operating conditions.

#figure([
#box(image("assets/preheater_duty.png", width: 100.0%))
], caption: figure.caption(
position: bottom, 
[
Preliminary air-heater duty for the selected strategy. Left axis: one engine; right axis: six engines at the same operating condition.
]), 
kind: "quarto-float-fig", 
supplement: "Figure", 
)
<fig-duty>


The maximum in the evaluated grid is #strong[17.574 kW per engine at −28 °C]\; the minimum is #strong[2.872 kW per engine at 33 °C]. The warm-end rise in duty follows the remaining preheat needed for saturated air mixed with cooler fuel. Review Volvo's EGR-versus-load/flow information before final heater sizing and assess startup duty separately.

#pagebreak()
== Historical Temperature Exposure
<historical-temperature-exposure>
The supplied Open-Meteo hourly record provides background for selecting the balance between recovered heat and electric supplementation. The comparison uses #strong[20 complete annual periods running December 22 through December 21], from December 22, 2006 through December 21, 2026. Each hourly temperature is assigned to one bin; averages include years with zero hours in that bin, and the highest count is selected independently for each bin.

#table(
  columns: (25%, 25%, 25%, 25%),
  align: (auto,auto,auto,auto,),
  table.header([Temperature bin (°C)], [Average hours/year], [Highest hours/year], [Highest-count period],),
  table.hline(),
  [\< -20], [7.10], [70], [2012/13],
  [-20 to \< -10], [151.00], [512], [2012/13],
  [-10 to \< 0], [1,434.90], [1,955], [2009/10],
  [0 to \< 10], [2,523.15], [2,896], [2017/18],
  [10 to \< 20], [2,237.45], [2,580], [2015/16],
  [20 to \< 30], [1,876.45], [2,105], [2021/22],
  [30 to \< 40], [535.95], [791], [2023/24],
  [\>= 40], [0.00], [0], [All periods],
)
#figure([
#box(image("assets/weatherSummary1.png", width: 100.0%))
], caption: figure.caption(
position: bottom, 
[
Annual temperature-bin exposure. Period labels such as 2012/13 mean December 22, 2012 through December 21, 2013. Each bin can have a different highest-count period.
]), 
kind: "quarto-float-fig", 
supplement: "Figure", 
)
<fig-weather>


#strong[98.20% of included hours are at or above −10 °C], with an average of #strong[158.1 hours per year below −10 °C]. The coldest period by this threshold, 2012/13, has #strong[582 hours below −10 °C]. These are weather-exposure hours; they represent operating exposure only if operation is continuous. The bin maxima do not describe a single worst year and should not be summed as annual hours.

The comparison includes 175,320 hours, retaining leap-day hours. The input has no duplicate or missing hourly timestamps and no missing temperature values; its range is −27.1 to 39.1 °C. The final 24 recorded hours, on December 22, 2026, are excluded as an incomplete new annual period. Timestamps are used as exported, without timezone conversion. The weather attachments retain period counts and coverage details. Temperature-bin hours alone do not determine annual electric-heater energy: recovered heat and engine operation also matter.

#pagebreak()
== Proposed Waste-Heat / Electric Heater Arrangement
<proposed-waste-heat-electric-heater-arrangement>
CPS proposes an intake arrangement that preferentially uses heat recovered from around the engine block, with an electric grid heater providing the remaining heat demand. Simple ducting would supply two fresh-air paths to a blend door: a cool ambient-air path and a path warmed by engine-block heat. Both paths are assumed to retain the original ambient water content.

#strong[Flow arrangement:] cool or engine-warmed fresh air → blend door → #strong[18 kW electric grid heater per engine] → heated fresh-air state B → fuel/EGR mixing → compressor inlet. The proposed electric heater is in the fresh-air stream, upstream of fuel and EGR addition.

The conceptual control sequence is to select or blend the available warm air toward the Strategy 1 heated-air target, then modulate electric heat to make up the remaining shortfall. The fresh-air temperature after the electric heater would provide feedback. This uses the same total sensible-air-heating requirement calculated above; splitting the heat between recovered and electric sources does not change that requirement. Detailed control settings are outside this proposal.

#table(
  columns: (25%, 75%),
  align: (auto,auto,),
  table.header([Reference condition], [Per-engine heat delivered to fresh air],),
  table.hline(),
  [−10 °C ambient], [#strong[11.40 kW]\; required heated-air temperature #strong[20.69 °C]. This is a preliminary recovery-capacity objective.],
  [−28 °C ambient], [#strong[17.57 kW] total requirement. If recovery still delivers 11.40 kW, approximately #strong[6.17 kW] remains for electric supplementation.],
  [No recovered heat], [The electric heater could supply the full demand if its delivered heat and available electrical supply are sufficient.],
)
The historical exposure supports investigating recovery of approximately 11--12 kW per engine: 98.20% of recorded hours are at least −10 °C, and the modeled duty over that warmer range is no greater than 11.40 kW at the specified operating point. #strong[This is a recovery objective, not demonstrated block-convection capacity.] CPS needs to confirm heat delivered to the intake air across load, enclosure airflow and ambient conditions. Reducing generator-supplied heater electricity would preserve more output for the external load; no annual energy-saving estimate is claimed here.

The proposed #strong[18 kW electrical rating is preliminary]. It is only about 0.43 kW above the calculated 17.57 kW peak thermal requirement before losses and allowances. Delivered heat, voltage tolerance, duct/element losses, intake restriction and control allowance must therefore be checked before final selection. Six heaters at their full proposed rating would draw 108 kW in total.

The heater may also assist startup and warm-up, subject to Volvo confirming when the engine can support the load and CPS confirming generator electrical capability. Availability before generator output is established is not assumed. This report requests that confirmation without developing a startup sequence or claiming that the steady 83 °C EGR case establishes startup heating demand.

#pagebreak()
= Modeling Details
<modeling-details>
An overivew of the modeling approach employed is presented below.

== Basis, Humidity and Combustion
<basis-humidity-and-combustion>
Stoichiometry is on the basis of one mole of fresh fuel. Subscripts $a\,f\,e\,m$ identify moist fresh air, fresh fuel, EGR and mixed inlet. $X$ is mole fraction, $n$ is mol per mol fresh fuel, $M$ is molar mass in g/mol, and stream mass $m$ is g per mol fresh fuel. Temperatures in equations use compatible absolute units where required; reported temperatures are °C and rises/margins are K. All pressures are absolute.

At original ambient temperature,

$ p_w = R H thin p_(s a t\,w)\(T_(a m b)\)\,#h(2em) X_(a\,H_2 O) = p_w / P_(a m b)\,#h(2em) X_(a\,i) =\(1 - X_(a\,H_2 O)\)X_(d r y\,i) . $

The dry-air mole fractions are N₂ 0.7809, O₂ 0.2095, Ar 0.0093 and CO₂ 0.0003. Sensible preheat sets $T_a = T_(a m b) + Delta T$ while preserving every air mole fraction. It does #strong[not] reset the heated air to 100% RH.

Below freezing, 100% RH on a water basis means saturation relative to supercooled liquid water; it can exceed saturation relative to ice. This is a water-dew-point study, not an ice-deposition model. The selected basis is consistent with the supplied historical-weather RH interpretation. The calculation uses the Murphy--Koop supercooled-water correlation below the water triple point and REFPROP saturation properties above it. The mixed-stream dew point uses the same liquid/supercooled-water reference. #link("https://doi.org/10.1256/qj.04.94")[Water-vapor-pressure reference].

For fuel atom totals $C\,H\,O$ per mole of fresh fuel, the stoichiometric oxygen requirement and air supply are

$ s = C + H\/4 - O\/2\,#h(2em) n_(a\,s t) = s\/X_(a\,O_2)\,#h(2em) n_a = lambda n_(a\,s t)\,#h(2em) A F R = frac(n_a M_a, M_f) . $

At lambda 1, methane supplies $C = 1\,H = 4\,O = 0$ and consumes 2 mol O₂. Fresh-fuel products are 1 mol CO₂ and 2 mol H₂O, plus the CO₂, water, nitrogen and argon entering with fresh air. The combustion balance uses explicit elemental conservation, not chemical-equilibrium or emissions kinetics; trace emissions are outside scope.

For steady recirculation without water removal or species conversion in the loop, recirculated products cancel from the overall balance. Their normalized wet composition therefore equals the normalized fresh-fuel exhaust products. This supplies $X_e$. It does not mean that total engine exhaust flow is independent of EGR.

== Mass Convention and Initial Dew Point
<mass-convention-and-initial-dew-point>
The model's EGR fraction is

$ r = frac(m_e, m_a + m_f + m_e)\,#h(2em) m_a = n_a M_a\,quad m_f = M_f\,quad m_e =\(m_a + m_f\)frac(r, 1 - r)\,quad n_e = m_e / M_e . $

If an engine signal instead reports $q = m_e\/\(m_a + m_e\)$ with fuel excluded, the same physical flow has $r = q\/\[1 +\(1 - q\)\/A F R\]$. Other denominator definitions require their own conversion; confirm the ECU convention first.

The initial combined gas amounts and water dew point are

$ n_(m\,i) = n_a X_(a\,i) + X_(f\,i) + n_e X_(e\,i)\,#h(2em) N = sum_i n_(m\,i)\,quad W = n_(m\,H_2 O)\, $ $ p_(w\,m) = P_m W / N\,#h(2em) p_(s a t\,w)\(T_d\)= p_(w\,m) . $

This #strong[initial dew point] is the saturation temperature corresponding to all incoming water still being vapor. At fixed pressure, fuel and EGR ratios, air preheat leaves it unchanged. The separate incoming-EGR check requires $T_e$ to be at or above the dew point corresponding to $P_e X_(e\,H_2 O)$, allowing only a $10^(- 6)$ K numerical tolerance.

#pagebreak()
== Enthalpy Balance, Margin and Phase Interpretation
<enthalpy-balance-margin-and-phase-interpretation>
REFPROP supplies ideal-gas species molar enthalpies $h_i^0\(T\)$, in J/mol. Each species' value at −60 °C is subtracted and a 2 K table from −60 to 220 °C is linearly interpolated. Species are conserved through mixing, so these reference offsets cancel. The all-vapor temperature $T_v$ solves

$ H_j\(T\)= sum_i n_(j\,i) thin\[h_i^0\(T\)- h_i^0\(T_(r e f)\)\]\,#h(2em) H_m\(T_v\)= H_a\(T_a\)+ H_f\(T_f\)+ H_e\(T_e\). $

This is ideal-gas sensible mixing, without heat loss, shaft work or a chemical reaction in the mixer. The property interface's ideal-gas enthalpy and SI-unit conventions are documented in the #link("https://refprop-docs.readthedocs.io/en/latest/DLL/legacy.html#f/_/THERM0dll")[REFPROP legacy API] and #link("https://refprop-docs.readthedocs.io/en/latest/DLL/high_level.html")[high-level API].

The screening margin and specific air-heater duty are

$ Delta T_(m a r g i n) = T_v - T_d\,#h(2em) q_(h e a t) = frac(H_a\(T_(a m b) + Delta T\)- H_a\(T_(a m b)\), m_a) . $

With enthalpy in J and air mass in g, $q_(h e a t)$ is numerically kJ/kg. A negative margin indicates that the hypothetical all-vapor mixture lies below its initial dew point. Condensation would then release latent heat and reduce vapor water content, changing the actual inlet temperature and final vapor dew point. It would be incorrect to interpret $T_v$ as the phase-corrected temperature.

The broader mixer code (python code) can estimate liquid using a saturation water balance,

$ L\(T\)= max (0 \, W - \( N - W \) frac(p_(s a t\,w)\(T\), P_m - p_(s a t\,w)\(T\)))\, $

for $p_(s a t\,w) < P_m$, coupled to $H_m\(T\)- L\(T\)ell\(T\)= H_(i n)$, where $ell$ is the molar latent heat. That approximate liquid correction is #strong[disabled in Strategy 1]. Its target is a positive all-vapor margin, so passing cases remain vapor. A negative-margin screening row has no calculated phase-corrected temperature or liquid quantity; a missing value is not zero condensation. Incoming liquid and cold unresolved phases require separate treatment.

== Numerical Strategy and Checks
<numerical-strategy-and-checks>
For ambient temperature $T_(a m b)$ and EGR fraction $r$, solve

$ f\(T_(a m b)\,r\)= min_(Delta T gt.eq 0) { Delta T : T_v - T_d gt.eq 5 med upright(K) }\,#h(2em) Delta T_(s t r a t e g y)\(T_(a m b)\)= max_(0 lt.eq r lt.eq 0.25) f\(T_(a m b)\,r\). $

The inner solve checks zero rise, brackets a passing rise and bisects to a rise interval no wider than $10^(- 7)$ K, retaining the passing endpoint. The outer search evaluates 10% EGR, a 26-point scan, both bounds and positive-to-negative derivative crossings. Finite differences use an EGR step of 0.001; stationary brackets are reduced to $10^(- 6)$ in EGR mass fraction. This tolerance is a position tolerance, not a claim that a derivative is zero to $10^(- 6)$.

A separate 101-point EGR grid, spaced by 0.0025 fraction, checks each ambient result. A grid requirement more than $5 times 10^(- 5)$ K above the optimized rise is treated as an error; a smaller positive difference is retained explicitly as an adjustment. The selected rise is also checked against the target at every grid point. Grid sampling is numerical verification of this smooth model, not a proof against arbitrarily narrow unsampled peaks or physical uncertainty.

The recorded calculation used REFPROP 10.0. The associated 43-test suite covers stoichiometric closure, mass-fraction conventions, humidity preservation, temperature/phase checks, strategy solving and the fuel-temperature rule. The REFPROP water saturation check at 25 °C returned 3,169.929 Pa. These checks support calculation consistency; they do not constitute engine calibration or validation of compressor protection.

#pagebreak()
= Example Stoichiometric Results
<example-stoichiometric-results>
These examples allow independent review of the mixtures used in the water-dew-point calculation. Both use #strong[25 °C original air, 100% RH on a water basis, 84.27 kPa absolute, lambda 1.0 and one mole of pure CH₄ fresh fuel]. Fuel enters at 7.2 °C and EGR at 83 °C. No fresh-air preheat is applied in these examples, so they are composition checks, not passing Strategy 1 setpoints.

The fresh-air composition is:

#table(
  columns: 2,
  align: (auto,auto,),
  table.header([Moist-air species], [Mole %],),
  table.hline(),
  [O₂], [20.161938],
  [N₂], [75.152540],
  [Ar], [0.895017],
  [CO₂], [0.028872],
  [H₂O], [3.761634],
)
The resulting moist-air AFR is #strong[17.654654 kg/kg]. "Wet exhaust" means undiluted combustion exhaust including water vapor. "Net exhaust" in the tables is the amount attributable to fresh air and fresh fuel on the one-mole-fuel basis. #strong[Gross engine exhaust] adds the recirculated quantity of each species:

$ n_(g r o s s\,i) = n_(n e t\,i) + n_e X_(e\,i) . $

Net and gross exhaust have the same normalized wet composition under the steady, no-water-removal assumption. The tables present net exhaust molar amounts and wet exhaust mole percentages; the attachment also contains gross exhaust amounts. EGR is the same wet exhaust composition in both cases.

== Zero EGR
<zero-egr>
Fresh air: #strong[9.919682 mol], fresh fuel: #strong[1 mol CH₄], recirculated exhaust: #strong[0.000000 mol], all per mole of fresh fuel. Masses are 283.230079 g air, 16.042800 g fuel and 0.000000 g EGR; total 299.272879 g.

#table(
  columns: (16.67%, 16.67%, 16.67%, 16.67%, 16.67%, 16.67%),
  align: (auto,auto,auto,auto,auto,auto,),
  table.header([Species], [EGR (mol)], [Inlet (mol)], [Inlet (mol %)], [Net exhaust (mol)], [Wet exhaust (mol %)],),
  table.hline(),
  [CH₄], [0.000000], [1.000000], [9.15778], [0.000000], [0.00000],
  [O₂], [0.000000], [2.000000], [18.31555], [0.000000], [0.00000],
  [N₂], [0.000000], [7.454893], [68.27024], [7.454893], [68.27024],
  [Ar], [0.000000], [0.088783], [0.81305], [0.088783], [0.81305],
  [CO₂], [0.000000], [0.002864], [0.02623], [1.002864], [9.18400],
  [H₂O], [0.000000], [0.373142], [3.41715], [2.373142], [21.73270],
  [#strong[Total]], [0.000000], [10.919682], [100.00000], [10.919682], [100.00000],
)
Initial inlet water mole fraction: #strong[0.03417152]\; initial water dew point: #strong[23.3987 °C]. At zero preheat, the all-vapor mixed temperature is #strong[23.0676 °C] and the margin is #strong[\-0.3311 K].

#pagebreak()
== 20% EGR by Total Inlet Mass
<egr-by-total-inlet-mass>
Fresh air: #strong[9.919682 mol], fresh fuel: #strong[1 mol CH₄], recirculated exhaust: #strong[2.729921 mol], all per mole of fresh fuel. Masses are 283.230079 g air, 16.042800 g fuel and 74.818220 g EGR; total 374.091099 g.

#table(
  columns: (16.67%, 16.67%, 16.67%, 16.67%, 16.67%, 16.67%),
  align: (auto,auto,auto,auto,auto,auto,),
  table.header([Species], [EGR (mol)], [Inlet (mol)], [Inlet (mol %)], [Net exhaust (mol)], [Wet exhaust (mol %)],),
  table.hline(),
  [CH₄], [0.000000], [1.000000], [7.32622], [0.000000], [0.00000],
  [O₂], [0.000000], [2.000000], [14.65244], [0.000000], [0.00000],
  [N₂], [1.863724], [9.318616], [68.27024], [7.454893], [68.27024],
  [Ar], [0.022196], [0.110979], [0.81305], [0.088783], [0.81305],
  [CO₂], [0.250716], [0.253580], [1.85778], [1.002864], [9.18400],
  [H₂O], [0.593286], [0.966428], [7.08026], [2.373142], [21.73270],
  [#strong[Total]], [2.729921], [13.649603], [100.00000], [10.919682], [100.00000],
)
Initial inlet water mole fraction: #strong[0.07080264]\; initial water dew point: #strong[36.0570 °C]. At zero preheat, the all-vapor mixed temperature is #strong[35.3970 °C] and the margin is #strong[\-0.6600 K].

All molar amounts in both tables are mol per mol of #strong[fresh] fuel; percentages are mole percentages. Rounding may affect displayed totals. At 20% EGR, the gross engine-exhaust total is approximately #strong[13.649603 mol/mol fresh fuel], versus #strong[10.919682 mol/mol fresh fuel] net exhaust. This distinction preserves the recirculated mass while retaining the same wet exhaust composition.

Both zero-preheat examples have a slightly negative all-vapor margin. Their tabulated inlet mixtures are the #strong[initial, all-vapor bookkeeping composition before condensation]. A phase-corrected temperature and liquid amount are not calculated here. These examples illustrate why even initially gaseous incoming streams need a mixing calculation and why a passing preheat setpoint must be calculated separately.

#pagebreak()
= Deliverable Attachments
<deliverable-attachments>
The following files are supplied separately in the #NormalTok("attachments"); directory and should accompany this PDF. The two strategy CSVs retain the calculation's full stored precision. The duty and composition CSVs are additional calculations for this report.

#table(
  columns: (48%, 10%, 42%),
  align: (auto,right,auto,),
  table.header([File], [Records], [Contents],),
  table.hline(),
  [#NormalTok("lp_egr_strategy1.csv");], [69], [Ambient-only strategy, limiting EGR case, comparisons, assumptions and solver diagnostics.],
  [#NormalTok("lp_egr_strategy1_surface.csv");], [6,969], [Individual minimum preheat at each ambient/EGR verification point and margin when the selected strategy is applied.],
  [#NormalTok("preheater_duty.csv");], [69], [Fuel flow, moist-air flow and sensible air-heater duty at the stated 1,070 kW fuel input.],
  [#NormalTok("stoichiometric_examples.csv");], [12], [Six species for each of the zero- and 20%-EGR examples, with inlet, net exhaust and gross exhaust molar amounts.],
  [#NormalTok("weatherSummary1.csv");], [8], [Temperature-bin averages, highest annual counts and tied highest-count periods.],
  [#NormalTok("weatherSummary1_annual.csv");], [21], [Counts for 20 complete annual periods and the final excluded partial period.],
  [#NormalTok("weatherSummary1_coverage.json");], [1 audit], [Source metadata/checksum, timestamps, coverage checks and excluded-period details.],
  [#NormalTok("SHA256SUMS.txt");], [7 entries], [SHA-256 checksums for the six CSVs and weather coverage JSON.],
)
The figures are embedded in the PDF. The field reference that follows describes every CSV column. Temperature differences retain the source column suffix #NormalTok("_c"); but have units K; absolute temperatures are °C. Mass fractions and mole fractions use the 0--1 scale unless a column explicitly states percent.

#pagebreak()
= CSV Field Reference
<csv-field-reference>
#set text(size: 8.5pt)
#set par(leading: 0.55em)
== Strategy Fields Shared by Both Files
<strategy-fields-shared-by-both-files>
In the summary CSV, mixer properties describe the #strong[limiting EGR case at the selected strategy rise]. In the surface CSV, they describe each point at #strong[its own minimum rise]. The separate #NormalTok("margin_at_strategy_c"); field describes applying the ambient-only strategy to that point.

#table(
  columns: (38%, 12%, 50%),
  align: (auto,auto,auto,),
  table.header([Parameters common to both CSVs], [Units], [Description],),
  table.hline(),
  [#NormalTok("ambient_c");], [°C], [Original air temperature, before preheat.],
  [#NormalTok("fuel_c");], [°C], [Fuel temperature at mixing: #NormalTok("min(max(ambient_c, 0), 7.2)");, fixed throughout each ambient point's EGR/preheat search.],
  [#NormalTok("preheat_c");], [K], [Passing preheat rise for the row's EGR case; equals #NormalTok("required_preheat_c"); in the summary.],
  [#NormalTok("air_c");], [°C], [Heated fresh-air temperature: ambient + row's preheat rise.],
  [#NormalTok("vapor_only_c");], [°C], [Mixed temperature from the all-vapor enthalpy balance.],
  [#NormalTok("dew_point_c");], [°C], [Initial combined-mixture water dew point at inlet pressure.],
  [#NormalTok("margin_c");], [K], [#NormalTok("vapor_only_c"); minus #NormalTok("dew_point_c");.],
  [#NormalTok("inlet_c");, #NormalTok("condensate_g_per_kg");, #NormalTok("status");], [°C; g/kg; text], [Standard mixer outputs. Passing strategy cases are vapor, so inlet equals all-vapor temperature and liquid is zero. Negative-margin screening would leave inlet/liquid blank.],
  [#NormalTok("egr_margin_c");], [K], [Incoming EGR temperature minus its own dew point; blank at zero EGR.],
  [#NormalTok("air_water_x");, #NormalTok("mix_water_x");], [Mole fraction], [Water fractions in original fresh air and initial combined mixture.],
  [#NormalTok("inlet_pa");], [Pa absolute], [Compressor-inlet mixing pressure.],
  [#NormalTok("heat_kj_per_kg_air");], [kJ/kg], [Heater energy per kg moist fresh air at the row's rise. Multiply by moist fresh-air kg/s for thermal kW.],
  [#NormalTok("mass_air_g");, #NormalTok("mass_fuel_g");, #NormalTok("mass_egr_g");, #NormalTok("mass_total_g");], [g/mol fresh fuel], [Stream masses and their total on the one-mole fresh-fuel basis.],
  [#NormalTok("egr_fraction_actual");], [Mass fraction], [Returned EGR mass divided by total inlet mass.],
  [#NormalTok("afr");, #NormalTok("afr_st");], [kg/kg], [Actual and stoichiometric moist fresh-air/fuel ratios; EGR excluded.],
  [#NormalTok("lam");], [Dimensionless], [Lambda = actual AFR / stoichiometric AFR.],
  [#NormalTok("mw_air");, #NormalTok("mw_fuel");, #NormalTok("mw_exhaust");], [g/mol], [Stream molar masses; numerically equal to kg/kmol.],
)
#pagebreak()
== Additional strategy-summary fields
<additional-strategy-summary-fields>
#table(
  columns: (38%, 12%, 50%),
  align: (auto,auto,auto,),
  table.header([Summary-only parameters], [Units], [Description],),
  table.hline(),
  [#NormalTok("required_preheat_c");], [K], [Selected ambient-only rise covering the searched EGR range.],
  [#NormalTok("worst_egr_fraction");, #NormalTok("worst_egr_percent");], [Fraction; %], [EGR setting that determines the selected rise.],
  [#NormalTok("maximum_location");], [Text], [#NormalTok("lower_bound");, #NormalTok("upper_bound");, #NormalTok("interior");, or #NormalTok("verification_grid_adjustment");.],
  [#NormalTok("preheat_at_egr0_c");, #NormalTok("preheat_at_egr10_c");, #NormalTok("preheat_at_egr25_c");], [K], [Individually required rises at fixed 0%, 10%, 25% EGR.],
  [#NormalTok("optimizer_egr_fraction");, #NormalTok("optimizer_preheat_c");], [Fraction; K], [Search result before any small verification-grid adjustment.],
  [#NormalTok("derivative_k_per_egr_fraction");, #NormalTok("stationary_brackets");], [K/fraction; count], [Estimated slope at optimizer result and number of positive-to-negative derivative brackets searched. Boundary slopes need not be zero.],
  [#NormalTok("grid_minus_optimizer_preheat_c");], [K], [Largest verification-grid requirement minus optimizer requirement.],
  [#NormalTok("verification_min_margin_c");, #NormalTok("verification_min_margin_egr");], [K; fraction], [Least margin when the strategy is applied across the grid, and the EGR setting where it occurs.],
  [#NormalTok("target_margin_c");], [K], [Requested bulk margin, 5 K.],
  [#NormalTok("egr_fraction_tolerance");, #NormalTok("derivative_step_fraction");, #NormalTok("verification_egr_step");], [Fraction], [Search interval tolerance, derivative step and verification spacing: 1e-6, 0.001, 0.0025.],
  [#NormalTok("preheat_tolerance_c");, #NormalTok("verification_tolerance_c");], [K], [Inner rise tolerance (1e-7) and allowed grid/search discrepancy (5e-5).],
  [#NormalTok("max_preheat_c");], [K], [Optional equipment rise limit; blank means none supplied.],
  [#NormalTok("fuel_name");, #NormalTok("fuel_mole_fractions");], [Text; JSON], [Fuel identity and composition by mole.],
  [#NormalTok("rh");, #NormalTok("rh_basis");], [Fraction; text], [Ambient RH = 1.0 and reference = #NormalTok("water");.],
  [#NormalTok("egr_c");], [°C], [Specified incoming EGR temperature.],
  [#NormalTok("pressure_pa");, #NormalTok("egr_pa");], [Pa absolute], [Ambient and EGR pressures.],
  [#NormalTok("phase_correct");, #NormalTok("refprop_version");], [Boolean; text], [Liquid-correction setting (#NormalTok("False");) and property-library version.],
)
== Additional strategy-surface fields
<additional-strategy-surface-fields>
#table(
  columns: (38%, 12%, 50%),
  align: (auto,auto,auto,),
  table.header([Surface-only parameters], [Units], [Description],),
  table.hline(),
  [#NormalTok("egr_fraction");], [Mass fraction], [Requested EGR setting for this grid row.],
  [#NormalTok("strategy_preheat_c");], [K], [Ambient-only rise selected across EGR; constant across one ambient slice.],
  [#NormalTok("margin_at_strategy_c");], [K], [This EGR case's achieved margin using that strategy rise.],
)
#pagebreak()
== Preliminary heater-duty fields
<preliminary-heater-duty-fields>
#table(
  columns: (38%, 12%, 50%),
  align: (auto,auto,auto,),
  table.header([Column], [Units], [Meaning],),
  table.hline(),
  [#NormalTok("ambient_c");, #NormalTok("fuel_c");], [°C], [Original ambient and corresponding entering fuel temperature.],
  [#NormalTok("required_preheat_c");, #NormalTok("air_c");], [K; °C], [Selected ambient-only rise and heated fresh-air temperature.],
  [#NormalTok("worst_egr_fraction");], [Mass fraction], [Limiting EGR / total inlet mass from the strategy summary.],
  [#NormalTok("fuel_input_lhv_kw");], [kW], [Assumed fuel LHV energy input per engine: 1,070.],
  [#NormalTok("methane_lhv_kj_per_kg");], [kJ/kg], [Assumed methane LHV: 50,030.],
  [#NormalTok("shaft_power_kw");], [kW mechanical], [Stated associated shaft output: 414. Not an independently established site rating.],
  [#NormalTok("engine_count");], [Count], [Six engines used for the enclosure-level sum.],
  [#NormalTok("fuel_flow_kg_s");], [kg/s], [Fuel input divided by methane LHV.],
  [#NormalTok("afr");], [kg/kg], [Actual moist fresh-air/fuel ratio from the summary row; already includes lambda.],
  [#NormalTok("fresh_air_flow_kg_s");], [kg/s], [#NormalTok("afr"); times fuel mass flow; excludes EGR.],
  [#NormalTok("heat_kj_per_kg_air");], [kJ/kg], [Specific sensible heat delivered to moist fresh air at the selected rise.],
  [#NormalTok("heater_duty_kw_per_engine");], [kW thermal], [Fresh-air mass flow times specific heater energy.],
  [#NormalTok("heater_duty_kw_six_engines");], [kW thermal], [Six times the per-engine result at the same condition.],
)
== Stoichiometric-example fields
<stoichiometric-example-fields>
#table(
  columns: (38%, 12%, 50%),
  align: (auto,auto,auto,),
  table.header([Column], [Units], [Meaning],),
  table.hline(),
  [#NormalTok("egr_fraction");], [Mass fraction], [Requested EGR / total moist air + fuel + EGR mass: 0 or 0.20.],
  [#NormalTok("ambient_c");, #NormalTok("rh");, #NormalTok("pressure_pa");], [°C; fraction; Pa absolute], [Original air conditions: 25 °C, RH 1.0 on a water basis, 84,270 Pa. The same pressure is used for EGR and mixing.],
  [#NormalTok("lam");, #NormalTok("fuel_c");, #NormalTok("egr_c");], [Dimensionless; °C; °C], [Lambda 1.0, fuel 7.2 °C and EGR 83 °C. Air preheat is zero.],
  [#NormalTok("species");], [Formula], [Species identified by the row; six species per case.],
  [#NormalTok("fresh_fuel_mol");], [mol/mol fresh fuel], [Amount of that species in fresh fuel; CH₄ equals one, other entries zero.],
  [#NormalTok("fresh_air_mol");], [mol/mol fresh fuel], [Amount of that species in incoming moist fresh air.],
  [#NormalTok("egr_mol");], [mol/mol fresh fuel], [Amount of that species recirculated into the mixer.],
  [#NormalTok("inlet_mol");], [mol/mol fresh fuel], [Sum of that species in fresh fuel, fresh air and EGR, before condensation.],
  [#NormalTok("inlet_mole_percent");], [mol %], [That inlet species amount divided by total initial inlet moles, times 100.],
  [#NormalTok("net_exhaust_mol");], [mol/mol fresh fuel], [Species amount in products attributable to fresh air and fresh fuel.],
  [#NormalTok("wet_exhaust_mole_percent");], [mol %], [Normalized undiluted wet exhaust composition, also the EGR composition.],
  [#NormalTok("gross_engine_exhaust_mol");], [mol/mol fresh fuel], [Net exhaust species amount plus its recirculated amount.],
)
#pagebreak()
== Weather-Summary Fields
<weather-summary-fields>
#NormalTok("weatherSummary1.csv"); describes counts over complete December 22--December 21 periods. Temperature-bin boundaries are lower-inclusive and upper-exclusive. No normalization to an 8,760-hour year is applied.

#table(
  columns: (38%, 12%, 50%),
  align: (auto,auto,auto,),
  table.header([Column], [Units], [Meaning],),
  table.hline(),
  [#NormalTok("temperature_bin_c");], [°C interval], [Human-readable temperature-bin label.],
  [#NormalTok("lower_bound_c");, #NormalTok("upper_bound_exclusive_c");], [°C], [Inclusive lower and exclusive upper boundaries; blank means unbounded.],
  [#NormalTok("complete_years");], [Count], [Number of complete annual periods used for both statistics: 20.],
  [#NormalTok("average_yearly_hours");], [h/year], [Arithmetic mean of bin hours, including zero-count years.],
  [#NormalTok("worst_year_hours");], [h/year], [Highest count in this bin among complete periods.],
  [#NormalTok("worst_year_periods");], [Period labels], [All tied highest-count periods, separated by semicolons.],
  [#NormalTok("total_hours_in_complete_years");], [h], [Sum of this bin's hours across the 20 included periods.],
)
== Annual Weather-Count Fields
<annual-weather-count-fields>
#NormalTok("weatherSummary1_annual.csv"); retains all represented periods. Only rows with #NormalTok("included_in_statistics = True"); enter the plotted statistics. An excluded period's recorded hours are retained, not counted as zero exposure.

#table(
  columns: (38%, 12%, 50%),
  align: (auto,auto,auto,),
  table.header([Column], [Units], [Meaning],),
  table.hline(),
  [#NormalTok("period");], [Text], [Annual start/end-year label; e.g.~2012/13.],
  [#NormalTok("period_start");, #NormalTok("period_end_exclusive");], [Timestamp], [December 22 at 00:00 in consecutive years; timestamps as exported.],
  [#NormalTok("expected_hours");], [h], [Full annual duration: 8,760 or 8,784 hours.],
  [#NormalTok("observed_hours");], [h], [Number of valid recorded hourly temperatures in the period.],
  [#NormalTok("missing_hours");], [h], [Expected minus observed; includes hours beyond the supplied file in a partial boundary period.],
  [#NormalTok("included_in_statistics");], [Boolean], [True only for complete annual periods.],
  [#NormalTok("hours_below_minus20");], [h], [Temperature below −20 °C.],
  [#NormalTok("hours_minus20_to_minus10");], [h], [−20 ≤ temperature \< −10 °C.],
  [#NormalTok("hours_minus10_to_0");], [h], [−10 ≤ temperature \< 0 °C.],
  [#NormalTok("hours_0_to_10");], [h], [0 ≤ temperature \< 10 °C.],
  [#NormalTok("hours_10_to_20");], [h], [10 ≤ temperature \< 20 °C.],
  [#NormalTok("hours_20_to_30");], [h], [20 ≤ temperature \< 30 °C.],
  [#NormalTok("hours_30_to_40");], [h], [30 ≤ temperature \< 40 °C.],
  [#NormalTok("hours_40_or_above");], [h], [Temperature at or above 40 °C.],
)
The coverage JSON records source identity and metadata, first/last timestamps, record count, duplicates, invalid temperatures, gaps within the observed span, leap-day hours, extrema, included/excluded hours and excluded-period rows. It distinguishes internal gaps from incomplete boundary periods. It is a temperature-coverage audit; RH, pressure, the original API request and provider/model provenance are outside that audit.
