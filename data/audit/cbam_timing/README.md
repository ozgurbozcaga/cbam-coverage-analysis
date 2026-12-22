# CBAM product scope and event-date audit

Reviewed on 12 December 2026. These files document inputs for the July 2021 timing analysis. The concordances describe product scope. The register records documentary milestones alongside the existing outcome years.

## Annex I concordances

| CSV | Legal text and nomenclature | Covered CN8 lines | Fully covered BACI HS2012 codes | Partially covered BACI HS2012 codes |
| --- | --- | ---: | ---: | ---: |
| `proposal_2021_cn_to_hs2012.csv` | Commission proposal of 14 July 2021, Annex I, pp. 1–3. CN 2021, based on HS2017. | 500 | 248 | 0 |
| `enacted_2023_cn_to_hs2012.csv` | Regulation (EU) 2023/956 as published, Annex I, OJ L 130/90–93. CN 2023, based on HS2022. | 569 | 274 | 10 |

Legal sources are the [2021 proposal annexes](https://publications.europa.eu/resource/cellar/a95a4441-e558-11eb-a1a5-01aa75ed71a1.0001.02/DOC_2), [original 2023 regulation](https://publications.europa.eu/resource/cellar/e5587bf5-f383-11ed-a05c-01aa75ed71a1.0006.01/DOC_1), [CN 2021](https://eur-lex.europa.eu/eli/reg_impl/2020/1577/oj/eng) and [CN 2023](https://eur-lex.europa.eu/eli/reg_impl/2022/1998/oj/eng). Subsequent amendments and proposals are outside these two legal vintages. Product coverage alone does not establish a shipment's CBAM liability.

The builder expands each Annex I heading into eight-digit tariff lines using the annual CN, applies the exceptions and links the resulting lines to the project BACI dictionary through the **correlation** sheets in the [HS2017 to HS2012 workbook](https://unstats.un.org/unsd/trade/conversions/HS2017toHS2012ConversionAndCorrelationTables.xlsx) and [HS2022 to HS2012 workbook](https://unstats.un.org/unsd/classifications/Econ/tables/HS2022toHS2012ConversionAndCorrelationTables.xlsx). The UNSD sheets retain many-to-many links. They provide no product shares. BACI's `271000` petroleum aggregate stands in for five UNSD petroleum subheadings. The builder checks that none intersects either annex.

Both files use the same 328-row universe. It includes HS2012 codes covered in either vintage, codes linked to a named annex exception and codes in the existing `ORIGINAL_HS6_CODES` list. `hs2012` and the CN codes are strings. `excluded` means zero covered links in that vintage. `invalid_hs2012` identifies a legacy code absent from the BACI lookup. `legacy_mask` records membership in the list used by the project's pre-policy exposure builder.

- `strict_include` includes a code if all linked CN8 lines are covered. `inclusive_include` also includes codes with both covered and other linked lines. These indicators give two ways to handle unresolved within-code composition. No trade is assigned a fractional weight.
- Enacted `250700` is partial at CN8 because only `25070080` is listed. Nine other enacted rows are partial under UNSD correlations. Seven link to both fasteners and medical-device tariff lines, and two link to both metal articles and tripod or similar article tariff lines. `covered_cn8`, `other_linked_cn8`, and the HS relation column expose every link. Where a correlation is many-to-many, the CN overlap flags possible coverage and need not apply to each constituent product.
- Enacted `720299` is excluded. The three listed exceptions `72029910`, `72029930` and `72029980` exhaust that CN 2023 subheading. The proposal excludes all of `7202`. The enacted text includes five HS2012 ferro-alloy codes, covering ferro-manganese, ferro-chromium and ferro-nickel.
- Both concordances exclude ferrous and aluminium scrap, the specified non-nitrogen fertilisers and `310560`. Both include `7307` pipe fittings and ammonia. Hydrogen, aluminous cement, agglomerated iron ore, certain downstream steel and additional aluminium products enter with the enacted schedule.
- Against the legacy list, the proposal retains 214 codes, sets aside 40 valid but out-of-scope codes and flags 17 invalid codes. It adds 34 covered codes. The enacted list adds 26 fully covered codes and 10 partial codes to the proposal's 248.

### Rebuild the concordances

Run from the project root. The command reads official public tariff and correlation files plus the project HS2012 dictionary and legacy list. It writes the two audit CSVs. Set `CBAM_SOURCE_DIR` to the directory containing `product_codes_HS12_V202601.csv` or supply that file with `--product-codes`.

```bash
audit_sources=$(mktemp -d)
curl -fLsS -H 'Accept: application/xhtml+xml' -H 'Accept-Language: en' \
  https://publications.europa.eu/resource/celex/32020R1577 -o "$audit_sources/cn2021.html"
curl -fLsS -H 'Accept: application/xhtml+xml' -H 'Accept-Language: en' \
  https://publications.europa.eu/resource/celex/32022R1998 -o "$audit_sources/cn2023.html"
curl -fLsS 'https://unstats.un.org/unsd/trade/conversions/HS2017toHS2012ConversionAndCorrelationTables.xlsx' \
  -o "$audit_sources/hs2017.xlsx"
curl -fLsS 'https://unstats.un.org/unsd/classifications/Econ/tables/HS2022toHS2012ConversionAndCorrelationTables.xlsx' \
  -o "$audit_sources/hs2022.xlsx"
.venv/bin/python data/audit/cbam_timing/build_concordances.py "$audit_sources"
```

| Input | SHA-256 |
| --- | --- |
| Proposal Annex I PDF | `dc4eac04a167bc0afd8c1159343285ad4f4a21718217b9421d7bcf4391b30f38` |
| Enacted regulation PDF | `5cd8fa27cb441333e20a93ec9f1d86bac29d5740f76c8d82a55aa292d721d8ca` |
| `cn2021.html` | `d8d2266900427e422262b6ee382472b522f7cd520fec5d5f24e599d784bc6c1d` |
| `cn2023.html` | `a406bff8604c545c6a322b85c6c697a6fdbc86af344841efa4f3b9630cfe59b2` |
| `hs2017.xlsx` | `795b14a664a1a46e24bf72b45fae5128a05209c91f5f581ae419e57028497fac` |
| `hs2022.xlsx` | `169a0f5e5fc66f6195964f0516ec177b864a09a8cd3514ccc2642d2d298ad453` |
| `product_codes_HS12_V202601.csv` | `092789b3f6576c98440e52afcbb7dbc51f646f0db6198d0f6f925cb73d58527e` |
| `cpi_list.xlsx` | `86a286fa33b1122a19a1fec9e331b1d1542c90cd799d63935b36b417d7cc1ab6` |

## The 17 events

`event_date_register_2016_2024.csv` covers every first national development or implementation event in the full 2016–2024 sample. The dates come from `cpi_list.xlsx` and are preserved in `data/output/cpi_registry_timing.csv`. Instrument eligibility and ISO3 were taken from `data/output/cpi_panel.csv` using the national scope, EEA ETS extension and instrument-type filters. The register reproduces the minimum of the first recorded development and implementation year, with all triggering instrument IDs retained, and reconciles those years against `data/output/timing/event_counts.csv` and `data/output/layer_b/table3_pipeline_timing.csv`.

`trigger_workbook_timing` lists consideration, development and implementation years in that order, then the workbook status. A dash indicates a blank year. The three country-level `registry_first_*_year` columns also account for other eligible instruments. Documentary columns distinguish preparation, legislation, and operation or phase using the precision the source provides. Source URLs and pinpoints are keyed to each row.

| Registry window | Events | Economies |
| --- | ---: | --- |
| 2016–2020 | 7 | Chile, Colombia, Argentina, Canada, Montenegro, Singapore, South Africa |
| 2021, omitted from the main contrast | 3 | China, Indonesia, Nigeria |
| 2022–2024 | 7 | Andorra, Uruguay, Brazil, India, Malaysia, Türkiye, Viet Nam |

The current pipeline constructs the first-event risk set before dropping 2021 rows. The three omitted-year event economies therefore exit the later risk set, so any change to their status can affect the denominator even when the 2021 rows are dropped.

- **Nigeria** has the clearest status discrepancy. The Act commenced on 17 November 2021 and directs the Council to develop a tax mechanism. The current dashboard narrative says a fully implemented tax is still pending and describes a separate gas-flaring penalty. The 2022 consideration year comes from the separate, subsequently removed ETS record. The baseline preserves the workbook activation year and the no-event sensitivity keeps Nigeria at risk after 2021. [Gazetted Climate Change Act, pp. A247–248](https://ossapcfse.org/wp-content/uploads/2025/03/Climate-Change-Act-2021-Gazette-Version.pdf#page=4) · [World Bank factsheet](https://carbonpricingdashboard.worldbank.org/compliance-factsheet/Tax_NG)
- **China and Indonesia** straddle different milestones. China's power ETS rules were effective on 1 February 2021 and trading opened on 16 July 2021. Indonesia's 2021 event comes from the tax development row and the tax framework was enacted in October. The power-sector ETS launched in 2023. [China MEE rules](https://www.mee.gov.cn/gzk/gz/202112/P020211213372253773271.pdf#page=1) · [China trading launch](https://english.www.gov.cn/statecouncil/ministries/202107/17/content_WS60f210bfc6d0df57f98dd212.html) · [Indonesia tax law](https://peraturan.bpk.go.id/Details/185162/uu-no-7-tahun-2021?a=EGP5EKPG) · [Indonesia ETS launch](https://www.esdm.go.id/en/media-center/news-archives/menteri-esdm-luncurkan-perdagangan-karbon-subsektor-pembangkit-listrik-)
- **Montenegro and Andorra** illustrate distinct effects of a date choice. Montenegro's December 2019 law and February 2020 decree both precede the proposal. Andorra's parliamentary approval on 8 July 2021 preceded the proposal. Publication on 28 July and entry into force 15 days later followed it. All three milestones fall in the omitted year. Positive CO2 tax rates began in 2022. [Montenegro government reporting, p. 30](https://unfccc.int/sites/default/files/resource/BUR3_Montenegro%20-%2024.%20Jan%20-%20FINAL.pdf#page=30) · [Andorra Law 19/2021](https://portaljuridicandorra.ad/L2021019)
- **The five 2024 records represent different stages.** Brazil enacted a framework. India issued the compliance procedure after a 2023 scheme notification. Malaysia announced a planned tax. Türkiye documented ETS preparation ahead of a 2025 law. Viet Nam took implementation-preparation steps after a 2020 market mandate and a 2022 roadmap. The exact source for the workbook's 2024 Viet Nam development flag is unconfirmed. The register supplies earlier and later milestones for each row.

### China sector expansion

The Ministry of Ecology and Environment's formal notice for steel, cement and aluminium smelting is dated 20 March 2025, marked issued by its general office on 21 March and publicly released on 26 March. The first compliance emissions year for the three sectors was 2024, with surrender due by 31 December 2025. The final allocation plan set 2024 allowances equal to verified emissions for covered entities. The 2024 emissions reference year alone therefore does not date formal coverage or establish a positive carbon price paid by a particular installation. [Formal expansion notice](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk03/202503/t20250326_1104736.html) · [Compliance deadline](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk06/202504/t20250415_1114934.html) · [Final allocation plan, section III](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk03/202511/W020251118634892868994.pdf#page=2)

The September 2026 allocation notice covers power, steel, cement and aluminium smelting. The October 2026 ministry briefing describes extension to petrochemicals, chemicals and other industries as a 2027 target. The ministry's December annual report confirms the earlier three-sector expansion and reports the 2024 surrender outcomes. These records support dating the formal first expansion to 2025. [September allocation notice](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk03/202609/t20260903_1165029.html) · [October briefing](https://www.mee.gov.cn/ywdt/xwfb/202610/t20261021_1184298.shtml) · [December annual report, section 8.1](https://www.mee.gov.cn/hjzl/sthjzk/sthjtjnb/202612/W020261207651421556375.pdf#page=49)

## Local timing rerun

From the project root, with `CBAM_SOURCE_DIR` pointing to the source directory, rebuild the frozen 2014–2018 shares and run the timing models against the existing Layer B panel.

```bash
.venv/bin/python src/build_pre_policy_exposure.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python src/analyse_cbam_timing.py
```

`data/output/timing/table_main.csv` reports registry-based first development or implementation under the proposal exposure measure, omitting 2021. `table_sensitivities.csv` reports the linear-risk comparisons for the legacy and enacted exposure measures, registry implementation only, the Nigeria no-event overlay, the Andorra 2021 activation overlay, and the 2021 timing checks. The Andorra overlay moves activation into the omitted year and retains 2022 as the workbook implementation date. All exposure rank changes use the same 196 economies. `activation_eligible_2016` flags those eligible for the first-event analysis. The Bruegel replication uses its own exposure and dates.

## Stage coding for the 22 December revision

[stage_dates.csv](stage_dates.csv) keys each decision to the ISO3 row of the [source register](event_date_register_2016_2024.csv). The pipeline joins both into `data/output/timing/stage_audit.csv`, with the original registry years, source pinpoints and URLs alongside each decision. Date precision follows the documentation. The estimator uses calendar years.

- Authority means the first adopted national legal basis that establishes or authorizes a specific pricing instrument. Use the recorded enactment, assent, publication or dated order in that year. Include enabling statutes in India and Viet Nam. Exclude a direction to design a future mechanism in Nigeria and a budget announcement in Malaysia.
- Application means the first positive tax schedule, taxable emissions year or launch of a mandatory national trading system. Montenegro's effective ETS decree and registry start proxy for application. Neither establishes first payment. Indonesia's tax law precedes application of a different instrument, the power ETS. Blank cells mean no qualifying milestone documented through 2024.
- Only the 17 combined registry entries in 2016 to 2024 were reviewed. Both documentary endpoints exclude prior registry entrants, then apply their own dates and exits. Chile therefore leaves the authority sample before 2016. No independent search covers later entrants or economies with no combined entry. The registry field comparisons use each field's own first year even if another field was populated earlier.
