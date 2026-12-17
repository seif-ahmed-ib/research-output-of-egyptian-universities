# Windows CMD handoff for Project 23

> **Archived:** Historical pre-submission instructions. Do not execute them against the current release. Use the root README instead.

The authoritative workspace has no Git metadata. The genuine sibling checkout has local refs for the six role branches and a modified tracked manifest. Preserve both the genuine history and that checkout’s working changes. The local `feature/member5-transformation` ref currently resolves to the shared scaffold commit `43cd3f9`. The repository does not establish all six students’ contributions. Gather authentic branch references or contemporaneous records instead of attributing files from folder names or creating replacement history.

## Create an independent publishing checkout

Run these commands in **Windows CMD**. Set a new destination that does not already exist. The example base preserves the current integrated sibling branch. Verify the other role branches with the team and merge any genuinely required unmerged work through the normal review process before staging the final tree.

```cmd
set "ATLAS_SOURCE=C:\Workspace\03_Projects\Project23_Data Wrangling"
set "ATLAS_HISTORY=C:\Workspace\03_Projects\Data Wrangling — End-to-End Course Projects\research-output-of-egyptian-universities"
set "ATLAS_SUBMISSION=C:\Workspace\03_Projects\Project23-submission-checkout"
git -C "%ATLAS_HISTORY%" status --short --branch
git -C "%ATLAS_HISTORY%" for-each-ref --format="%(refname:short) %(objectname:short)" refs/heads refs/remotes
git clone --no-local --no-checkout "%ATLAS_HISTORY%" "%ATLAS_SUBMISSION%"
cd /d "%ATLAS_SUBMISSION%"
git switch -c submission/project23 origin/feature/member6-pipeline
git log --all --oneline --decorate -25
```

At the interactive CMD prompt, use one `%` in `%(refname:short)` and `%(objectname:short)`. Use the doubled `%%` spelling in a `.bat` file.

## Stage only intended additions and changes

```cmd
robocopy "%ATLAS_SOURCE%\src" src *.py /E /XD __pycache__
robocopy "%ATLAS_SOURCE%\gui" gui /E /XD __pycache__
robocopy "%ATLAS_SOURCE%\docs" docs /E /XD __pycache__
robocopy "%ATLAS_SOURCE%\tests" tests *.py /E /XD __pycache__
copy /y "%ATLAS_SOURCE%\README.md" README.md
copy /y "%ATLAS_SOURCE%\requirements.txt" requirements.txt
copy /y "%ATLAS_SOURCE%\config.yaml" config.yaml
copy /y "%ATLAS_SOURCE%\manual_matches.csv" manual_matches.csv
copy /y "%ATLAS_SOURCE%\university_arabic_names.csv" university_arabic_names.csv
copy /y "%ATLAS_SOURCE%\schedule.md" schedule.md
copy /y "%ATLAS_SOURCE%\dashboard.py" dashboard.py
copy /y "%ATLAS_SOURCE%\START_DASHBOARD.bat" START_DASHBOARD.bat
copy /y "%ATLAS_SOURCE%\GUI_README_AR.md" GUI_README_AR.md
copy /y "%ATLAS_SOURCE%\GUI_QA.md" GUI_QA.md
git status --short --branch
git check-ignore --no-index .env
git ls-files -- .env
git add src gui docs tests README.md requirements.txt config.yaml manual_matches.csv university_arabic_names.csv schedule.md dashboard.py START_DASHBOARD.bat GUI_README_AR.md GUI_QA.md
git diff --cached --check
git diff --cached --stat
git diff --cached --name-only
```

If this command sequence is used in a script, treat Robocopy exit codes 0–7 as normal and 8 or higher as failures. Neither command block stages credentials, environments, caches, raw archives or large data files. An authorized team member reviews and commits these real changes under their own identity. There is no automatic push.

The new checkout initially points to the local source. After the coordinator confirms the known GitHub repository is the intended destination, these commands set the publication remote and retain the local source reference.

```cmd
git remote rename origin prior-team-checkout
git remote add origin https://github.com/seif-ahmed-ib/research-output-of-egyptian-universities.git
git remote -v
```

## Deliver the complete raw and final release together

Use the prepared `Project23_Offline_Submission.zip` as a course attachment or approved release asset. It contains the complete `data/raw` tree with its manifest, all final tables and required evidence, figures, reports, tests and the cover-sheet copy. `data/interim` includes the matching, profiling and GUI evidence subset. The clean pipeline regenerates the full interim tables. GitHub rejects ordinary Git blobs larger than 100 MiB. Keep the large files in the approved attachment, or use Git LFS if the instructor explicitly wants them in the repository. [GitHub file-size limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).

Extract into an empty directory. The fresh-checkout case matters because old historical `data/raw` files in the Git tree can conflict with the manifest. Use the package’s raw tree as a complete set. Do not blend it with older snapshots.

```cmd
set "ATLAS_BUNDLE=C:\path\to\Project23_Offline_Submission.zip"
set "ATLAS_VERIFY=C:\Workspace\03_Projects\Project23-release-check"
mkdir "%ATLAS_VERIFY%"
tar -xf "%ATLAS_BUNDLE%" -C "%ATLAS_VERIFY%"
cd /d "%ATLAS_VERIFY%"
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m src.pipeline stage verify_raw
.venv\Scripts\python.exe -m src.pipeline
.venv\Scripts\python.exe -m pytest -q
```

Before release, confirm the instructor-assigned scope and team number, complete the actual roster and handwritten attendance, and use only the official submission channel for student IDs and signatures. Attach the checksum from the handoff package. Publishing the repository or attachment requires separate authorization.
