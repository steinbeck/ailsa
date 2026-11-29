"""Sanitisation of NMR datasets: mechanical copy-and-redact plus a loud final check.

The semantic step (deciding which names, synonyms, codes and truncated forms identify
the compound) stays with the agent, which writes them into a names file. This package
does the mechanical work and proves absence. Standard library only.
"""
