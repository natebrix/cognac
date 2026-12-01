#!/bin/bash
# Relaunch a run's coordinating instance and keep its workers, from the laptop (Dec 1, after
# wil50-261126's coordinator was fixed mid-run: docs/coordinator_throughput.md). The coordinating
# instance's exit handler (node.sh, finish) sets the run's worker group to 0 when it ends, terminated
# included, unless it was draining. EC2 Auto Scaling never terminates an instance protected from
# scale-in when the group's size drops, so the workers are protected first:
#
#   1. the checks: the AWS session, the run's coordinating instance, its worker group and their
#      instances, and the commit the new coordinator will build (this checkout's HEAD; start.sh
#      checks that it is on origin);
#   2. every instance in the group protected from scale-in, and checked;
#   3. the coordinating instance terminated and waited for; the workers checked again (the group's
#      size is 0 now, its instances still there);
#   4. start.sh PROBLEM --run RUN: it finds the run with no instance coordinating it and resumes it.
#      Its defaults for a resume: the instances the group has, the limit the run was launched with;
#   5. the new coordinator's steps (its out.tgz, every minute, up to 40 minutes) until it runs, and
#      the group back at its size;
#   6. the protection removed, the group's size checked against its instances.
#
# Whatever is not as expected stops it, and it says what state it left. The workers stay protected
# then: they go on with their units, and a coordinator launched later finds them
# (relaunch.sh RUN --after-start does steps 5 and 6 for a start.sh run by hand).
#
#   infra/phase1/relaunch.sh RUN [--problem P] [--profile P] [--region eu-north-1] [--after-start] [--dry-run]
#
#   --problem P    the QAPLIB name, if RUN does not start with it (default: RUN up to its first -)
#   --after-start  steps 5 and 6 only
#   --dry-run      the checks; the changes printed, none made
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
R=$(cd "$D/../.." && pwd)
RUN=""; PROB=""; REGION=eu-north-1; DRY=0; AFTER=0; PROFILE=""
while [ $# -gt 0 ]; do
  case $1 in
    --problem) PROB=$2; shift 2 ;;
    --profile) PROFILE=$2; export AWS_PROFILE=$2; shift 2 ;;
    --region) REGION=$2; shift 2 ;;
    --after-start) AFTER=1; shift ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) awk 'NR > 1 && /^set /{exit} NR > 1' "$0"; exit 0 ;;
    -*) echo "unknown argument $1"; exit 2 ;;
    *) [ -z "$RUN" ] || { echo "one RUN only ($RUN, $1)"; exit 2; }; RUN=$1; shift ;;
  esac
done
[ -n "$RUN" ] || { awk 'NR > 1 && /^set /{exit} NR > 1' "$0"; exit 2; }
[[ $RUN =~ ^[A-Za-z0-9_-]{1,60}$ ]] || { echo "$RUN is not a run name"; exit 2; }
PROB=${PROB:-${RUN%%-*}}
export AWS_DEFAULT_REGION=$REGION AWS_PAGER=""
cd "$R"
G=qap-$RUN

say() { echo "$(date +%H:%M:%S) $*"; }
do_() {   # do_ CMD...: run it, or with --dry-run print it
  if [ "$DRY" = 1 ]; then echo "  [dry-run] $*"; else "$@"; fi
}
coordinators() {
  aws ec2 describe-instances --filters "Name=tag:qap-phase1,Values=$RUN" Name=tag:qap-role,Values=all \
    Name=instance-state-name,Values=pending,running --query 'Reservations[].Instances[].InstanceId' --output text
}
members() {   # the group's instances: ID STATE PROTECTED, one a line
  aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$G" \
    --query 'AutoScalingGroups[0].Instances[].[InstanceId,LifecycleState,ProtectedFromScaleIn]' --output text
}
group_size() {   # DESIRED INSTANCES
  aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$G" \
    --query 'AutoScalingGroups[0].[DesiredCapacity,length(Instances)]' --output text
}
protect() {   # protect yes|no: every instance in the group
  local ids flag=--protected-from-scale-in
  [ "$1" = no ] && flag=--no-protected-from-scale-in
  ids=$(members | awk '{print $1}')
  [ -n "$ids" ] || return 0
  do_ aws autoscaling set-instance-protection --auto-scaling-group-name "$G" $flag --instance-ids $ids
}
unprotected() {   # the number of the group's instances not protected
  members | awk '$3 != "True"' | wc -l | tr -d ' '
}
stop_here() {   # stop_here WHY [untouched]: stop, saying what state the run is in
  say "STOPPED: $1"
  say "the group's instances: $(members | awk '{printf "%s %s protected=%s; ", $1, $2, $3}')"
  say "group size and instances: $(group_size)"
  if [ "${2:-}" = untouched ]; then
    echo "The coordinator was not touched: the run goes on as before. Take off any protection that did take:"
    echo "  aws autoscaling set-instance-protection --auto-scaling-group-name $G --no-protected-from-scale-in --instance-ids $(members | awk '{printf "%s ", $1}')"
  else
    echo "The workers stay protected and go on with their units. Start a coordinator with"
    echo "  infra/phase1/start.sh $PROB --run $RUN"
    echo "then: infra/phase1/relaunch.sh $RUN --after-start (watches it, then removes the protection)."
  fi
  exit 1
}

