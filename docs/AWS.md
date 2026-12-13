# Verify Relay privately with AWS CodeBuild

**Goal.** Optionally reproduce the [successful local Docker verification](../evaluation/docker.txt) on AWS. Build the Docker image once, run the tests, exercise a repair and verify persistence after a restart. This does not publish a website, push an image, or require a live AI key. You can do everything from the AWS console. Do not send anyone your AWS password, access keys or MFA codes.

## 1. Check eligibility first

Open [AWS Billing and Cost Management](https://console.aws.amazon.com/billing/home). Check **Free Tier** for current usage and **Credits** for your balance and expiry. Some newer accounts show the expiry in the account settings portal. A previous twelve-month offer does not establish your current balance. The [AWS Free Tier FAQ](https://aws.amazon.com/free/faqs/) describes the current plan. See [tracking usage](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/tracking-free-tier-usage.html).

[CodeBuild pricing](https://aws.amazon.com/codebuild/pricing/) lists 100 eligible small on-demand EC2 build minutes per month. A ten-minute build at the published example rate of $0.005 per minute costs about $0.05 before allowances. Storage, requests, transfers and tax may be additional. A ten-minute timeout is not a guaranteed spending cap. If the console asks you to upgrade your account, or you require zero charges and cannot confirm coverage, stop here. A cloud build is optional for this assignment.

## 2. Prepare the private source

1. From the repository root, run `python tools/package_build.py`. It packages 21 selected files into `../relay-submission/relay-codebuild.zip` in a sibling directory. Upload only this generated archive. Keep the full project, Git bundle and case data on your computer.
2. Select **US East (N. Virginia)** in [S3](https://console.aws.amazon.com/s3/home?region=us-east-1). Create a new general-purpose bucket with a globally unique name like `relay-check-<random-suffix>`. Leave Block all public access on, ACLs disabled, versioning off and default server-side encryption enabled.
3. Upload the ZIP as one object at the bucket root. Keep it compressed. The ZIP contains `buildspec.yml` and `Dockerfile` directly at the root. No role files, credentials, history, video or customer records are included.

## 3. Configure the build project

In [CodeBuild](https://console.aws.amazon.com/codesuite/codebuild/projects?region=us-east-1) select **Build projects** and **Create build project**. Check the [official project settings](https://docs.aws.amazon.com/codebuild/latest/userguide/create-project.html) if your console differs.

| Setting | Selection |
| --- | --- |
| Project | `relay-check`, private, regular build project |
| Source | Amazon S3, the new bucket, object key `relay-codebuild.zip` |
| Environment | On-demand EC2, Linux x86, managed Ubuntu image `aws/codebuild/standard:7.0`, latest version |
| Compute | Small, `BUILD_GENERAL1_SMALL`. Avoid reserved capacity and the persistent Docker image server |
| Docker | Enable **Privileged** for this trusted, one-off Docker build. Leave VPC unset |
| Service role | New role dedicated to this project. Review generated permissions and keep the role name for cleanup |
| Timeout | 10 minutes under additional configuration. Leave retries off |
| Buildspec | Use a buildspec file, default `buildspec.yml` |
| Artifacts and cache | No artifacts, no cache |
| Logs | Enable S3 logs in the same bucket, prefix `logs`. Keep encryption on. Disable CloudWatch logs for this single run |
| Environment variables | None. No Gemini or AWS access keys |

The build role needs to read the source and write the logs. If denied, inspect the error and project role instead of granting administrator access. Use only this trusted source with Docker privileges. Do not connect an untrusted fork or webhook.

## 4. Run once and save evidence

Choose **Create build project**, then **Start build** once. Wait for **Succeeded**. Download the build log from the private bucket's `logs` prefix and check for these results.

- The same 23-test suite completes with `OK` on the build host and again inside the image.
- Both offline reports run. The current expected results are 20/20 and 24/25.
- The image builds, a requester merge is denied, an engineer merge passes and saved evidence survives a container restart.
- The final success marker is `RELAY_CONTAINER_OK: health, authorization, Git repair and restart passed.`

Keep a screenshot of the status and a redacted copy of the log. Hide account IDs, role ARNs, bucket names, credentials and personal information before sharing. A successful CodeBuild run verifies the container. It does not host Relay or test Gemini.

## 5. Troubleshoot and clean up

- If the source download or buildspec lookup fails, check the ZIP name, region, IAM permissions and root paths.
- If Docker cannot connect, verify the managed Linux environment and Docker settings. If an image pull fails, inspect the registry error. Check costs before retrying.
- After the build is complete and the evidence is saved, delete only the temporary CodeBuild project, then its dedicated IAM role and any unused policy created solely for this run. Empty and delete only the new S3 bucket. If you enabled CloudWatch logs, remove only the log group created for this project after saving the evidence.
- Recheck Billing after usage updates. Do not delete shared resources or an existing role.

## Separate Gemini check

On your own computer run `start-live.cmd` or `python launch.py --live --open`. Use a [Gemini API key](https://ai.google.dev/gemini-api/docs/api-key) for an eligible free-tier project. Enter it only in the private terminal prompt. A successful check reports the model, token count and a sample classification. A failed check exits before startup. The AWS test never needs this key.
