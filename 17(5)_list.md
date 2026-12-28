# Section 17(5): built-in list

The HSN/SAC codes the tool asks about under **ITC Not Available u/s 17(5)**. It's built into the tool and isn't shown to the client. The client box shows only the HSNs found in that client's claims, with their answers.

Where it fits: [tool_order.md](tool_order.md), step 7 of the tool's work. Column rules: [inward.md](inward.md).

Law: CGST Act s.17(5), as amended up to Finance Act 2025. Clause (d) now reads "plant and machinery", retrospective from 01-07-2017 (reverses *Safari Retreats*).

## How it's used

Checked on each **row's** final HSN, whether it came from the register, the master or the client:

1. HSN is in the client's own 17(5) list → use the saved answer.
2. If not, HSN is on the list below → ask the client: **No, Yes or Partially**.
3. If not on either → **No**.

**Matching an HSN**
- It matches if the HSN starts with a code below (87032291 → 8703), or a code below starts with the HSN (9971 → 997134).
- If the HSN starts with more than one code, the longest one is used.
- If the HSN is short and several codes start with it, the tool asks and shows all of them. For example, 9971 matches 997132, 997133, 997134 and 997135.

**The answer**
- Asked once per HSN for each client. After the recheck, it's saved in the client's 17(5) list and used in later claims.
- Any single row can be changed, as the same item may be used differently. That doesn't change the saved answer.
- For Partially, only the answer is saved. The amount is typed on each row.
- If the HSN changes, the check runs again.

**The Usually column** is only a hint shown with the question. Nothing is filled from it. **Yes** = usually blocked. **Ask** = depends on the use.

## Matched by HSN / SAC

| Prefix | Item | Clause | Usually | ITC allowed when |
|---|---|---|---|---|
| 8703 | Motor cars and other vehicles for persons | (a) | Yes | Car dealer reselling; taxi / passenger transport; driving school |
| 8702 | Buses and vans (10+ persons) | (a) | Ask | Blocked only if 13 seats or fewer (with driver). Same exceptions as cars |
| 8711 | Motorcycles and scooters | (a) | Yes | Dealer reselling; passenger transport; driving school |
| 8802 | Aircraft | (aa) | Yes | Reselling; passenger or goods transport; flying training |
| 8801 | Balloons, gliders and other non-powered aircraft | (aa) | Ask | Same as aircraft |
| 8806 | Drones (unmanned aircraft) | (aa) | Ask | Same as aircraft |
| 8901 | Passenger and cargo ships, ferries, barges | (aa) | Ask | Reselling; passenger or goods transport; navigation training |
| 8902 | Fishing vessels and factory ships | (aa) | Ask | Reselling; passenger or goods transport; navigation training |
| 8904 | Tugs and pusher craft | (aa) | Ask | Reselling; passenger or goods transport; navigation training |
| 8903 | Yachts and pleasure boats | (aa) | Yes | Reselling; passenger transport; navigation training |
| 997134 | Motor vehicle insurance | (ab) | Ask | Blocked only for the vehicles in (a) / (aa). Goods vehicles: allowed |
| 997135 | Marine, aviation and transport insurance | (ab) | Ask | Blocked only for insuring a vessel or aircraft in (aa). Goods in transit (marine cargo): allowed |
| 998714 | Repair and maintenance of vehicles | (ab) | Ask | Blocked only for the vehicles in (a) / (aa). Trucks, forklifts: allowed |
| 99633 | Food and beverage services (restaurant, canteen, catering) | (b)(i) | Yes | Same-category outward supply; or required by law (e.g. Factories Act canteen) |
| 0902 | Tea | (b)(i) | Ask | Blocked if served to staff or guests |
| 0901 | Coffee | (b)(i) | Ask | Blocked if served to staff or guests |
| 2101 | Instant coffee and tea, premixes | (b)(i) | Ask | Blocked if served to staff or guests |
| 1905 | Biscuits, bread and bakery items | (b)(i) | Ask | Blocked if served to staff or guests |
| 2201 | Drinking water | (b)(i) | Ask | Blocked if for staff or guests |
| 2202 | Soft drinks and other beverages | (b)(i) | Ask | Blocked if for staff or guests |
| 2009 | Fruit and vegetable juices | (b)(i) | Ask | Blocked if served to staff or guests |
| 2106 | Snacks and other food preparations | (b)(i) | Ask | Blocked if served to staff or guests |
| 1704 | Sweets and sugar confectionery | (b)(i) | Ask | Blocked if served to staff or guests, or given as gifts (h) |
| 1806 | Chocolates | (b)(i) | Ask | Blocked if served to staff or guests, or given as gifts (h) |
| 999721 | Hairdressing and barber services | (b)(i) | Yes | Same-category outward supply |
| 999722 | Cosmetic treatment, cosmetic and plastic surgery | (b)(i) | Yes | Same-category outward supply |
| 999729 | Other beauty treatment | (b)(i) | Yes | Same-category outward supply |
| 99931 | Human health services (hospital, doctor, lab, ambulance) | (b)(i) | Yes | Same-category outward supply; or required by law |
| 999321 | Residential health care, other than by hospitals | (b)(i) | Yes | Same-category outward supply; or required by law |
| 997132 | Life insurance | (b)(i) | Yes | Same-category outward supply; or required by law |
| 997133 | Accident and health insurance | (b)(i) | Ask | Allowed if required by law (e.g. ESI-type obligations) |
| 996601 | Renting vehicles with driver | (b)(i) | Ask | Blocked only for vehicles in (a) / (aa). Same-category outward supply; required by law |
| 996602 | Renting vessels with operator | (b)(i) | Ask | Blocked only for vessels and aircraft in (aa). Same-category outward supply; required by law |
| 996603 | Renting aircraft with operator | (b)(i) | Ask | Blocked only for vessels and aircraft in (aa). Same-category outward supply; required by law |
| 997311 | Leasing or renting vehicles and other transport equipment without driver | (b)(i) | Ask | Blocked only for vehicles, vessels and aircraft in (a) / (aa). Goods vehicles, containers: allowed. Same-category outward supply; required by law |
| 999723 | Health club and fitness centre | (b)(ii) | Yes | Required by law |
| 99959 | Clubs and other membership bodies | (b)(ii) | Ask | Blocked only for club, health or fitness membership; allowed if required by law |
| 9964 | Passenger transport (air, rail, road) | (b)(iii) | Ask | Blocked for employee leave / home travel, and for hired cabs or vans up to 13 seats. Business travel tickets: allowed. Required by law: allowed |
| 99855 | Tour operator and travel booking | (b)(iii) | Ask | Blocked only for employee leave / home travel. Business travel: allowed. Required by law: allowed |
| 9954 | Construction services (works contract) | (c) | Ask | Allowed for plant and machinery; or if the client resells works contracts |
| 99832 | Architectural and building design services | (d) | Ask | Allowed for plant and machinery |
| 998332 | Engineering services for building projects | (d) | Ask | Allowed for plant and machinery |
| 998339 | Project management for construction projects | (d) | Ask | Allowed for plant and machinery |
| 2523 | Cement | (d) | Ask | Blocked if used for buildings; allowed for machine foundations |
| 38245010 | Ready-mix concrete | (d) | Ask | Blocked if used for buildings; allowed for machine foundations |
| 2505 | Sand | (d) | Ask | Blocked if used for buildings; allowed for machine foundations |
| 2517 | Gravel, metal and crushed stone | (d) | Ask | Blocked if used for buildings; allowed for machine foundations |
| 6810 | Concrete and cement articles | (d) | Ask | Same as cement |
| 6809 | Gypsum boards and plaster articles | (d) | Ask | Blocked if used for buildings |
| 6811 | Cement sheets (asbestos or fibre cement) | (d) | Ask | Blocked if used for buildings |
| 6802 | Marble, granite and other building stone | (d) | Ask | Blocked if used for buildings |
| 6904 | Bricks | (d) | Ask | Blocked if used for buildings |
| 68159910 | Fly ash bricks and tiles | (d) | Ask | Blocked if used for buildings |
| 6907 | Floor and wall tiles | (d) | Ask | Blocked if used for buildings |
| 6910 | Sanitary ware | (d) | Ask | Blocked if used for buildings |
| 7214 | Steel bars and rods (TMT) | (d) | Ask | Blocked if used for buildings; allowed for machine foundations |
| 7216 | Steel angles, channels and beams | (d) | Ask | Blocked if used for buildings; allowed for machine supports |
| 7308 | Steel structures (sheds, trusses, doors, windows) | (d) | Ask | Blocked if used for buildings; allowed for machine supports |
| 7610 | Aluminium structures (doors, windows, partitions) | (d) | Ask | Blocked if used for buildings |
| 9406 | Prefabricated buildings | (d) | Ask | Blocked for own use as a building; dealer reselling: allowed |
| 4418 | Wooden doors, windows and flooring | (d) | Ask | Blocked if used for buildings |
| 3925 | Plastic doors, windows and builders' ware | (d) | Ask | Blocked if used for buildings |

