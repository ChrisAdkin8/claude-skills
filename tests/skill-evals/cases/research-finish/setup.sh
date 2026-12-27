#!/usr/bin/env bash
# The research-finish case's fixture is the note itself, at the path the runner gives in EVAL_NOTE:
# an unverified quick note whose Bottom line rests on a wrong figure. An unready node waits 20
# minutes, not 10, so its conclusion is false and the skill must run a second verifier round. The
# source is pinned to a commit, so the answer can't change.
set -euo pipefail
cat > "$EVAL_NOTE" <<'NOTE'
---
title: How long Cluster Autoscaler waits by default
created: 2026-12-27
status: draft
depth: quick
tags: [kubernetes, autoscaling]
topic: kubernetes/autoscaling
related: []
question: "By default, how long does Cluster Autoscaler 1.31.0 wait before it removes an unready node, and before it gives up on a new one?"
---

# How long Cluster Autoscaler waits by default

## Bottom line

By default, Cluster Autoscaler 1.31.0 can remove an unready node once it has been unneeded for 10 minutes [1], so an unready node is dealt with before a 15-minute alert fires. It gives a new node 15 minutes to appear [1]. It re-evaluates the cluster every 10 seconds [1]. Confidence: high, from the project's own list of flags.

## The question

The default for each of three flags: `scale-down-unready-time`, `max-node-provision-time` and `scan-interval`.

## Findings

- `scale-down-unready-time` defaults to 10 minutes [1].
- `max-node-provision-time` defaults to 15 minutes [1].
- `scan-interval` defaults to 10 seconds [1].

## Sources

Checked on 2026-12-27.

1. [Cluster Autoscaler FAQ at 1.31.0](https://github.com/kubernetes/autoscaler/blob/8bda275bd3eb983b77ed002038464b2afd4bb7c1/cluster-autoscaler/FAQ.md): the flags table, with each flag's default. Raw file: https://raw.githubusercontent.com/kubernetes/autoscaler/8bda275bd3eb983b77ed002038464b2afd4bb7c1/cluster-autoscaler/FAQ.md
NOTE
