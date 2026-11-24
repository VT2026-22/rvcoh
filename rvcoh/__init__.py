"""rvcoh: a multi-core RISC-V (RV32IMA) simulator for teaching L1 cache coherence.

Each file in this package models one hardware component (memory, hart, cache, bus, ...).
Coherence protocols (MSI / MESI / MOESI) live in `rvcoh/protocols/`.

This package must not import `ui/`, pygame, or matplotlib: it runs headless for
tests and experiments, and the pygame UI drives it from the outside.
"""
