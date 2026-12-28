# Accounts, keys and billing

This page lists the accounts the project uses, the two keys, where each key is stored, how
billing is set up in Google Cloud and how to check that it all works. It holds no key values.
Keys are never written in this repository and never typed in a chat.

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

The voucher test needs no key: its archive is a public file on GitHub, and the job "Load the
voucher test" fetches it with a plain request. [data_card.md](data_card.md) has the details.

## Billing in Google Cloud

BigQuery can be used without a payment card. Google calls that mode the sandbox. It is too small
for this project. [Google's page about the sandbox](https://docs.cloud.google.com/bigquery/docs/sandbox)
gives the two reasons:

- Every table deletes itself after 60 days.
- Only 10 GiB can ever be stored, and deleting data does not give that space back. The purchases
  table alone takes 3.4 GiB.

So on 24 Dec 2026 the owner decided to add a payment card. A card creates a billing account.
BigQuery leaves the sandbox once the project is linked to that billing account.

The plan is still a bill of $0:

- Each month the first 10 GiB of storage and the first 1 TiB of queries are free
  ([BigQuery prices](https://cloud.google.com/bigquery/pricing)). This free allowance has no end
  date. The project is built to stay under both figures.
- A new Google Cloud customer also gets a free trial: 90 days and $300 of credit. Google does not
  charge the card during the trial. To keep the project after the trial, the owner has to
  activate the full account before the 90 days end. Otherwise Google closes the billing account
  and stops the project. If the account is still not activated 30 days after that, Google
  deletes the project's data
  ([Google's free programme](https://docs.cloud.google.com/free/docs/free-cloud-features)).
- During the trial Google also blocks changes to quotas in its console
  ([Google's rule](https://docs.cloud.google.com/docs/quotas/view-manage#billing-eligibility)).
  So the daily limit below can only be set once the full account is activated. Until then it is
  not needed, because nothing is charged.

Three limits guard the $0:

| Limit | What it does | Where it is set |
| --- | --- | --- |
| Per query | A query that would read more than 10 GiB fails and costs nothing. On the one-in-ten sample the limit is 1 GiB. | `maximum_bytes_billed` in `dbt/profiles.yml` |
| Per day | When the day's queries reach the limit, BigQuery refuses more until midnight Pacific Time. | Google Cloud console, by the owner, right after the full account is activated (step 7 below) |
| Alert | An e-mail when the month's cost passes $1. It warns and stops nothing. | Google Cloud console, by the owner (step 8 below) |

## Set it up

1. **Kaggle.** Create an account at [kaggle.com](https://www.kaggle.com). Read and accept the
   rules of the
   [H&M competition](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/rules).
   Without that, Kaggle refuses every download. Then create a token under **API** in the
   [Kaggle settings](https://www.kaggle.com/settings/api) with **Generate New Token**.
2. **Google Cloud project.** Open [BigQuery](https://console.cloud.google.com/bigquery), agree to
   the terms and click **Create project**. No card is needed for this step.
3. **Service account.** Open
   [Create service account](https://console.cloud.google.com/projectselector/iam-admin/serviceaccounts/create),
   pick the project, give the account a name and add the two roles above.
4. **Its key.** Open the new account, then **Keys**, **Add key**, **Create new key**, **JSON**. A
   key file downloads. It cannot be downloaded a second time.
5. **GitHub secrets.** In the repository open **Settings**, **Secrets and variables**,
   **Actions**, **New repository secret**. Save the Kaggle token as `KAGGLE_API_TOKEN`. Save the
   whole content of the key file as `GCP_SERVICE_ACCOUNT_KEY`. Then delete the downloaded file.
6. **Billing.** Add a payment card in Google Cloud. Then open
   [Manage billing accounts](https://console.cloud.google.com/billing) and select **My projects**.
   If the project's row says "Billing is disabled", open **Actions** in that row, choose
   **Change billing**, pick the billing account and click **Set account**
   ([Google's steps](https://docs.cloud.google.com/billing/docs/how-to/modify-project#enable_billing_for_a_project)).
7. **Daily limit on queries.** This works only after the full account is activated. During the
   free trial the **Edit** button is greyed out. Open
   [Quotas & System Limits](https://console.cloud.google.com/iam-admin/quotas) with the project
   selected. Filter for the service **BigQuery API**, tick **Query usage per day** and click
   **Edit**. Untick **Unlimited**, enter the new value in TiB, then **Done** and
   **Submit request**. A value of 0.03 is about 30 GiB a day. Even in a month of 31 days that
   stays under the free 1 TiB
   ([Google's steps](https://docs.cloud.google.com/bigquery/docs/custom-quotas#set-custom-quotas)).
8. **Budget alert.** Open [Budgets & alerts](https://console.cloud.google.com/billing/budgets)
   and click **Create budget**. Choose **Alerts only** and give it a name. Keep the monthly
   period. Enter 1 as the **Target amount** and click **Finish**. Google then e-mails the owner
   when the month's cost reaches 50%, 90% and 100% of that dollar
   ([Google's steps](https://docs.cloud.google.com/billing/docs/how-to/budgets)).

## Check that the keys and the billing work

In the repository open **Actions**, choose **Check access** and click **Run workflow**. The job
is `.github/workflows/check_access.yml`. It does four things:

1. It confirms that both secrets are saved.
2. It downloads the product list, the smallest H&M table, from Kaggle. This works only when the
   token is valid and the competition rules are accepted. The file is thrown away afterwards.
3. It signs in to Google Cloud as the service account and lets dbt run one tiny query in
   BigQuery.
4. It tests that billing is switched on. It inserts one row into a scratch dataset and removes
   the dataset again. The sandbox refuses every INSERT, so this passes only when the project is
   linked to a billing account. `dbt/macros/check_billing.sql` holds the test.

A green tick means both keys work and billing is on. A red cross names the step that failed.

## If a key leaks or stops working

Treat a key as leaked when it shows up in a chat, a commit, a screenshot or a log. Then:

1. Delete the key where it was made: on the Kaggle settings page, or on the **Keys** tab of the
   service account.
2. Create a new one in the same place.
3. Save the new one over the old one, under the same name, in every place listed above.
4. Run **Check access** again.

`tests/test_repository_safety.py` runs with every change and fails when a file that looks like a
key or like raw data is added to the repository. It is a safety net, not a replacement for care.
