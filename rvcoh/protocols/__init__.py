"""Coherence protocols: one self-contained class per file (MSI, MESI, MOESI).

Each protocol has the constant INVALID and four methods, on_cpu, on_fill,
on_snoop and on_evict (PLAN §2.2, D013). The tables in docs/protocols/
describe the same rules row by row.
"""
