# phishing_cue_indicator

A tool that scans phishing and benign emails to detect the presence of specific
textual and sender-based cues that are commonly associated with phishing.

This project was developed as part of my **SCISCHOL302B Research Project**.

## Overview

The script reads labelled email datasets, runs each email through a set of cue
detection functions, and outputs a CSV of results. Each cue is a binary flag
(`1` = cue present, `0` = cue absent) recorded per email alongside its original
`label`, so the output can be analysed to see how well each cue separates
phishing from benign email.

## Cues detected

| Cue | Source field | Description |
| --- | --- | --- |
| `display_name_mismatch` | `sender` | The display name does not match any part of the email address. |
| `generic_greeting` | `body` | Opens with a generic greeting such as "Dear Customer" or "Dear User". |
| `credential_or_payment_request` | `body` | Contains language requesting credentials, payment, or account verification. |
| `subdomain_depth_gt_1` | `sender` | Sender domain has a subdomain more than 1 level deep. |
| `subdomain_depth_gt_2` | `sender` | Sender domain has a subdomain more than 2 levels deep. |
| `subdomain_depth_gt_3` | `sender` | Sender domain has a subdomain more than 3 levels deep. |
| `abused_tld` | `sender` | Sender uses a top-level domain commonly abused by phishing (e.g. `.xyz`, `.top`, `.tk`). |
| `brand_outside_domain` | `sender` | A watched brand name (e.g. PayPal, Amazon) appears in the subdomain but not as the registered domain. |

## Project structure

```
src/
  find_email_cues.py   # entry point: loads data, applies cues, writes results.csv
  cue_functions.py     # individual cue detection functions
  data/                # input datasets (CEAS_08.csv, Nazario.csv)
results.csv            # generated output
```

## Data

The script combines two labelled email datasets:

- `CEAS_08.csv`
- `Nazario.csv`

Both are placed in `src/data/`.

## Usage

Install the dependencies:

```
pip install pandas tldextract
```

Run the script from the repository root:

```
python src/find_email_cues.py
```

This produces `results.csv` in the repository root, with one row per email
containing its `label` and the value of each cue.
