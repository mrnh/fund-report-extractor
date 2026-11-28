# Answer key for the real-data test

Every value was read from the report itself and then checked by a script against the PDF text. Money amounts are in millions. "not printed" means the report has no value for that figure, so the only correct answer is "not found".

Rows S1, S2, S3 and Z1 were additionally checked by hand against the PDFs on 28 November 2026.

| Case | Report, page | Fund | Commitment | Paid-in | Unfunded | Distributions | NAV | TVPI | DPI | Net IRR % | Note |
|---|---|---|---|---|---|---|---|---|---|---|---|
| W1 | wsib_2025q1.pdf, p. 2 | Advent International GPE VII-B, L.P. | 400 | 384.020122 | 16.00002 | 651.657497 | 41.619514 | 1.8 | not printed | 13.13 |  |
| W2 | wsib_2025q1.pdf, p. 2 | Apax Europe V-A, L.P. | 111.912 | 144.302068 | 0 | 303.563931 | 0 | 2.1 | not printed | 36.19 | Unfunded and market value are printed as dashes (zero). |
| W3 | wsib_2025q1.pdf, p. 3 | First Reserve Fund XII, L.P. | 400 | 460.931914 | 0 | 249.013942 | 0.217292 | 0.5 | not printed | -17.86 | Negative IRR printed in brackets; 'First Reserve Fund XIII' is listed right above. |
| W4 | wsib_2025q1.pdf, p. 5 | Oaktree Opportunities Fund X, L.P. | 200 | 186.000155 | 34 | 193.148113 | 91.700667 | 1.5 | not printed | 9.04 |  |
| W5 | wsib_2025q1.pdf, p. 6 | Warburg Pincus Private Equity XII, L.P. | 700 | 700.457695 | 0 | 938.759667 | 503.904746 | 2.1 | not printed | 16.04 |  |
| O1 | oregon_2025q2.pdf, p. 1 | A&M Capital Partners III | 200 | 63.4 | not printed | 3.8 | 77 | 1.28 | not printed | not printed | IRR printed as 'n.m.' (not meaningful). |
| O2 | oregon_2025q2.pdf, p. 1 | Advent International GPE XI SCSp | 250 | 0 | not printed | 0 | 0 | not printed | not printed | not printed | No multiple printed; IRR 'n.m.'. |
| O3 | oregon_2025q2.pdf, p. 1 | Apollo Investment Fund VIII | 400 | 384.9 | not printed | 579.4 | 0 | 1.51 | not printed | 10.9 | Marked * (sold on the secondary market); funds VI, VII and IX listed next to it. |
| O4 | oregon_2025q2.pdf, p. 4 | Granite Ventures II | 25 | 25.2 | not printed | 68 | 2.9 | 2.81 | not printed | 10.7 |  |
| O5 | oregon_2025q2.pdf, p. 7 | Permira VII | 252.3 | 240.5 | not printed | 30.8 | 304.3 | 1.39 | not printed | 8.9 | Permira VI and VIII listed next to it. |
| S1 | suffolk_foi.pdf, p. 2 | Private Markets VIII (Europe) (Formed Dec 2007) | 8.726 | 8.053 | not printed | 19.212 | 0.864 | 2.6 | not printed | 16.7 | Printed TVPI does not match the printed amounts (2.49 calculated). |
| S2 | suffolk_foi.pdf, p. 2 | USA Fund V (Formed 2003) | 7.943 | 7.697 | not printed | 11.839 | -0.031 | 1.57 | not printed | 9 | Negative NAV printed. Printed TVPI does not match the printed amounts (1.53 calculated). |
| S3 | suffolk_foi.pdf, p. 2 | Multi-strategy 2014 (US) | 62 | 55.334 | not printed | 42.501 | 64.12 | 1.93 | not printed | 13.5 |  |
| S4 | suffolk_foi.pdf, p. 2 | ACCESS 2016 (US) | 26 | 22.114 | not printed | 12.727 | 27.102 | 1.81 | not printed | 15.5 |  |
| Z1 | zurich_ast_pe_de.pdf, p. 1 | Zürich Anlagestiftung Private Equity I | 252.76 | 205.56 | not printed | 270.92 | 75.37 | 1.68 | 1.32 | 9.74 | German factsheet; 'Aktuell' column next to 'Vorheriges Quartal'. |
| Z2 | zurich_ast_pe2_de.pdf, p. 1 | Zürich Anlagestiftung Private Equity II | 252.27 | 201.17 | not printed | 184.31 | 178.41 | 1.8 | 0.92 | 10.96 | German factsheet; 'Aktuell' column next to 'Vorheriges Quartal'. |
| Z3 | zurich_ast_pe3_de.pdf, p. 1 | Zürich Anlagestiftung Private Equity III | 358.5 | 278.66 | not printed | 105.09 | 352.91 | 1.64 | 0.38 | 12.17 | German factsheet; 'Aktuell' column next to 'Vorheriges Quartal'. |

Sources and download links: [sources.json](sources.json). Download the PDFs with [fetch.sh](fetch.sh).
