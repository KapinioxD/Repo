# Comparison: k8sgpt vs Agentic Investigation

## Overview
This document provides a structured comparative analysis between automated cluster diagnostics performed by k8sgpt and the human-in-the-loop agentic investigation workflow utilized during the checkout service incident.

## Automated Diagnostics (k8sgpt)
k8sgpt excels at rapidly scanning Kubernetes clusters, parsing resource states, and identifying common misconfigurations, pod crashes, or network policy issues. It provides immediate, programmatic insights into cluster health, significantly reducing the initial discovery time (MTTD) by instantly highlighting anomalous components without manual log diving.

## Agentic Investigation & Incident Response
In contrast, the agentic investigation loop involves deeper contextual reasoning, correlating Prometheus metrics, evaluating feature flag toggles, tracing complex application paths, and coordinating multi-system recovery actions. While k8sgpt pinpoints infrastructure symptoms, the agentic workflow synthesizes root causes, manages ticket lifecycles, computes regulatory compliance deadlines (NIS2, KSC, DORA), and constructs comprehensive postmortem reports.

## Conclusion
Combining k8sgpt for rapid automated triage with structured agentic investigation creates a powerful, resilient SRE framework. k8sgpt accelerates initial detection, whereas the agentic framework ensures thorough mitigation, root-cause analysis, and robust governance compliance.