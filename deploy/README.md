# Deploying on AWS Lambda

The app (API, web page and test cases) is one container image. On AWS:

- **ECR** stores the image.
- **Lambda** runs it when a request comes in, and stops it when idle: no cost
  while nobody uses it. The [Lambda Web Adapter](https://github.com/awslabs/aws-lambda-web-adapter),
  copied into the image by the `Dockerfile`, passes requests to the FastAPI server unchanged.
- A **function URL** gives it a public HTTPS address.
- **Parameter Store** holds the Anthropic API key, encrypted. It is never in the image or the repo.

Everything is defined in `template.yaml` (AWS SAM), so the whole setup is created,
updated and removed with a few commands.

Why Lambda: a demo gets a few visits a day, and Lambda costs nothing while idle
(well inside the free tier at this volume). The trade-offs: the first request after
a quiet period waits for the container to start (a cold start), and a request can
carry at most 6 MB, so uploads are limited to 2 MB per PDF. With steady traffic,
the same image would move to ECS, which has neither limit.

## What you need

- **Docker Desktop**, running (SAM uses it to build the image)
- **AWS CLI v2**, signed in to your account (`aws configure` or `aws configure sso`)
  with permission to create CloudFormation stacks, Lambda functions, IAM roles and ECR repositories
- **AWS SAM CLI, recent version.** Since October 2025 a public function URL needs two
  permissions; current SAM versions create both. Check with `sam --version`.

All commands below are for PowerShell, run from the repository root. The region is
`ca-central-1`; change it everywhere if you use another.

## 1. Optional: test the image locally

```powershell
docker build -t tradedocchecker .
docker run --rm -p 8080:8080 --env-file .env tradedocchecker
```

Open http://localhost:8080. This is the same image Lambda will run.

## 2. Store the API key in Parameter Store

Easiest without leaving the key in your shell history: in the AWS console, open
**Systems Manager → Parameter Store → Create parameter**:

- Name: `/tradedocchecker/anthropic-api-key`
- Type: **SecureString** (default KMS key)
- Value: your Anthropic API key

Or with the CLI (PowerShell 7, the key is typed in hidden):

```powershell
$key = Read-Host "Anthropic API key" -MaskInput
aws ssm put-parameter --name /tradedocchecker/anthropic-api-key --type SecureString --value $key --region ca-central-1
Remove-Variable key
```

A separate API key for the deployment is a good idea: you can see its usage on its
own in the Anthropic Console and revoke it without touching your local one.

## 3. Build and deploy

```powershell
sam build --template-file deploy/template.yaml
sam deploy --guided
```

Answers for `--guided` (the first time only; they are saved to `samconfig.toml`,
which is git-ignored):

| Question | Answer |
|---|---|
| Stack name | `tradedocchecker` |
| AWS Region | `ca-central-1` |
| Parameter AccessCode | a code of 6+ characters; you give it to the people who should be able to run checks |
| Parameter ApiKeyParameterName | press Enter (`/tradedocchecker/anthropic-api-key`) |
| Parameter MaxConcurrency | `2` limits it to two checks at once. Use `0` if the deploy fails with an error about reserved concurrency (new accounts often have a low quota) |
| Confirm changes before deploy | `y` |
| Allow SAM CLI IAM role creation | `y` |
| CheckerFunction Function Url has no authentication. Is this okay? | `y` (the access code protects the checks) |
| Save arguments to configuration file | `y` |
| Create managed ECR repositories for all functions | `y` |

When it finishes, the output **AppUrl** is the app's public address.

## 4. Check it works

1. Open the AppUrl. The first load can take several seconds (cold start).
2. Run a test case with the access code: case_002 should report ISSUES FOUND.
3. Run a scanned case, e.g. case_034: the invoice card should say the quotes were checked with OCR.
4. Watch the logs (one JSON line per check: verdict, cost, time; never document contents):

```powershell
sam logs --stack-name tradedocchecker --region ca-central-1 --tail
```

## Updating and removing

After code changes:

```powershell
sam build --template-file deploy/template.yaml
sam deploy
```

To remove everything the template created (the function, its URL, role and logs):

```powershell
sam delete --stack-name tradedocchecker --region ca-central-1
aws ssm delete-parameter --name /tradedocchecker/anthropic-api-key --region ca-central-1
```

## Troubleshooting

- **The URL answers 403 Forbidden:** the function is missing one of the two public URL
  permissions, usually because of an older SAM CLI. Update SAM and deploy again. See
  [Control access to Lambda function URLs](https://docs.aws.amazon.com/lambda/latest/dg/urls-auth.html).
- **"The server's Anthropic API key is missing or invalid":** check the parameter's name
  and region, and that its value is a valid key.
- **Deploy fails about reserved concurrency:** deploy again with `MaxConcurrency` set to `0`
  (`sam deploy --parameter-overrides MaxConcurrency=0`, plus the other parameters).
- **Building on an ARM computer** (Apple Silicon, Windows on ARM): the template targets
  `x86_64`. Docker can build it with emulation (slower), or change `Architectures` to `[arm64]`.

## Cost

At demo traffic, about $1 a month or less: Lambda stays inside the free tier (a check
uses roughly 30 GB-seconds), the image storage in ECR is a few cents, Parameter Store
standard parameters are free, and logs are kept for 14 days. Each check also costs about
$0.002 in Claude API calls on the default model. Check current AWS pricing for your region.

Protection against misuse, in layers: the access code, the concurrency limit, the
spending limit you set in the Anthropic Console, and the low cost per check.
