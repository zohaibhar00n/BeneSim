BeneSim - my own lab data
=========================

Put the results of your own sieve analysis here, so that the Size analysis page can load them
with the button "Load my lab data" (it appears when a .csv file other than the template is here).

How to fill it in
1. Copy sieve_template.csv and give the copy a short name, for example my_sieve_test.csv.
2. One row per sieve, from the coarsest to the finest, then one row for the pan:
     size_um          the sieve opening in micrometres (um); leave it empty for the pan
     mass_retained_g  the mass left on that sieve, in grams (the pan: what passed the finest sieve)
3. Save it as CSV (comma separated, a point as the decimal sign), with the header row as in the template.

The page turns the masses into % passing and fits the four size distribution models, as for the
book's Table 2.1. Write the source of the data (date, sample, sieve series) in your report: the
section "Validation with my own data" of docs/REPORT_NOTES.md has a table for it.

The numbers in sieve_template.csv are placeholders that show the format, not measurements.