# --- 1. the checks
ACCT=$(aws sts get-caller-identity --query Account --output text 2> /dev/null) \
  || { echo "no AWS session: aws sso login${PROFILE:+ --profile $PROFILE}, then run this again"; exit 1; }
B=qap-coord-$ACCT-$REGION   # never printed: the bucket's name holds the account number
[ "$(aws autoscaling describe-auto-scaling-groups --auto-scaling-group-names "$G" \
      --query 'length(AutoScalingGroups)' --output text)" = 1 ] \
  || { echo "no worker group $G: a run from before worker groups (start.sh $PROB adds to it)"; exit 1; }
if [ "$AFTER" = 0 ]; then
  C=$(coordinators)
  set -- $C
  [ $# -le 1 ] || { echo "$# instances coordinate $RUN ($C): look at them first (collect.sh $RUN)"; exit 1; }
  say "run $RUN: coordinating instance ${C:-none}; worker group $G (size and instances: $(group_size))"
  members | sed 's/^/  /'
  COMMIT=$(git rev-parse --short HEAD); BRANCH=$(git rev-parse --abbrev-ref HEAD)
  say "the new coordinator builds $COMMIT ($BRANCH, this checkout's HEAD)"
  git diff --quiet HEAD -- coord latest infra/phase1 || say "note: uncommitted changes under coord/, latest/ or infra/phase1/: the instance builds $COMMIT, not them"
  if [ "$DRY" != 1 ]; then
    read -r -p "Protect the workers, terminate ${C:-no instance}, and relaunch the coordinator on $COMMIT? [y/N]: " ok
    [ "$ok" = y ] || [ "$ok" = Y ] || { echo "nothing done"; exit 0; }
  fi

  # --- 2. protect the workers, and check
  say "2. protecting the group's instances from scale-in"
  protect yes
  if [ "$DRY" != 1 ]; then
    [ "$(unprotected)" = 0 ] || stop_here "$(unprotected) of the group's instances are not protected" untouched
    say "all $(members | wc -l | tr -d ' ') protected"
  fi
  HAD=$(members | wc -l | tr -d ' ')

  # --- 3. terminate the coordinating instance; the workers must stay
  if [ -n "$C" ]; then
    say "3. terminating $C (its exit handler sets the group's size to 0; the protected workers stay)"
    if [ "$DRY" = 1 ]; then echo "  [dry-run] aws ec2 terminate-instances --instance-ids $C"
    else aws ec2 terminate-instances --instance-ids "$C" > /dev/null; fi
    do_ aws ec2 wait instance-terminated --instance-ids "$C"
    if [ "$DRY" != 1 ]; then
      sleep 20
      read -r DES NOW <<< "$(group_size)"
      say "$C terminated; the group: size $DES, $NOW instances"
      [ "$NOW" -ge "$HAD" ] || stop_here "the group had $HAD instances and has $NOW"
    fi
  fi

  # --- 4. start.sh resumes the run
  say "4. infra/phase1/start.sh $PROB --run $RUN: Enter takes its defaults (run $RUN, the group's instances, the run's limit)"
  if [ "$DRY" = 1 ]; then
    echo "  [dry-run] $D/start.sh $PROB --run $RUN --region $REGION${PROFILE:+ --profile $PROFILE}"
    exit 0
  fi
  "$D/start.sh" "$PROB" --run "$RUN" --region "$REGION" ${PROFILE:+--profile "$PROFILE"} \
    || stop_here "start.sh did not finish"
fi

# --- 5. the new coordinator's steps, until it runs
C=""
for i in $(seq 1 10); do C=$(coordinators); [ -n "$C" ] && break; sleep 30; done
[ -n "$C" ] || stop_here "no instance coordinates $RUN"
say "5. watching $C's steps (every minute, up to 40 minutes): build, gates, resume"
seen=0; up=0
for i in $(seq 1 40); do
  steps=$(aws s3 cp "s3://$B/runs/$RUN/hosts/$C/out.tgz" - 2> /dev/null | tar xzO out/steps.txt 2> /dev/null || true)
  n=$(printf '%s\n' "$steps" | grep -c . || true)
  [ "$n" -gt "$seen" ] && { printf '%s\n' "$steps" | tail -n $((n - seen)) | sed 's/^/  /'; seen=$n; }
  if printf '%s\n' "$steps" | grep -q -E 'FAILED|a gate failed|stopping|stopped:'; then
    stop_here "$C did not start the run (its steps above; collect.sh $RUN for its logs)"
  fi
  if printf '%s\n' "$steps" | grep -q 'coordinator and worker (.*) running'; then up=1; break; fi
  sleep 60
done
[ "$up" = 1 ] || stop_here "$C is not running the run after 40 minutes"

# --- 6. the group back at its size: then the protection goes
read -r DES NOW <<< "$(group_size)"
say "6. the group: size $DES, $NOW instances"
if [ "$DES" -lt "$NOW" ]; then
  read -r -p "The group's size ($DES) is below its instances ($NOW): removing the protection ends $((NOW - DES)) of them. Go on? [y/N]: " ok
  [ "$ok" = y ] || [ "$ok" = Y ] || stop_here "the group's size is $DES with $NOW instances"
fi
protect no
read -r DES NOW <<< "$(group_size)"
say "done: $C coordinates $RUN; the group: size $DES, $NOW instances, none protected ($(unprotected) unprotected)"
echo "The run's page shows its next status within about 5 minutes of the coordinator's first merge round."
