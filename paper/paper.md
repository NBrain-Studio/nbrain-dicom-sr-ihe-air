---
title: 'nbrain-dicom-sr-ihe-air: Deterministic Stateless Model Context Protocol Verification Engine'
tags:
  - Python
  - Rust
  - Model Context Protocol
  - Regulatory Compliance
  - Clinical AI
authors:
  - name: Nadeem Mohamed Badr El-Din
    orcid: 0009-0005-5836-2631
    affiliation: 1
affiliations:
  - name: NBrain (nbra.in), Cairo, Egypt
    index: 1
date: 6 December 2026
bibliography: paper.bib
---

# Summary

`nbrain-dicom-sr-ihe-air` provides a zero-dependency Python 3.10+ and native Rust reference engine with a built-in JSON-RPC 2.0 Model Context Protocol (`MCP`) server preventing floating-point, cryptographic, and clinical safety hallucinations in autonomous AI workflows.

# Statement of Need

Probabilistic LLM outputs cannot independently guarantee exact regulatory arithmetic or hospital patient-safety metadata invariants (`IHE AIR UNVERIFIED` flags, `EU CBAM 2026` Annex II scope rules, `IEC 62443` PLC write firewalls). `nbrain-dicom-sr-ihe-air` enforces these invariants deterministically with 100% unit-test coverage.
