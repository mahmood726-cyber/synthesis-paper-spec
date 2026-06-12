"""metapaper -- turn RapidMeta dashboard data into full journal-style PDFs.

Truth-first: every figure and number is recomputed from the dashboard's raw
2x2 counts and verified against the dashboard's published values before it is
allowed into the PDF. Citations are fetched live from PubMed by PMID, never
recalled from memory.
"""
