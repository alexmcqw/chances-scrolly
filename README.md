# Income Eligibility Calculator

A web calculator. A user enters their household size and annual household income, and it returns:

- their **income category** (Extremely low, Very low, Low, Moderate, Middle, Above middle)
- the **% of area median income (AMI)** tier their income falls under
- the **apartment sizes** that fit their household size

Below the calculator, a map shows every NYC Housing Connect lottery advertised since 2020, by community district or by building. Each circle shows all units offered, and an orange circle inside it shows about how many fit the user's household size and income category.

## Files

| Path | What it is |
|---|---|
| `index.html` | The page: calculator and map. Markup, styles and logic in one file with no build step. |
| `data/limits.json` | The calculator's income-limit lookup table as JSON, for use in other systems. |
| `data/index.json` | Map data index: the list of years plus field definitions for the lottery files. |
| `data/lotteries-<year>.json` | Lotteries that started in that year, and their buildings. |
| `data/districts.json` | Simplified community district outlines, already projected to map coordinates. |
| `scripts/build_data.py` | Rebuilds the `data/lotteries-*.json`, `data/index.json` and `data/districts.json` files from the Housing Connect CSVs. |
| `HH size-income combo master.xlsx` | The source spreadsheet the income limits came from. |

The page loads the map data with `fetch()`, so it needs to be served over HTTP (GitHub Pages, or `python3 -m http.server` locally). Opening `index.html` straight from disk shows the calculator but not the map.

## Calculator rules

- **Income category:** the lowest AMI tier whose maximum income is greater than or equal to the entered income. An income exactly equal to a limit counts as within that tier.
- **Above 175% AMI:** an income over the highest limit is shown as "Above listed limits."
- **Category groupings** (row 1 of the spreadsheet):

  | Category | AMI tiers |
  |---|---|
  | Extremely low-income | 20%, 30% |
  | Very low-income | 40%, 50% |
  | Low-income | 60%, 70%, 80% |
  | Moderate income | 90%, 100%, 110%, 120% |
  | Middle-income | 130%, 165% |
  | Above middle | 175% |

- **Apartment sizes by household size** (merged cells in columns A–E of the spreadsheet):

  | Apartment | Household sizes |
  |---|---|
  | Studio | 1–2 |
  | 1-bedroom | 1–3 |
  | 2-bedroom | 2–5 |
  | 3-bedroom | 3–7 |
  | 4-bedroom | 4–8 |

## Lottery map

**Data:** NYC HPD's *Advertised Lotteries on Housing Connect*, the "By Building" and "By Lottery" exports, joined on `Lottery ID`. The building file gives each building's location, community district, and units by size and by income category. The lottery file adds the start date, status and development type.

**Matching to the calculator:** the six income categories and five apartment sizes in the CSVs map one to one onto the calculator's categories and sizes.

**How the "units you may qualify for" estimate works:** for each building, the data gives units by size and units by income category separately, not crossed. For a household in income category *C* whose household size fits a set of apartment sizes *S*, in a building with *T* units:

- estimate = units(C) × units(S) ÷ T (sizes spread evenly across income categories)
- lowest possible = max(0, units(C) + units(S) − T)
- highest possible = min(units(C), units(S))

The page shows the estimate and the range. When a building has only one income category, or only sizes that fit the household, the estimate is exact.

**Not considered:** past lotteries used each year's income limits, so categories are matched by name rather than by dollar amount; minimum incomes and lottery preferences are not modelled.

**Data fixes in the build:** buildings missing coordinates take them from their lottery record or from other buildings in the same lottery. Lotteries that appear only in the lottery file are added as a single building. A few lotteries have no location at all; they count toward district totals but don't appear in the building view.

## Updating

**Income limits** (usually yearly): update the `LIMITS` object near the top of the `<script>` in `index.html`, update `data/limits.json` to match, and replace the spreadsheet.

**Lottery data:** download both CSVs from NYC Open Data, and NYC Planning's community district boundaries as GeoJSON, then run:

```
pip install pandas
python3 scripts/build_data.py <by_building.csv> <by_lottery.csv> <community_districts.geojson> data
```

Also update the "data as of" date in the source note near the bottom of `index.html`.

## Hosting

Since everything is static, any static host will work: GitHub Pages, Netlify, or a page on an existing site. For GitHub Pages, go to **Settings → Pages**, choose **Deploy from a branch**, and select `main` / root.
