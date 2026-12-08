#!/bin/bash
# The run monitor (infra/monitor/README.md) in AWS: set it up, update it, test it, take it down. Run on
# the laptop, signed in to AWS (aws sso login), from the repository. It is idempotent: run it again
# after changing monitor.py to deploy the new code.
#
#   infra/monitor/setup.sh --email ADDRESS [--region R] [--yes]   set up, or update (ADDRESS: the first time)
#   infra/monitor/setup.sh --test       one check now, with the summary emailed whatever it finds
#   infra/monitor/setup.sh --status     what is there: subscriptions, schedule, alarms, the runs it watches
#   infra/monitor/setup.sh --remove     take it all down
#
# It creates, each named qap-run-monitor (the alarms -errors and -silent):
#   - an SNS topic with ADDRESS subscribed: AWS emails a link to confirm, and nothing arrives until
#     it is clicked;
#   - an IAM role for the function: read public/runs/ in the run bucket, read and write monitor/
#     (its memory between checks, monitor/state.json), list the bucket (without it S3 answers a
#     missing object with "access denied", and the first check could not tell a new state from a
#     refused one), publish to the topic, write its log;
#   - the Lambda function: monitor.py, Python 3.13, 60 s, 256 MB, the bucket and the topic in its
#     environment, its log kept 30 days;
#   - an EventBridge rule that runs it every 5 minutes;
#   - two CloudWatch alarms to the topic: the function failing two checks in a row (-errors), and no
#     check in 15 minutes (-silent: the schedule gone or disabled).
# Cost: the function and the rule within the free tiers (8,640 checks a month); $0.20 a month for
# the two alarms. The account number is read from the session, never written here.
set -euo pipefail
NAME=qap-run-monitor; REGION=eu-north-1; EMAIL=""; MODE=setup; YES=0
while [ $# -gt 0 ]; do
  case $1 in
    --email) EMAIL=$2; shift 2 ;;
    --region) REGION=$2; shift 2 ;;
    --yes) YES=1; shift ;;
    --test) MODE=test; shift ;;
    --status) MODE=status; shift ;;
    --remove) MODE=remove; shift ;;
    -h|--help) sed -n 2,24p "$0"; exit 0 ;;
    *) echo "unknown argument $1 (--help)"; exit 2 ;;
  esac
done
D=$(cd "$(dirname "$0")" && pwd)
command -v aws > /dev/null || { echo "the AWS CLI is not installed (brew install awscli)"; exit 1; }
export AWS_PAGER=""
aws() { command aws --region "$REGION" "$@"; }
say() { echo "$(date '+%H:%M:%S') $*"; }
confirm() { [ "$YES" = 1 ] && return 0; read -r -p "$1 [y/N] " a; [ "$a" = y ] || [ "$a" = Y ]; }

ACCT=$(aws sts get-caller-identity --query Account --output text) || { echo "not signed in: aws sso login"; exit 1; }
B=qap-coord-$ACCT-$REGION
TOPIC_ARN=arn:aws:sns:$REGION:$ACCT:$NAME
LOG=/aws/lambda/$NAME
have_fn() { aws lambda get-function --function-name $NAME > /dev/null 2>&1; }

invoke() {   # invoke PAYLOAD: one check now; prints what it returned
  local out bin=()
  out=$(mktemp)
  case $(command aws --version 2>&1) in aws-cli/1.*) ;; *) bin=(--cli-binary-format raw-in-base64-out) ;; esac
  local err
  err=$(aws lambda invoke --function-name $NAME ${bin[@]+"${bin[@]}"} --payload "$1" --query FunctionError --output text "$out")
  echo "returned: $(cat "$out")"
  rm -f "$out"
  if [ "$err" != None ] && [ -n "$err" ]; then
    echo "the function failed ($err): its log is $LOG (aws logs tail $LOG --since 10m --region $REGION)"
    return 1
  fi
}

status() {
  echo "subscriptions to $NAME:"
  aws sns list-subscriptions-by-topic --topic-arn "$TOPIC_ARN" \
    --query 'Subscriptions[].[Protocol,Endpoint,SubscriptionArn]' --output text 2>/dev/null | sed 's/^/  /' \
    || echo "  (no topic)"
  echo "schedule: $(aws events describe-rule --name $NAME --query '[ScheduleExpression,State]' --output text 2>/dev/null || echo none)"
  echo "function: $(aws lambda get-function --function-name $NAME --query 'Configuration.[Runtime,LastModified,State]' --output text 2>/dev/null || echo none)"
  echo "alarms:"
  aws cloudwatch describe-alarms --alarm-name-prefix $NAME --query 'MetricAlarms[].[AlarmName,StateValue]' --output text \
    | sed 's/^/  /' || true
  echo "the runs it watches (s3://$B/monitor/state.json):"
  local st
  st=$(aws s3 cp "s3://$B/monitor/state.json" - 2> /dev/null || true)
  [ -n "$st" ] || { echo "  (no state yet: no check has run)"; return 0; }
  echo "$st" | python3 -c '
import json, sys
s = json.load(sys.stdin)
for run, e in sorted(s.get("runs", {}).items()):
    print(f"  {run}: " + ("; ".join(p["text"] for p in e.get("open", {}).values()) or "no problem open"))
start = {r: b for r, b in s.get("boots", {}).items() if not b.get("published") and not b.get("ended")}
for run, b in sorted(start.items()):
    print(f"  {run}: starting, no status yet (monitor/boot/): "
          + ("; ".join(p["text"] for p in b.get("open", {}).values()) or "no problem open"))
if not s.get("runs") and not start:
    print("  (none)")'
}

