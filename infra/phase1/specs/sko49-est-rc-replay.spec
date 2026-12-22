# Restore the interrupted draws. Leave the original paused and both archives separate.
# Same solver, params, inputs, incumbent and sampling design as sko49-est-rc-dives.
PROBLEM=sko49
RUN=sko49-est-rc-replay
FROM=sko49-est-rc
DIVES=900:a0.03
REPLAY_DIVES=sko49-est-rc-dives
ESTIMATE_ENV="QAP_EST_MIN_DIVES=2 QAP_EST_SAMPLE_DEPTHS=2:1,3:0.15,4:0.25,5:0.03,6:0.03,7:0.03,8:0.03,9:0.03,10:0.03,11:0.03,12:0.03"
VISIBILITY=private
WORKERS=2
WORKER_TYPE=c7a.12xlarge
WORKER_TYPES=c7a.12xlarge,m7a.12xlarge,r7a.12xlarge
WORKER_SLOTS=48
MARKET=spot
COORD_TYPE=c7a.2xlarge
COORD_SLOTS=7
HOURS=60
