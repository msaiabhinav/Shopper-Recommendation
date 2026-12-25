# Accounts and keys

This page lists the accounts the project uses, the two keys, where each key is stored and how to
check that they work. It holds no key values. Keys are never written in this repository and
never typed in a chat.

## What a key is here

A key is a long secret text. Whoever holds it can act as the account it belongs to. That is why
each key is stored only in a place made for secrets.

| Key | What it allows | Where it is stored | Name there |
| --- | --- | --- | --- |
| Kaggle API token | Download the H&M files | GitHub repository secret | `KAGGLE_API_TOKEN` |
| Google service-account key | Create tables and run queries in BigQuery | GitHub repository secret | `GCP_SERVICE_ACCOUNT_KEY` |

A GitHub repository secret can be used by the jobs GitHub runs for this repository. Nobody can
read it back, not even the owner, and GitHub hides it in the logs.

A service account is a robot user inside the Google Cloud project. The GitHub jobs sign in as
this robot, not as a person. It has two roles and no others:

- **BigQuery Data Editor**: create and change tables.
- **BigQuery Job User**: run queries.

The Kaggle token is stored in one more place: as a network secret of the cloud machine Claude
builds on. That machine tests the SQL on a temporary copy of the files before it goes to GitHub.
A network secret is added to requests on their way to Kaggle, so the code never sees the token.

The coupon test files are public on Google Drive and need no key.

## Set it up

1. **Kaggle.** Create an account at [kaggle.com](https://www.kaggle.com). Read and accept the
   rules of the
   [H&M competition](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/rules).
   Without that, Kaggle refuses every download. Then create a token under **API** in the
   [Kaggle settings](https://www.kaggle.com/settings/api) with **Generate New Token**.
2. **Google Cloud project.** Open [BigQuery](https://console.cloud.google.com/bigquery), agree to
   the terms and click **Create project**. No card is needed to start.
3. **Service account.** Open
   [Create service account](https://console.cloud.google.com/projectselector/iam-admin/serviceaccounts/create),
   pick the project, give the account a name and add the two roles above.
4. **Its key.** Open the new account, then **Keys**, **Add key**, **Create new key**, **JSON**. A
   key file downloads. It cannot be downloaded a second time.
5. **GitHub secrets.** In the repository open **Settings**, **Secrets and variables**,
   **Actions**, **New repository secret**. Save the Kaggle token as `KAGGLE_API_TOKEN`. Save the
   whole content of the key file as `GCP_SERVICE_ACCOUNT_KEY`. Then delete the downloaded file.

## Check that the keys work

In the repository open **Actions**, choose **Check access** and click **Run workflow**. The job
is `.github/workflows/check_access.yml`. It does three things:

1. It confirms that both secrets are saved.
2. It downloads the product list, the smallest H&M table, from Kaggle. This works only when the
   token is valid and the competition rules are accepted. The file is thrown away afterwards.
3. It signs in to Google Cloud as the service account and lets dbt run one tiny query in
   BigQuery.

A green tick means both keys work. A red cross names the step that failed.

## If a key leaks or stops working

Treat a key as leaked when it shows up in a chat, a commit, a screenshot or a log. Then:

1. Delete the key where it was made: on the Kaggle settings page, or on the **Keys** tab of the
   service account.
2. Create a new one in the same place.
3. Save the new one over the old one, under the same name, in every place listed above.
4. Run **Check access** again.

`tests/test_repository_safety.py` runs with every change and fails when a file that looks like a
key or like raw data is added to the repository. It is a safety net, not a replacement for care.
