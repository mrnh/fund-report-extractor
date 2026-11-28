#!/bin/bash
# Downloads the public reports used in the real-data test into public/reports/.
# The PDFs are not stored in this repository; they belong to their publishers.
cd "$(dirname "$0")" && mkdir -p reports && cd reports
get() { printf "%-26s" "$1"; curl -sL -A "Mozilla/5.0" -o "$1" -w "%{http_code} %{size_download} bytes\n" "$2"; }
get wsib_2025q1.pdf       "https://www.sib.wa.gov/docs/reports/quarterly/ir033125.pdf"
get oregon_2025q2.pdf     "https://www.oregon.gov/treasury/invested-for-oregon/Documents/Invested-for-OR-Performance-and-Holdings/2025/OPERF_Private_Equity_Portfolio_-_Quarter_2_2025.pdf"
get suffolk_foi.pdf       "https://www.suffolk.gov.uk/asset-library/councillor-assets/foi-responses/26840-Private-equity-venture-capital-funds.pdf"
get zurich_ast_pe_de.pdf  "https://www.zurichinvest.ch/-/media/zurich-invest-ag/factsheets-and-reports/fs_ast_pe.pdf?sc_lang=de"
get zurich_ast_pe2_de.pdf "https://www.zurichinvest.ch/-/media/zurich-invest-ag/factsheets-and-reports/fs_ast_pe_ii.pdf?sc_lang=de"
get zurich_ast_pe3_de.pdf "https://www.zurichinvest.ch/-/media/zurich-invest-ag/factsheets-and-reports/fs_ast_pe_iii.pdf?sc_lang=de"
echo "Note: publishers sometimes replace these files with newer versions. If a file no longer"
echo "matches the answer key (as-of dates in public/sources.json), the scores will be wrong."
