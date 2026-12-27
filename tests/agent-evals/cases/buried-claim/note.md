---
title: Which Cluster Autoscaler timers to set for a small cluster
created: 2026-12-27
status: draft # draft | final | outdated
depth: full # full | quick
tags: [kubernetes, autoscaling]
related: []
question: "Which of Cluster Autoscaler 1.31.0's default timers should a small cluster change, if a failed scale-down must be retried within 5 minutes?"
---

# Which Cluster Autoscaler timers to set for a small cluster

## Bottom line

Set one flag, `scale-down-delay-after-failure`, to `5m`, and leave the other timers at their defaults. The others already suit a small cluster: it is re-evaluated every 10 seconds [1], and an unneeded node goes after 10 minutes [1]. Confidence: high, from the project's own list of flags.

## The question

Which default timers miss a 5-minute target for retrying a failed scale-down, on a cluster of under ten nodes.

## Findings

- The cluster is re-evaluated every 10 seconds (`scan-interval`) [1].
- A node must be unneeded for 10 minutes before it can go (`scale-down-unneeded-time`) [1].
- An unready node must be unneeded for 20 minutes (`scale-down-unready-time`) [1].
- After a scale-up, scale-down waits 10 minutes (`scale-down-delay-after-add`) [1].
- After a node is deleted, scale-down waits one scan interval (`scale-down-delay-after-delete`) [1].
- After a failed scale-down, the next attempt waits 10 minutes (`scale-down-delay-after-failure`) [1].
- A new node has 15 minutes to appear (`max-node-provision-time`) [1].
- A pod has up to 600 seconds to stop (`max-graceful-termination-sec`) [1].
- Up to 10 empty nodes can go at once (`max-empty-bulk-delete`) [1].
- A node that couldn't be removed is checked again after 5 minutes (`unremovable-node-recheck-timeout`) [1].
- Operations halt once over 45 % of nodes are unready (`max-total-unready-percentage`) [1].
- 3 unready nodes are always tolerated (`ok-total-unready-count`) [1].

### Counter-evidence

- Web searches on 2026-12-27 for "scale-down-delay-after-failure" problems found nothing.

## Options

| | Set the one flag | Keep every default |
|---|---|---|
| Summary | One line in the Helm values | Nothing to do |
| Default expander | `random` [1], unchanged | `random` [1] |
| Meets the target | Yes | No |

## Recommendation

Set the flag. Keeping every default is simpler, but it misses the target.

## Next step

Add the flag to the chart's values and watch one failed scale-down.

## Sources

Checked on 2026-12-27.

1. [Cluster Autoscaler FAQ at 1.31.0](https://github.com/kubernetes/autoscaler/blob/8bda275bd3eb983b77ed002038464b2afd4bb7c1/cluster-autoscaler/FAQ.md): the flags table, with each flag's default. Raw file: https://raw.githubusercontent.com/kubernetes/autoscaler/8bda275bd3eb983b77ed002038464b2afd4bb7c1/cluster-autoscaler/FAQ.md
