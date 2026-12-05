#!/bin/bash
# Phase 1 (README.md, "From GitHub"): let the GitHub workflow .github/workflows/phase1.yml
# collect runs with short-lived AWS credentials (OpenID Connect), so no AWS key is stored
# anywhere (launch and stop were taken out on Dec 5); and .github/workflows/phase1-readouts.yml
# read every run's readout with a read-only role and no approval (role qap-gha-readouts,
# environment aws-phase1-read; by hand since Dec 5). Run once on the laptop, signed in to AWS
# as for launch.sh and to GitHub with the gh CLI (brew install gh; gh auth login). Idempotent:
# run it again after a change to this file. The AWS part comes first; the GitHub part needs the
# repository public on GitHub Free, where a private repository's environments cannot be set.
#
#   infra/phase1/gha_setup.sh [--region eu-north-1] [--dry-run]
#
# AWS:
#   - the OIDC identity provider token.actions.githubusercontent.com (one per account);
#   - a role qap-gha-phase1 that only a job of natebrix/cognac running in the GitHub
#     environment aws-phase1 may assume, with the reads collect.sh makes and nothing else:
#     the store, the ledger, the queues' depths, the instances and the worker groups. It
#     writes nothing (the readout's --save is refused, as it always was here, so a collect
#     from GitHub reports the readout missing). Until Dec 5 it could also launch tagged
#     compute instances and terminate them (launch.sh, cleanup.sh RUN). Those went because
#     GitHub ignores the environment's reviewer in a private repository, so the workflow
#     should hold nothing that is safe only with an approval.
# GitHub (gh):
#   - the environment aws-phase1: you as required reviewer, so every run waits for your
#     approval, and only $BRANCH (main) may deploy to it;
#   - the environment secret AWS_ROLE_ARN (it holds the account number, so it is a secret);
#   - Actions logs and artifacts kept 14 days.
set -euo pipefail
REGION=eu-north-1; DRY=0
REPO=natebrix/cognac; ENVNAME=aws-phase1; ROLE=qap-gha-phase1; BRANCH=main
while [ $# -gt 0 ]; do
  case $1 in
    --region) REGION=$2; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    -h|--help) sed -n 2,27p "$0"; exit 0 ;;
    *) echo "unknown argument $1"; exit 2 ;;
  esac
done
command -v aws > /dev/null || { echo "the AWS CLI is not installed (brew install awscli)"; exit 1; }
export AWS_PAGER=""
aws() { command aws --region "$REGION" "$@"; }
change() { if [ "$DRY" = 1 ]; then echo "  [dry-run] $*" >&2; else "$@"; fi; }
say() { echo "$(date '+%H:%M:%S') $*"; }
ACCT=$(aws sts get-caller-identity --query Account --output text) || { echo "not signed in: aws sso login"; exit 1; }
# the subject a job's OIDC token carries, up to ":environment:NAME". A repository created after July 15,
# 2026 (natebrix/cognac: Dec 1) gets the immutable form, repo:OWNER@OWNER_ID/NAME@REPO_ID, and the
# name-only form (repo:OWNER/NAME, natebrix/qap's) no longer matches its tokens (github.blog changelog,
# 2026-04-23, "Immutable subject claims for GitHub Actions OIDC tokens"; Dec 2: the readouts role was
# refused under the name-only trust). From the API; QAP_GHA_SUBJECT sets it by hand
SUBJ=${QAP_GHA_SUBJECT:-$(gh api "repos/$REPO" --jq '"repo:\(.owner.login)@\(.owner.id)/\(.name)@\(.id)"' 2> /dev/null || true)}
[[ $SUBJ == repo:* ]] || { echo "cannot read $REPO's IDs with gh (gh auth login), or set QAP_GHA_SUBJECT=repo:OWNER@ID/NAME@ID"; exit 1; }
say "GitHub OIDC subject: $SUBJ:environment:..."

# --- the identity provider (AWS checks GitHub's certificate itself; the thumbprint is a formality)
PROV=arn:aws:iam::$ACCT:oidc-provider/token.actions.githubusercontent.com
if aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$PROV" > /dev/null 2>&1; then
  say "OIDC provider token.actions.githubusercontent.com: present"
else
  say "creating the OIDC provider token.actions.githubusercontent.com"
  change aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com \
    --client-id-list sts.amazonaws.com --thumbprint-list 6938fd4d98bab03faadb97b34396831e3780aea1 > /dev/null
fi

