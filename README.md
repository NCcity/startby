# StartBy

StartBy tells a student how long an assignment will really take, and the latest day to start.
It corrects the student's own estimate using anonymous reports from other students.

Our final project for the course Computational Thinking and Programming.

**The live app:** <https://startby-app.streamlit.app>

If nobody opens the app for 12 hours, it goes to sleep. Click **Yes, get this app back up!** to
wake it.

## The files

| File | Part | What it does |
|---|---|---|
| `model.py` | Model | Reads and adds rows in the Google Sheet |
| `controller.py` | Controller | Corrects the estimate, finds the start date, checks what users type |
| `views/` | View | The three screens: `plan.py`, `report.py` and `insights.py`. `common.py` holds the parts they share |
| `app.py` | | Starts the app and handles the navigation |
| `config.py` | | All the numbers and names, in one place |
| `tests/` | | Checks for the controller, the model and the screens |
| `docs/` | | The algorithm, our logs and the submission material |

## Run it on your computer

You need Python 3.11 or newer. In a terminal, in this folder:

    python -m pip install -r requirements.txt
    python -m pytest
    python -m streamlit run app.py

The last line opens the app in your browser. It needs the Google Sheet, so do the steps below first.

## Test mode

Add `?test=1` to the end of the app's link. New rows are then marked `test`, and the results use
both real and test rows. Without it, only real rows count. This way you can try everything without
changing the real results.

## Connect the Google Sheet

One team member does this once, with a **personal** Google account. A university account may
block it. It is free, and it does not need a payment card or the free trial.

1. Open <https://sheets.new> and name the sheet `StartBy data`. Leave it empty. The app adds the
   tabs and headings by itself.
2. Open <https://console.cloud.google.com/projectcreate>, name the project `StartBy` and click
   **Create**. Wait until it is ready, then choose it in the project list at the top of the page.
3. Open <https://console.cloud.google.com/apis/library/sheets.googleapis.com>, check that
   `StartBy` is selected at the top, and click **Enable**.
4. Open <https://console.cloud.google.com/iam-admin/serviceaccounts> and click
   **Create service account**. Name it `startby-app`, click **Create and continue**, leave the
   other parts empty and click **Done**.
5. Click the new account's email address. Open the **Keys** tab, choose **Add key**, then
   **Create new key**, then **JSON**, then **Create**. A file downloads. This is the key.
6. Copy the service account's email address, which ends in `iam.gserviceaccount.com`. In your
   sheet, click **Share**, paste the address, choose **Editor**, turn off **Notify people** and
   click **Share**. Leave general access on **Restricted**.
7. Copy `.streamlit/secrets.toml.example`, name the copy `secrets.toml`, and paste in the sheet's
   link and everything from the key file.

**If step 5 says that key creation is disabled:** Google gives new accounts their own
"organization", which blocks keys by default. If the organization is your own (its name is
usually your username followed by `-org`), you can allow keys for this one project:

1. Open <https://console.cloud.google.com/iam-admin/iam> and choose the organization, not the
   project, in the list at the top. Click **Grant access**, enter your own Gmail address, choose
   the role **Organization Policy Administrator** and click **Save**.
2. Open <https://console.cloud.google.com/iam-admin/orgpolicies/list> and choose the `StartBy`
   project at the top. Search for `disableServiceAccountKeyCreation` and open the result.
3. Click **Manage policy**, choose **Override parent's policy**, click **Add a rule**, set
   Enforcement to **Off** and click **Set policy**. If the search shows two results, do this for
   both.
4. Wait up to 15 minutes and repeat step 5. After the file downloads, you can turn the block on
   again.

**Keep the key secret.** Anyone who has it can change the sheet. Don't send it in a chat or an
email, and never put it on GitHub. Git already ignores `secrets.toml` and every `.json` file. If
the key leaks, delete it in the **Keys** tab and create a new one.

To check the connection, run this. It should print the five task types:

    python -c "import model; print(model.load_task_types())"

## Put the app online

One team member did this once, after connecting the sheet.

1. Open <https://share.streamlit.io>, sign in with GitHub and click **Create app**. When it asks
   if you already have an app, choose **Yup, I have an app**.
2. Choose this repository, the branch `main` and the file `app.py`.
3. Open **Advanced settings**, paste everything from your own `secrets.toml` into **Secrets** and
   click **Save**. Then start the deployment.

After that, every change we push to `main` reaches the live app by itself.

To restart the app, open it while you are signed in to Streamlit. Click **Manage app** in the
bottom corner, then the three dots, then **Reboot app**. Nothing is lost, because the entries are
stored in the Google Sheet and not in the app.