case $MODE in
  status) status; exit 0 ;;
  test)
    have_fn || { echo "no function $NAME: run setup.sh --email ADDRESS first"; exit 1; }
    say "one check now, the summary emailed whatever it finds"
    invoke '{"summary": true}'
    say "an email should arrive within a minute (if the subscription is confirmed)"
    exit 0 ;;
  remove)
    confirm "Remove the run monitor ($NAME: the topic and its subscriptions, the function, the schedule, the alarms, the role, s3://$B/monitor/)?" || exit 1
    aws events remove-targets --rule $NAME --ids 1 > /dev/null 2>&1 || true
    aws events delete-rule --name $NAME 2> /dev/null && say "deleted the schedule" || true
    aws lambda delete-function --function-name $NAME > /dev/null 2>&1 && say "deleted the function" || true
    aws logs delete-log-group --log-group-name $LOG 2> /dev/null && say "deleted its log" || true
    aws cloudwatch delete-alarms --alarm-names $NAME-errors $NAME-silent && say "deleted the alarms" || true
    aws iam delete-role-policy --role-name $NAME --policy-name $NAME 2> /dev/null || true
    aws iam delete-role --role-name $NAME 2> /dev/null && say "deleted the role" || true
    aws sns delete-topic --topic-arn "$TOPIC_ARN" && say "deleted the topic" || true
    aws s3 rm "s3://$B/monitor/state.json" > /dev/null 2>&1 && say "deleted its state" || true
    exit 0 ;;
esac

# ---------------------------------------------------------------- set up, or update
aws s3api head-bucket --bucket "$B" > /dev/null 2>&1 || { echo "no bucket $B in $REGION: no runs have been launched there"; exit 1; }
SUBS=$(aws sns list-subscriptions-by-topic --topic-arn "$TOPIC_ARN" --query 'Subscriptions[].Endpoint' --output text 2> /dev/null || true)
[ -n "$EMAIL" ] || [ -n "$SUBS" ] || { echo "the first time, --email ADDRESS: where the alerts go"; exit 2; }
echo "The run monitor in $REGION: every 5 minutes, the live runs in s3://$B/public/runs/,"
echo "emailing through the SNS topic $NAME${EMAIL:+ to $EMAIL}${SUBS:+ (subscribed now: $SUBS)}."
have_fn && echo "The function exists: its code and settings are updated." || echo "Nothing exists yet: all of it is created."
confirm "Go on?" || exit 1

# --- the topic, and the email subscribed to it
TOPIC_ARN=$(aws sns create-topic --name $NAME --query TopicArn --output text)
if [ -n "$EMAIL" ]; then
  SUB=$(aws sns list-subscriptions-by-topic --topic-arn "$TOPIC_ARN" \
    --query "Subscriptions[?Endpoint=='$EMAIL'].SubscriptionArn | [0]" --output text)
  if [ "$SUB" = None ] || [ -z "$SUB" ]; then
    aws sns subscribe --topic-arn "$TOPIC_ARN" --protocol email --notification-endpoint "$EMAIL" > /dev/null
    say "subscribed $EMAIL: AWS has emailed it a link, \"Confirm subscription\". Nothing arrives until it is clicked."
  elif [ "$SUB" = PendingConfirmation ]; then
    say "$EMAIL is subscribed but not confirmed: click the link in AWS's email (SNS, \"Subscription Confirmation\")"
  else
    say "$EMAIL is subscribed and confirmed"
  fi
fi

# --- the role
TRUST='{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}'
if ! aws iam get-role --role-name $NAME > /dev/null 2>&1; then
  say "creating the role $NAME"
  aws iam create-role --role-name $NAME --assume-role-policy-document "$TRUST" \
    --description "the qap run monitor (infra/monitor): read the public run status, email through SNS" > /dev/null
