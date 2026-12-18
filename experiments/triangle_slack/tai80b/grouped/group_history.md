# Where a group proof could pay on archived Taillard trees

**Try the two depth-four tai60b c31 lines before changing live search.**
In both cases 39 children survived screening. Rows 14–25 accounted for all
three children that branched and nine expensive cut-phase closures.
The other 27 consisted of 26 first-DNN closures and one cut-phase closure.
Together the two sets of 27 cost 1.39 node CPU hours. That is the work
a successful aggregate proof could displace, before charging both attempts.
The parents exchange rows 43 and 44, so treat this as one family.

A more demanding case is depth six on c26 after
`44:45,43:58,1:33,6:59,22:31,12:0`. The group 26–42 comprises ten DNN
closures and seven cut-phase closures, totaling 4,049 CPU seconds.
The only branching child is outside it. These are candidates for measuring
a group bound and its cost. A union of children can have a looser relaxation
than each constituent, especially when the individual proofs needed cuts.

## How to read the records

Run `python3 -I path/to/group_history.py` from the Cognac root with Python
3.10+. [Full output](group_history.txt) includes both axes. The script checks
the archived optimum comparisons and parent-child accounting. It uses
immediate node CPU in the node traces, including neither ancestors nor
descendants in the credit for a packet. It makes no new solver calls.

1. Fix the existing branch lines and surviving children. Every parent with
   at least two children is eligible. Form groups once per instance by
   complete linkage, repeatedly merging the pair of clusters with the
   smallest maximum cross-distance. Ties use lexicographic order. Stop
   at the ceiling of the square root of the instance size, an exploratory
   scale choice. For c lines the alternatives are rows of the distance
   matrix. For r lines they are columns, so use L1 distances of symmetric
   flow profiles excluding the two mutual coordinates.
2. **Groups** intersects each global group with the retained children.
   **Complement** leaves aside the group containing the cell with lowest
   mean objective over uniform completions, then pools the remainder.
   This exact mean uses just the matrices and the fixes at this node.
   It ranks alternatives only. Both policies skip singleton packets.
3. Credit a packet only when all its children closed independently in the
   archive, either by first DNN alone (D) or allowing cut-phase closures
   as well (CD). These outcomes are retrospective proxies. They do not
   certify a packet, model failed attempts or bound the possible gains
   from changing later branching.
4. Compare to a uniform shuffle within each parent, keeping every packet
   size. With g qualifying children of n survivors, a size s packet
   qualifies with probability `choose(g,s)/choose(n,s)`. Its conditional
   mean credited CPU is s times the average qualifying child CPU. Summing
   these expectations needs no independence between packets.

## Column results

The figures give hours of qualifying immediate work and, after the slash,
the exact expectation under the matched shuffle.

| Tree | Group D | Group CD | Complement D | Complement CD |
|---|---:|---:|---:|---:|
| tai60b-next-base | 0.933 / 0.139 | 4.239 / 3.986 | 0 / 0.006 | 3.641 / 1.367 |
| tai60b-next-sweeps | 0.957 / 0.127 | 3.269 / 3.825 | 0 / 0.007 | 2.688 / 1.342 |
| tai60b-frozen | 1.014 / 0.229 | 9.408 / 9.259 | 0.094 / 0.046 | 5.426 / 2.857 |
| tai50b-261211-cp | 4.112 / 3.949 | 7.263 / 8.340 | 2.063 / 0.763 | 3.499 / 3.904 |

On the 58.744-hour base tree, all five complement packets (105 children)
qualified under CD. Every packet included at least one child needing the
cut phase. Under D alone, ordinary groups covered 67 qualifying children
in ten packets, but using all 29 attempts leaves just 116 CPU seconds per
attempt on average, even if those ten packets all certify. The two views
suggest testing a short warm probe of the easy groups separately from a
stronger group proof with cuts.

The tai60b runs share many decisions. The older tai50b run used a guide
and an earlier solver. On that run the complement advantage disappears
under CD. On the base tree's row lines, ordinary flow-profile groups under
CD cover only 3.916 hours against a shuffled expectation of 5.024.

The tai80b c7 root also exposes a failure of the conditional-mean rule.
It picks 6:7, leaving the reference's 74:7 inside the proposed packet.
That packet cannot clear the pilot cutoff because it contains a feasible
permutation below it. The reference is used only to check the proposal.