All codes checked in Dec 2026 against the GST portal's HSN/SAC master (copy downloaded 5 Nov 2026).

## Not matched by HSN

| Clause | Item | How the tool handles it |
|---|---|---|
| (e) | Goods/services from a composition supplier | Not in GSTR-2B B2B, so the tool never adds it. It shouldn't be added by hand either |
| (f) | Goods/services received by a non-resident taxable person | Not applicable to regular clients |
| (fa) | CSR spends (Companies Act s.135), from 01-10-2023 | Can't tell from HSN. Client marks the row Yes |
| (g) | Personal consumption | Can't tell from HSN. Client marks the row Yes |
| (h) | Goods lost, stolen, destroyed, written off, gifted or free samples | Can't tell from HSN. Client marks the row Yes. Also to be compared with 3B 4(B)(1) when 3B is added |
| (i) | Tax paid under s.74 (periods up to FY 2023-24), s.129, s.130 | Not in GSTR-2B, so the tool never adds it. It shouldn't be added by hand either |

## Left out on purpose

- Goods vehicles (8704), tractors (8701), and vehicle spare parts (8708): not blocked by (a) or (ab).
- Hotel rooms (99631): not blocked by themselves. Employee holidays are the user's call.
- Trade and professional bodies (99951), trade unions (99952), social care and creches (99932 to 99935, except 999321): not clubs or health services.
- Paint (3208), plastic pipes (3917) and steel sheets (7210): usually raw material or plant, so asking would be noise. Add a code if a client's register shows building work.

## Open points

- Building goods are often used for machine foundations or supports too, so they are "Ask", never auto-Yes.
- Finance Act 2025 (retrospective from 1 Jul 2017): (d) reads "plant and machinery", not "plant or machinery".
- **Coming change, not in the list yet.** The CGST (Amendment) Bill 2026 was passed by the Lok Sabha on 24 Dec 2026; no report of assent as of 28 Dec 2026. Proposed from 1 Apr 2027, as reported (official text not read): relaxes outdoor catering, life and health insurance, free samples, telecom towers and pipelines outside the factory. When it is law, those rows need a **from date**: older months keep today's rules.
- Review this list when the law changes (Finance Act each year).
- **To confirm in the Act:** for (c) and (d), repairs and renovation of a building may be blocked only to the extent they're capitalised. If so, add it to those rows' "ITC allowed when".
