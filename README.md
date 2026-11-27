# Income Eligibility Calculator

A web calculator. A user enters their household size and annual household income, and it returns:

- their **income category** (Extremely low, Very low, Low, Moderate, Middle, Above middle)
- the **% of area median income (AMI)** tier their income falls under
- the **apartment sizes** that fit their household size

## Files

| Path | What it is |
|---|---|
| `index.html` | The whole calculator: markup, styles, data and logic in one file with no build step. Open it in a browser, or host it as a static page. |
| `data/limits.json` | The same lookup table as JSON, for use in other systems. |
| `source/HH_size-income_combo_master.xlsx` | The source spreadsheet the limits came from. |

## Lookup rules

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

## Updating the limits

Income limits usually change every year. When you get new figures:

1. Update the `LIMITS` object near the top of the `<script>` in `index.html`.
2. Update `data/limits.json` to match.
3. Replace the spreadsheet in `source/`.

## Hosting

Since `index.html` is a static file, any static host will work: GitHub Pages, Netlify, or a page on an existing site. For GitHub Pages, go to **Settings → Pages**, choose **Deploy from a branch**, and select `main` / root.
