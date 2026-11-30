# Optional: a free public link on Streamlit Community Cloud

BeneSim runs on your own computer and needs no internet. If you also want a public web link (for example
for your supervisor), Streamlit Community Cloud hosts Streamlit apps for free from a GitHub repository.
These are the steps only; nothing has been created or pushed for you.

**Before you start.** A public app can be seen by anyone with the link, and a public GitHub repository by
anyone at all. Check with your supervisor that this is allowed for your CEP, and do not put anything in the
repository that you do not want to publish (personal data, book PDFs). The `.venv` folder and `logs/` are
already left out by `.gitignore`.

## 1. Create a GitHub repository
1. Make a free account at https://github.com if you do not have one.
2. Click **New** (repository). Name it, for example, `BeneSim`. Choose **Public** (Community Cloud's free
   plan deploys public repositories; private ones need extra permissions). Do **not** add a README,
   .gitignore or licence (the project already has them). Click **Create repository**.

## 2. Push the project
In a terminal in the BeneSim folder (the project is already a git repository with its history):

```
git remote add origin https://github.com/<your-user-name>/BeneSim.git
git branch -M main
git push -u origin main
git push origin v1.0
```

GitHub asks you to sign in the first time (a browser window opens). After a later change, commit it and
run `git push` again; the public app updates by itself.

## 3. Create the app
1. Go to https://share.streamlit.io and sign in with your GitHub account.
2. Click **Create app** > **Deploy a public app from GitHub**.
3. Repository: `<your-user-name>/BeneSim`; Branch: `main`; Main file path: `app.py`.
4. Optional: choose an app URL, for example `benesim-uet`.
5. Open **Advanced settings** and choose the Python version you use on your computer
   (`.venv/Scripts/python.exe --version`), or the newest one offered. No secrets are needed.
6. Click **Deploy**. The first start installs `requirements.txt` and takes a few minutes. The link looks
   like `https://benesim-uet.streamlit.app`.

## 4. Check the public app
- Open the link, press **Load demo project** on Home, and try two tools and the Flowsheet studio.
- Book checks: **Run all checks** should give 0 Fail.
- Report page: the Word report builds; equations may appear as plain text if the server has no Pandoc
  (the page then shows a warning). The report built on your own computer has real Word equations.

## Notes
- Community Cloud puts an app to sleep after some days without visitors; the first visitor wakes it up
  (about a minute).
- Every visitor gets an empty session: project files, saved cases and report items live only in their
  browser session, so use **Save project** to keep work.
- The free plan has limited memory: a two-way map of a whole flowsheet runs more slowly than on your laptop.
- To take the app down, open https://share.streamlit.io, click the three dots next to the app and choose
  **Delete**.
