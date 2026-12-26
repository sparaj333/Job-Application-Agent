# Keep the project on GitHub and use a second laptop

The browser dashboard is a local web application: Python runs the server on your own laptop. GitHub stores its source code and change history. Cloning the project does not publish or host the running dashboard, and GitHub Pages cannot run its Python/SQLite backend.

## Public source, private local data

The owner has chosen a **public** source repository at `sparaj333/Job-Application-Agent`. Public source code and documentation can be viewed and downloaded by others. Applicant profiles, saved jobs, audit databases, credentials, diagnostic logs, raw test transcripts, and local troubleshooting history are excluded from the upload package. The program still runs locally; publishing its source does not publish a running dashboard or its database.

## What is ready

The source, tests, and documentation can be committed. There are no third-party Python dependencies. `.gitignore` excludes private databases, diagnostic logs, environment files, local integration folders, archives, and common credential files. `.gitattributes` keeps source line endings consistent across computers. Current development tests use synthetic data only.

Keep actual applicant information and job tracking outside the source folder. The default private database is `~/.local/share/job-agent/jobs.sqlite3`; diagnostic logs are in `~/.local/state/job-agent/logs/`. Neither belongs in a GitHub repository, including a private repository. Ignore rules do not remove files that someone has already committed.

## Upload through your signed-in browser

This method does not need terminal Git authentication. Create a clean package:

```bash
cd ~/Job-Application-Agent
python3 package_source.py
```

The command prints the path of a fresh `dist/github-upload-...` folder and creates `dist/Job-Application-Agent-source.zip`. The folder contains only explicitly selected project files. The ZIP is useful for moving the source between computers; GitHub does not unpack an uploaded ZIP into a source tree.

1. Open the printed upload folder in Files. Press **Ctrl+H** to show `.gitignore` and `.gitattributes`.
2. Open [the repository](https://github.com/sparaj333/Job-Application-Agent) in your signed-in GitHub browser. Check that its badge says **Public**; this document does not independently verify remote visibility.
3. Select **Add file → Upload files**, or **uploading an existing file** if the repository is empty.
4. Drag the **contents** of the clean upload folder, including its two dotfiles and subfolders, into the upload page. Do not drag the original working directory or the containing upload folder itself.
5. Review the filenames, enter a commit message such as `Add local job search workspace`, and select **Commit changes**. If GitHub reports conflicting existing files, review the differences before replacing anything.

GitHub documents [uploading files through the website](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository).

## First upload using Git from Ubuntu

Use a second Terminal if the dashboard is running; leave its Terminal alone. You need a GitHub account and an authenticated Git installation. Never paste your password, access token, or SSH private key into chat or source files.

1. On GitHub, create a repository named `Job-Application-Agent`. Choose **Public**, as requested by the owner. The destination is `sparaj333/Job-Application-Agent`. Leave README, license, and `.gitignore` initialization unchecked because the project already has files.
2. In the project Terminal, initialize and stage only the source, tests, and documentation:

```bash
cd ~/Job-Application-Agent
git init -b main
git add .gitignore .gitattributes README.md PLAN.md start.py package_source.py jobagent tests docs/GITHUB_SETUP.md docs/LOCAL_CHECK.md
git status --short
git diff --cached --stat
```

Review the staged list. It should contain source, synthetic tests, and documentation only. If Git asks for your author name/email, configure the identity you want attached to commits; a GitHub-provided no-reply email is an option. Do not invent an identity or put credentials in Git configuration.

3. After reviewing the staged files, commit:

```bash
git commit -m "Add local job search dashboard and diagnostic logging"
```

4. Confirm the repository exists under your account and shows a **Public** badge, then copy its HTTPS clone URL. The commands below use the requested GitHub account:

```bash
git remote add origin https://github.com/sparaj333/Job-Application-Agent.git
git push -u origin main
```

If Git requests authentication, use GitHub's supported credential sign-in for your installation. An account password is not a Git HTTPS credential. If `origin` or the repository already exists, inspect `git remote -v` and `git status` before changing anything; do not force-push or overwrite existing work.

These commands follow [GitHub's instructions for adding locally hosted code](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github?platform=linux).

## On the Dell with Ubuntu or another Linux distribution

Install Git and Python 3.10+ with SQLite if they are missing. The project was tested with Python 3.12 on Ubuntu. In a Terminal, use the requested account URL:

```bash
git clone https://github.com/sparaj333/Job-Application-Agent.git
cd Job-Application-Agent
python3 start.py --check
python3 start.py
```

The check command saves its transcript and exits. Confirm its results before starting the app. Then open **http://127.0.0.1:8765** on the Dell. The Dell needs its own running server; the HP's localhost address refers only to the HP.

The first run starts with an empty applicant profile and no jobs because the private database is not in GitHub.

## If the Dell runs Windows

Tell the maintainer whether you want native Windows or Ubuntu through WSL. Ubuntu through WSL uses the Linux commands above. Native Windows startup can use `python start.py` from the downloaded/cloned project with a supported Python installation, but native Windows has not been tested. Its file permissions differ from Linux; current tests include Linux permission checks. Do not treat a successful startup as validation of Windows privacy protections. See [Python's Windows instructions](https://docs.python.org/3/using/windows.html) for installing and launching Python.

## Identify the working checkout after an upload

The first terminal upload in this development session initialized Git inside a generated folder under `dist/github-upload-...`. The original application folder and that upload checkout are separate copies. Editing the original does not automatically update the upload copy, and editing one generated snapshot does not update another.

Before committing, run `pwd`, `git rev-parse --show-toplevel`, and `git status` in the folder you intend to publish. Use the checkout with the correct GitHub remote and preserve existing changes. Copy only reviewed changes into it if development occurred in the original folder. Do not recursively copy `.git`, applicant storage, or logs between the folders.

For future work, a normal clone outside generated `dist/` folders is easier to maintain. Select one main development checkout per laptop and make changes there; use `package_source.py` only for clean exports. A clone or pull from GitHub receives only changes actually pushed to GitHub, not newer local edits.

## Keep code changes in sync

Before starting new work on a laptop, stop its app and run `git status`. If the working tree is clean, pull the latest source:

```bash
git pull --ff-only
```

Restart with `python3 start.py`. To save local code edits, review `git diff`, stage the specific source files, commit them with a descriptive message, and `git push`. Then pull on the other laptop before editing there. If Git reports conflicting local work or a diverged history, preserve the changes and get help; do not reset or force-push to make the warning disappear.

## Moving private data separately

Source updates do not synchronize applicant profiles, jobs, or audit history. Use the implemented [private backup and recovery workflow](BACKUP_RECOVERY.md) to transfer records: stop the app before switching, verify a consistent snapshot, transfer it privately, and restore into a **new** private directory. Existing destination databases are never overwritten. Archives are **not encrypted** by the tool; use private/encrypted storage and keep them out of GitHub and chat. Linux defaults are `~/.local/share/job-agent/` unless a custom directory/XDG setting is selected. There is no two-way merge; do not overwrite independently edited records. Restored automation is off, Gmail needs local reconnection, and document approvals require renewed review.

## Development environment limitation

The development session used to prepare this package exposes `.git` as read-only and has no usable GitHub write tools or terminal network access. A GitHub account connection was registered, but repository tools did not become available in that running session. Preparation did not upload files or verify remote visibility. The browser workflow above uses your existing GitHub browser sign-in to finish the upload. The running local app and saved records are unaffected by packaging.
