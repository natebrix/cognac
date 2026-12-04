# An estimate of sko49 under its next-run recipe, infra/phase1/recipes/sko49_d2r10_sb.par (defaults.txt's), with
# survivor dives weighted by the law the DNN bound sets (Nov 29, experiments/estimator_replay round 5, and
# experiments/estimates/README.md, "Read first"): a survivor's subtree grows as exp(beta s), s = the cutoff less
# its DNN bound, with beta 0.0297 on sko49's own tuning anchors (13 depth-3 subtrees under Cw, R^2 0.90) and
# 0.027-0.031 on nug30, sko42 and wil50. So B = a0.03 (QAP_EST_SURV=a0.03): every child of a dive's node is
# bounded as the search bounds it, the fathomed ones counted exactly, and the dive goes on into a survivor drawn
# by exp(0.03 s). k1.5, which read wil50-261126 at under 0.57 of its tree, is not used. An estimate only: the
# decision point off, the solve left paused and not resumed.
#
# The gate, the replay of wil50-261126's whole tree (dive_budget.py, replay.py and flow.py on its published shards,
# Dec 3: experiments/estimator_replay, round 6), passed: at 3% of the tree 75-90% of 20 replications within 20%, all
# within 2x; at 10% all within 20%. The flow with these dives (a0.03, uniform sampling) 0.99-1.04 at the median.
# The name carries the planned UTC date of the launch; another day, change it and commit.
#
# The solve phase, 10 h of wall after qapctl init. The root's strong-branching firing runs inside init (490
# child solves less sb.early's, 2-4 h [e]), then the ten depth-1 firings in parallel on ten slots.
# wil50-261126's took 8.1-13.5 CPU h each at its 49-child nodes, without sb.early (its tree, Nov 29); sb.early = 2
# solved 213 of 376 children in the replay of wil50's (experiments/sb_early), so 4.6-7.7 h here [e]. The 10 h is
# that with margin, so that the dives start below depth 1: a firing still running at the pause would be done
# again inside its dives unit (the estimator has no progress file), hours on one slot. After the firings the
# fleet bounds depth 2 in minutes and goes into depth 3 (13,682 nodes in sampling_C, about 340 CPU s each under
# Cw, the anchors' median).
#
# The dives. A survivor dive costs far more than a Knuth dive, since all of a node's 40-46 children are bounded
# at each level: from a depth-3 open node, about 3.2 CPU h for its 46 children and 1 for each dive below them
# [e], by the anchors' median CPU per node at depths 3-7 (340, 250, 45, 16 and 6 s). And it needs far fewer:
# on the finished grid trees a 25% standard error took dives costing 0.3-2.3% of the tree. So the open nodes
# are sampled harder than wil50-est-261124's (2:1,3:0.6,4:0.2,5+:0.03): depth 3 at 0.15, depth 4 at 0.1,
# deeper at 0.03, each weighted 1/pi. Two dives at least per open node with survivors (QAP_EST_MIN_DIVES=2: a
# spread within each, for the interval), and 900 s a unit beyond them, which a survivor dive overruns, so mostly
# the two. With about 10,000 open nodes at depth 3 and 20,000 at depth 4, the estimator is about 1,000-1,500
# CPU h [e] and the dives 6-12 h of wall [e]; the readout's setup and dive CPU say what it was. Replayed on
# sko42-261120b (flow.py --grid law: a 5-10% solve, 5-10% of the open nodes, these dives), the whole flow read
# 0.91-1.02 of the tree's CPU at the median, 50-100% of draws within 20%, all within 2x.
#
# Six workers from the start (start.sh's c7a.12xlarge, 48 slots each: the Spot quota is 300 vCPUs since Dec 4, 288
# slots; four 64-slot workers until then), idle but ten slots during the depth-1 firings; private, 36 h at most.
# The incumbent is start.sh's default (the best known 23,386 + 2).
PROBLEM=sko49
RUN=sko49-est-261204
PARAMS=infra/phase1/recipes/sko49_d2r10_sb.par
ESTIMATE=10:900:a0.03
ESTIMATE_ENV="QAP_EST_MIN_DIVES=2 QAP_EST_SAMPLE_DEPTHS=2:1,3:0.15,4:0.1,5:0.03,6:0.03,7:0.03,8:0.03,9:0.03,10:0.03,11:0.03,12:0.03"
ESTIMATE_DECIDE=off
VISIBILITY=private
WORKERS=6
HOURS=36
