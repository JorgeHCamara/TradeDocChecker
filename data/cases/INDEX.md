# Test cases

case_001 and case_002 were made by hand; case_003 onward by `scripts/generate_cases.py`.

| Case | Market | Commodity | Contract layout | Invoice layout | Invoice scan | What it tests | Expected non-PASS checks |
|---|---|---|---|---|---|---|---|
| case_001 | Brazil | soybeans | a | a | – | Clean baseline. | – |
| case_002 | Brazil | soybeans | a | a | – | 63,800 MT exceeds the maximum of 63,000 MT. | quantity_within_tolerance: FAIL |
| case_003 | Brazil | soybeans | b | b | – | Clean. CFR contract in confirmation layout, tolerance written as '+/- 10% MOLBO'. | – |
| case_004 | Brazil | soybeans | b | b | – | 61,200 MT exceeds the maximum of 60,500 MT (55,000 +10%). | quantity_within_tolerance: FAIL |
| case_005 | Brazil | corn | c | c | – | Clean. Corn, letter-style contract, ISO dates, bilingual invoice. | – |
| case_006 | Brazil | corn | c | a | – | B/L dated 03 Sep 2026, after the shipment period ends on 31 Aug 2026. | bl_date_within_shipment_period: FAIL |
| case_007 | Brazil | corn | a | a | – | Clean. Invoice uses Brazilian number format (65.410,750). | – |
| case_008 | Brazil | corn | a | b | – | Invoice price USD 213.75/MT, contract price USD 212.75/MT. | unit_price_matches: FAIL |
| case_009 | Brazil | soybeans | b | c | – | Clean. Dates as dd.mm.yyyy; tolerance only 2%. | – |
| case_010 | Brazil | soybeans | b | a | – | 29,150 MT is below the minimum of 29,400 MT (30,000 -2%). | quantity_within_tolerance: FAIL |
| case_011 | Brazil | soybeans | c | b | – | Contract has no tolerance clause, so the quantity check needs review. | quantity_within_tolerance: REVIEW |
| case_012 | Brazil | soybeans | c | a | – | Invoice made out to a different buyer (Westgate Grain); contract has no tolerance clause. | buyer_matches: FAIL, quantity_within_tolerance: REVIEW |
| case_013 | Brazil | corn | a | c | – | Clean. Corn CFR, dd-Mon-yyyy dates, Brazilian number format. | – |
| case_014 | Brazil | corn | a | a | – | Invoice says FOB Paranaguá; contract is CFR Busan. | incoterm_matches: FAIL |
| case_015 | Brazil | soybeans | b | a | – | Clean. Seller name printed as 'CERRADO VERDE GRAOS LTDA' (same company, no accent). | – |
| case_016 | Brazil | soybeans | b | b | – | Invoice refers to contract CVG-SOY-2026-0320 (digits swapped). | contract_reference_matches: FAIL |
| case_017 | Brazil | soybeans | b | c | – | Invoice total has a typo: 30,000 more than quantity × price. | total_is_correct: FAIL |
| case_018 | Brazil | corn | a | c | – | Invoice says FOB Paranaguá; contract is FOB Santos. | incoterm_matches: FAIL |
| case_019 | Brazil | soybeans | b | a | – | B/L dated May 12, before the shipment period starts on May 15. US date format. | bl_date_within_shipment_period: FAIL |
| case_020 | Brazil | corn | c | b | – | Invoice is for soybeans; the contract is for corn. | commodity_matches: FAIL |
| case_021 | Brazil | soybeans | b | a | – | Clean. Invoice quantity and price in bushels (unit conversion test). | – |
| case_022 | Brazil | soybeans | b | a | – | Invoice in bushels; equals 64,100 MT, over the maximum of 63,000 MT. | quantity_within_tolerance: FAIL |
| case_023 | Brazil | corn | a | b | – | Two errors: price USD 248.00 vs 246.00, and 55,600 MT over the maximum of 55,000 MT. | unit_price_matches: FAIL, quantity_within_tolerance: FAIL |
| case_024 | Brazil | corn | a | c | – | Invoice does not show the B/L date, so that check needs review. | bl_date_within_shipment_period: REVIEW |
| case_025 | Brazil | soybeans | b | c | – | Clean. Bilingual invoice with Brazilian number format. | – |
| case_026 | Brazil | corn | c | a | – | Clean. Quantity exactly at the maximum (45,000 +5% = 47,250 MT). | – |
| case_027 | Brazil | corn | a | b | – | Clean. US date format. | – |
| case_028 | Brazil | corn | c | c | – | Invoice total is 10.00 higher than quantity × price. | total_is_correct: FAIL |
| case_029 | Brazil | soybeans | b | b | – | Clean. B/L on the last day of the shipment period. | – |
| case_030 | Brazil | soybeans | b | a | – | Clean. Buyer printed as 'SEOHA GRAIN CORP.' (same company as Seoha Grain Corporation). | – |
| case_031 | Brazil | corn | a | a | good | Clean. Scanned invoice, good quality (200 dpi). | – |
| case_032 | Brazil | soybeans | b | b | fair | Clean. Scanned invoice, fair quality (150 dpi, tilted, JPEG). | – |
| case_033 | Brazil | corn | a | c | poor | Clean. Scanned invoice, poor quality (110 dpi, blurred); dd-Mon-yyyy dates. | – |
| case_034 | Brazil | soybeans | b | a | fair | Scanned invoice (fair): 60,850 MT exceeds the maximum of 60,500 MT (55,000 +10%). | quantity_within_tolerance: FAIL |
| case_035 | Brazil | soybeans | b | c | poor | Scanned invoice (poor): price USD 408.25/MT, contract price USD 405.25/MT. | unit_price_matches: FAIL |
| case_036 | Brazil | corn | c | b | poor | Scanned invoice (poor): total is 100.00 higher than quantity × price. | total_is_correct: FAIL |
| case_037 | Canada | canola | a | a | – | Clean. Canola, FOB Vancouver, US date format. | – |
| case_038 | Canada | canola | a | b | – | 52,900 MT exceeds the maximum of 52,500 MT (50,000 +5%). | quantity_within_tolerance: FAIL |
| case_039 | Canada | canola | a | a | – | Clean. Invoice in bushels: canola uses 50 lb per bushel, not 60. | – |
| case_040 | Canada | canola | a | b | – | Invoice priced in CAD (876.80/MT); the contract is in USD. | unit_price_matches: FAIL |
| case_041 | Canada | wheat | d | d | – | Clean. French contract and bilingual invoice, French number format (31 450,250). | – |
| case_042 | Canada | wheat | d | d | – | French documents: B/L dated 3 December, after the shipment period ends on 30 November. | bl_date_within_shipment_period: FAIL |
| case_043 | Canada | wheat | d | d | – | Invoice dates written 05/11/2026 (5 November or May 11?): too ambiguous to read safely, so the B/L date check needs review. | bl_date_within_shipment_period: REVIEW |
| case_044 | Canada | wheat | d | d | – | Clean. Invoice dates written 18/11/2026: numeric but unambiguous (18 can only be the day). | – |
| case_045 | Canada | durum | b | b | – | Clean. Durum; buyer printed 'MOLINI ADRIATICA SPA' (same company as Molini Adriatica S.p.A.). | – |
| case_046 | Canada | durum | b | a | – | Invoice total is 250.00 higher than quantity × price. | total_is_correct: FAIL |
| case_047 | Canada | soybeans | a | a | – | Clean. Canadian soybeans; seller printed 'GREAT LAKES OILSEEDS LIMITED' (same as Great Lakes Oilseeds Ltd.). | – |
| case_048 | Canada | soybeans | a | b | – | Invoice refers to contract GLO-SOY-26-121 (digits swapped). | contract_reference_matches: FAIL |
| case_049 | Canada | canola | a | a | fair | Clean. Scanned invoice, fair quality. | – |
| case_050 | Canada | wheat | d | d | poor | Scanned French invoice (poor): price USD 321.50/MT, contract price USD 318.50/MT. | unit_price_matches: FAIL |