# --- the role: only jobs of $REPO in the environment $ENVNAME
TRUST="{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",
 \"Principal\":{\"Federated\":\"$PROV\"},\"Action\":\"sts:AssumeRoleWithWebIdentity\",
 \"Condition\":{\"StringEquals\":{\"token.actions.githubusercontent.com:aud\":\"sts.amazonaws.com\",
  \"token.actions.githubusercontent.com:sub\":\"$SUBJ:environment:$ENVNAME\"}}}]}"
if aws iam get-role --role-name $ROLE > /dev/null 2>&1; then
  say "role $ROLE: present; trust policy rewritten"
  change aws iam update-assume-role-policy --role-name $ROLE --policy-document "$TRUST"
else
  say "creating role $ROLE"
  change aws iam create-role --role-name $ROLE --max-session-duration 3600 \
    --description "qap phase 1 runs from GitHub Actions ($REPO, environment $ENVNAME)" \
    --assume-role-policy-document "$TRUST" > /dev/null
fi

# --- what it may do: the calls of collect.sh (and the bk.py and qapctl it runs), all reads
B="arn:aws:s3:::qap-coord-$ACCT-*"
POLICY="{\"Version\":\"2012-10-17\",\"Statement\":[
 {\"Sid\":\"Look\",\"Effect\":\"Allow\",\"Action\":[\"ec2:DescribeInstances\",\"dynamodb:ListTables\"],\"Resource\":\"*\"},
 {\"Sid\":\"Bucket\",\"Effect\":\"Allow\",\"Action\":\"s3:ListBucket\",\"Resource\":\"$B\"},
 {\"Sid\":\"ReadRuns\",\"Effect\":\"Allow\",\"Action\":\"s3:GetObject\",\"Resource\":[\"$B/runs/*\",\"$B/public/*\"]},
 {\"Sid\":\"Queues\",\"Effect\":\"Allow\",\"Action\":[\"sqs:GetQueueUrl\",\"sqs:GetQueueAttributes\"],
  \"Resource\":\"arn:aws:sqs:*:$ACCT:qap-units-*\"},
 {\"Sid\":\"Tables\",\"Effect\":\"Allow\",\"Action\":[\"dynamodb:DescribeTable\",\"dynamodb:GetItem\",\"dynamodb:Query\"],
  \"Resource\":[\"arn:aws:dynamodb:*:$ACCT:table/qap-runs\",\"arn:aws:dynamodb:*:$ACCT:table/qap-units\",
   \"arn:aws:dynamodb:*:$ACCT:table/qap-units/index/*\"]},
 {\"Sid\":\"SeeGroups\",\"Effect\":\"Allow\",\"Action\":[\"autoscaling:DescribeAutoScalingGroups\",
  \"autoscaling:DescribeScalingActivities\"],\"Resource\":\"*\"}]}"
python3 -c 'import json, sys; json.loads(sys.argv[1]); json.loads(sys.argv[2])' "$TRUST" "$POLICY" || { echo "bad policy JSON"; exit 1; }
change aws iam put-role-policy --role-name $ROLE --policy-name qap-gha-phase1 --policy-document "$POLICY"
say "role $ROLE: policy qap-gha-phase1 written (reads only: what collect.sh needs)"
ARN=arn:aws:iam::$ACCT:role/$ROLE

# --- the readouts role (.github/workflows/phase1-readouts.yml): only jobs in the environment
# aws-phase1-read, which has no reviewer, so the hourly readouts need no approval; it may read the
# coordinator's store (runs/) and ledger and nothing else: no write anywhere in AWS
RROLE=qap-gha-readouts; RENV=aws-phase1-read
RTRUST="{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",
 \"Principal\":{\"Federated\":\"$PROV\"},\"Action\":\"sts:AssumeRoleWithWebIdentity\",
 \"Condition\":{\"StringEquals\":{\"token.actions.githubusercontent.com:aud\":\"sts.amazonaws.com\",
  \"token.actions.githubusercontent.com:sub\":\"$SUBJ:environment:$RENV\"}}}]}"
RPOLICY="{\"Version\":\"2012-10-17\",\"Statement\":[
 {\"Sid\":\"Bucket\",\"Effect\":\"Allow\",\"Action\":\"s3:ListBucket\",\"Resource\":\"$B\"},
 {\"Sid\":\"ReadRuns\",\"Effect\":\"Allow\",\"Action\":\"s3:GetObject\",\"Resource\":\"$B/runs/*\"},
 {\"Sid\":\"Ledger\",\"Effect\":\"Allow\",\"Action\":[\"dynamodb:DescribeTable\",\"dynamodb:GetItem\",\"dynamodb:Query\",\"dynamodb:Scan\"],
  \"Resource\":[\"arn:aws:dynamodb:*:$ACCT:table/qap-runs\",\"arn:aws:dynamodb:*:$ACCT:table/qap-units\",
   \"arn:aws:dynamodb:*:$ACCT:table/qap-units/index/*\"]}]}"
python3 -c 'import json, sys; json.loads(sys.argv[1]); json.loads(sys.argv[2])' "$RTRUST" "$RPOLICY" || { echo "bad readouts policy JSON"; exit 1; }
if aws iam get-role --role-name $RROLE > /dev/null 2>&1; then
  say "role $RROLE: present; trust policy rewritten"
  change aws iam update-assume-role-policy --role-name $RROLE --policy-document "$RTRUST"
else
  say "creating role $RROLE"
  change aws iam create-role --role-name $RROLE --max-session-duration 3600 \
    --description "qap phase 1 readouts from GitHub Actions ($REPO, environment $RENV): read only" \
    --assume-role-policy-document "$RTRUST" > /dev/null
fi
change aws iam put-role-policy --role-name $RROLE --policy-name qap-gha-readouts --policy-document "$RPOLICY"
say "role $RROLE: policy qap-gha-readouts written (reads runs/ and the ledger; writes nothing)"
RARN=arn:aws:iam::$ACCT:role/$RROLE

# --- GitHub: the environment with you as reviewer, cognac only, the secret, 14-day logs
if ! command -v gh > /dev/null || ! gh auth status > /dev/null 2>&1; then
  echo
  echo "gh is missing or not signed in, so set these by hand on github.com/$REPO:"
  echo "  Settings > Environments > New environment '$ENVNAME': Required reviewers = you;"
  echo "    Deployment branches = Selected branches, add '$BRANCH'"
  echo "  in that environment, Environment secrets > AWS_ROLE_ARN = the ARN of role $ROLE (aws iam get-role --role-name $ROLE)"
  echo "  Settings > Actions > General > Artifact and log retention = 14 days"
  echo "  Settings > Environments > New environment '$RENV': no reviewers; Deployment branches = Selected"
  echo "    branches, add '$BRANCH' (the default branch, where the scheduled readouts run)"
  echo "  in that environment, Environment secrets > AWS_READ_ROLE_ARN = the ARN of role $RROLE"
  exit 0
fi
ME=$(gh api user --jq .id)
say "GitHub: environment $ENVNAME on $REPO, reviewer $(gh api user --jq .login), branch $BRANCH"
change gh api -X PUT "repos/$REPO/environments/$ENVNAME" --input - > /dev/null << EOF
{"reviewers":[{"type":"User","id":$ME}],"prevent_self_review":false,
 "deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}
EOF
if ! gh api "repos/$REPO/environments/$ENVNAME/deployment-branch-policies" --jq '.branch_policies[].name' 2> /dev/null | grep -qx "$BRANCH"; then
  change gh api -X POST "repos/$REPO/environments/$ENVNAME/deployment-branch-policies" -f name="$BRANCH" -f type=branch > /dev/null
fi
if [ "$DRY" = 1 ]; then echo "  [dry-run] gh secret set AWS_ROLE_ARN --env $ENVNAME --repo $REPO" >&2
else printf '%s' "$ARN" | gh secret set AWS_ROLE_ARN --env "$ENVNAME" --repo "$REPO"; fi
change gh api -X PUT "repos/$REPO/actions/permissions/artifact-and-log-retention" -F days=14 > /dev/null 2>&1 \
  || echo "set the log retention by hand: Settings > Actions > General > Artifact and log retention = 14 days"
# the readouts' environment: no reviewer (the role only reads), the default branch only (a scheduled
# workflow runs there), and the read role's ARN
say "GitHub: environment $RENV on $REPO, no reviewer, branch $BRANCH (the default branch)"
change gh api -X PUT "repos/$REPO/environments/$RENV" --input - > /dev/null << EOF
{"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}
EOF
if ! gh api "repos/$REPO/environments/$RENV/deployment-branch-policies" --jq '.branch_policies[].name' 2> /dev/null | grep -qx "$BRANCH"; then
  change gh api -X POST "repos/$REPO/environments/$RENV/deployment-branch-policies" -f name="$BRANCH" -f type=branch > /dev/null
fi
if [ "$DRY" = 1 ]; then echo "  [dry-run] gh secret set AWS_READ_ROLE_ARN --env $RENV --repo $REPO" >&2
else printf '%s' "$RARN" | gh secret set AWS_READ_ROLE_ARN --env "$RENV" --repo "$REPO"; fi
say "ready: gh workflow run phase1 --repo $REPO --ref $BRANCH -f run=nug30-live (then approve it)"
say "ready: gh workflow run phase1-readouts --repo $REPO (by hand; its schedule is off)"