fi
ROLE_ARN=$(aws iam get-role --role-name $NAME --query Role.Arn --output text)
POLICY=$(cat << EOF
{"Version": "2012-10-17", "Statement": [
 {"Sid": "ReadPublicStatus", "Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::$B/public/runs/*"},
 {"Sid": "State", "Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"], "Resource": "arn:aws:s3:::$B/monitor/*"},
 {"Sid": "MissingReadsAsMissing", "Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::$B"},
 {"Sid": "Email", "Effect": "Allow", "Action": "sns:Publish", "Resource": "$TOPIC_ARN"},
 {"Sid": "Log", "Effect": "Allow", "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
  "Resource": "arn:aws:logs:$REGION:$ACCT:log-group:$LOG:*"}
]}
EOF
)
aws iam put-role-policy --role-name $NAME --policy-name $NAME --policy-document "$POLICY"

# --- its log, kept 30 days
aws logs create-log-group --log-group-name $LOG 2> /dev/null || true
aws logs put-retention-policy --log-group-name $LOG --retention-in-days 30

# --- the function
ZIP=$(mktemp -d)/monitor.zip
python3 -c 'import sys, zipfile; z = zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED); z.write(sys.argv[2], "monitor.py"); z.close()' \
  "$ZIP" "$D/monitor.py"
ENVJSON="{\"Variables\":{\"BUCKET\":\"$B\",\"TOPIC_ARN\":\"$TOPIC_ARN\"}}"
CONF=(--role "$ROLE_ARN" --handler monitor.handler --runtime python3.13 --timeout 60 --memory-size 256
      --environment "$ENVJSON" --description "the qap run monitor (infra/monitor/monitor.py)")
COMMIT=$(git -C "$D" rev-parse --short HEAD 2> /dev/null || echo "?")
if have_fn; then
  say "updating the function's code (monitor.py at $COMMIT) and settings"
  aws lambda update-function-code --function-name $NAME --zip-file "fileb://$ZIP" > /dev/null
  aws lambda wait function-updated --function-name $NAME
  aws lambda update-function-configuration --function-name $NAME "${CONF[@]}" > /dev/null
  aws lambda wait function-updated --function-name $NAME
else
  say "creating the function (monitor.py at $COMMIT)"
  for i in 1 2 3 4 5 6 7 8 9 10; do    # a new role takes a few seconds to be usable by Lambda
    aws lambda create-function --function-name $NAME --zip-file "fileb://$ZIP" "${CONF[@]}" > /dev/null 2> "$ZIP.err" && break
    grep -Eq "cannot be assumed|InvalidParameterValue" "$ZIP.err" && [ $i -lt 10 ] || { cat "$ZIP.err"; exit 1; }
    sleep 6
  done
  aws lambda wait function-active --function-name $NAME
fi
FN_ARN=$(aws lambda get-function --function-name $NAME --query Configuration.FunctionArn --output text)
rm -rf "$(dirname "$ZIP")"

# --- one check now: it must work before it is scheduled
say "one check now"
invoke '{}' || { echo "not scheduled: fix the function first"; exit 1; }

# --- every 5 minutes
RULE_ARN=$(aws events put-rule --name $NAME --schedule-expression "rate(5 minutes)" --state ENABLED \
  --description "the qap run monitor (infra/monitor)" --query RuleArn --output text)
if ! aws lambda get-policy --function-name $NAME --query Policy --output text 2> /dev/null | grep -q "$NAME-schedule"; then
  aws lambda add-permission --function-name $NAME --statement-id $NAME-schedule --action lambda:InvokeFunction \
    --principal events.amazonaws.com --source-arn "$RULE_ARN" > /dev/null
fi
aws events put-targets --rule $NAME --targets "Id=1,Arn=$FN_ARN" > /dev/null
say "scheduled every 5 minutes"

# --- the monitor's own alarms
aws cloudwatch put-metric-alarm --alarm-name $NAME-errors \
  --alarm-description "the qap run monitor failed two checks in a row: aws logs tail $LOG --since 1h --region $REGION" \
  --namespace AWS/Lambda --metric-name Errors --dimensions Name=FunctionName,Value=$NAME --statistic Sum \
  --period 300 --evaluation-periods 2 --datapoints-to-alarm 2 --threshold 1 --comparison-operator GreaterThanOrEqualToThreshold \
  --treat-missing-data notBreaching --alarm-actions "$TOPIC_ARN" --ok-actions "$TOPIC_ARN"
aws cloudwatch put-metric-alarm --alarm-name $NAME-silent \
  --alarm-description "the qap run monitor has not run for 15 minutes: its schedule (EventBridge rule $NAME) is gone or disabled" \
  --namespace AWS/Lambda --metric-name Invocations --dimensions Name=FunctionName,Value=$NAME --statistic Sum \
  --period 900 --evaluation-periods 1 --threshold 1 --comparison-operator LessThanThreshold \
  --treat-missing-data breaching --alarm-actions "$TOPIC_ARN" --ok-actions "$TOPIC_ARN"
say "alarms $NAME-errors and $NAME-silent"
echo
status
echo
echo "Done. To see an email now: infra/monitor/setup.sh --test"
