# Private backup and recovery

GitHub saves source code. It does **not** save your jobs, applicant profile, email proposals, application history, reviews, reminders or reports. The commands below create a consistent private snapshot of those SQLite records. They do not contact employers, connect to Gmail, or copy credentials from the OS keyring.

**Backups contain sensitive personal records and are NOT encrypted by this tool.** Store them on private, preferably encrypted storage. Never upload them to public GitHub, a chat, or the source distribution ZIP. File permissions are protection from other ordinary local users, not encryption. Restore only archives you created and trust; checksums detect damage, not who created the file.

## Create a backup — Ubuntu Terminal

Use the existing project and virtual environment. Stopping the dashboard with Ctrl+C first gives a clear checkpoint; the SQLite backup API also supports committed writes while running, including WAL content. A raw copy of a running `jobs.sqlite3` file is not a substitute.

```bash
cd ~/Job-Application-Agent
mkdir -p ~/.local/share/job-agent-backups
chmod 700 ~/.local/share/job-agent-backups
backup_file="$HOME/.local/share/job-agent-backups/job-agent-$(date +%Y%m%d-%H%M%S).jobagent-backup"
.venv/bin/python -m jobagent.backup create --output "$backup_file"
.venv/bin/python -m jobagent.backup verify --archive "$backup_file"
```

Core-only installations can replace `.venv/bin/python` with `python3`. If the app normally uses a custom data directory, add `--data-dir /your/private/data-directory` to **create**. The default honors `XDG_DATA_HOME`, otherwise `~/.local/share/job-agent`. A missing database is refused instead of silently initializing an empty workspace.

Keep several dated copies, including a private copy on a separate device. A snapshot on the same failing disk alone does not protect against disk loss. The terminal commands themselves do not copy the archive to another device. The tool refuses existing output filenames and paths inside the source project or through symbolic links. A snapshot is limited to 512 MiB of database content and 60 seconds of SQLite snapshot work; stop other activity and investigate oversized data rather than bypassing limits.

The archive contains exactly a manifest and SQLite snapshot. Verification checks its declared format/schema, SHA-256 checksum, expected database definitions, SQLite integrity and foreign-key references. It does not prove the original applicant facts are true or certify a malicious archive safe. Never accept a backup from an unknown sender.

## Recover without replacing existing data

Stop the dashboard before switching workspaces. Choose the backup file in your private backup folder; in a new terminal, set `backup_file` to that actual filename again. Recovery must use a **new, nonexistent directory**. Even an existing empty target is refused. There is no overwrite/force option, and neither the current database nor the backup archive is modified by restore.

```bash
cd ~/Job-Application-Agent
backup_file="$HOME/.local/share/job-agent-backups/REPLACE-WITH-YOUR-BACKUP-FILENAME.jobagent-backup"
.venv/bin/python -m jobagent.backup verify --archive "$backup_file"
restore_dir="$HOME/.local/share/job-agent-restored-$(date +%Y%m%d-%H%M%S)"
.venv/bin/python -m jobagent.backup restore --archive "$backup_file" --data-dir "$restore_dir"
.venv/bin/python start.py --data-dir "$restore_dir"
```

Only run the final startup command after restore reports success. Inspect the recovered workspace at **http://127.0.0.1:8765**. The terminal prints which private directory is active. Keep using the same explicit `--data-dir` on future starts to use this recovered copy. Starting without it opens your original default workspace again; it does not merge them.

Recovery preserves applicant facts, jobs, saved email proposals, recorded submissions, immutable draft content, reminders, report snapshots and prior audit history. It adds a private restoration audit event. For a safe restart it also:

- Disables public discovery, email-folder reading, Gmail imports and report scheduling.
- Clears the previous email-folder path and Gmail account connection/key reference/cursor/active claim. It never reads, deletes or transfers OS keyring entries.
- Marks unfinished provider runs interrupted and retains provider cooldown/history records.
- Marks draft/preparation approvals stale or awaiting review. Regenerate and review current documents before downloading; previous content and review history remain.

Reconnect Gmail locally if needed, review filters/date bounds, and explicitly enable each desired schedule again. A backup does not include raw `.eml` originals, OAuth client JSON, keyring secrets, downloaded Word/PDF files, external evidence files or launcher logs. Preserve those separately using your own private storage where needed. The database **does** include private saved email previews, applicant evidence notes and account/history metadata; treat the entire archive as sensitive.

## Move private records to the Dell

1. Install/clone the source on the Dell using [GitHub setup](GITHUB_SETUP.md). Do not copy the HP `.venv` directory; build dependencies for the Dell's Python.
2. Make and verify an HP backup. Transfer that archive through storage you control, such as an encrypted removable drive. Do not use the public repository or paste archive contents into a chat.
3. On the Dell, verify and restore into a new private directory outside the clone, using the commands above with the transferred archive path. Start with that explicit directory and inspect the result.
4. Configure optional Gmail libraries, native OS keyring and local OAuth on the Dell using [Gmail setup](GMAIL_SETUP.md). Review duplicate checking, labels/date bounds and schedules before enabling imports.
5. Designate which laptop holds the current working records. There is no two-way sync or database merge. Independent changes on both computers remain separate.

## Failures and recovery limits

The CLI prints a privacy-safe failure summary and exits nonzero. Check that paths are outside the project, parent directories exist, the target is new, disk space is available and verification succeeds. Never delete an existing database to make restore succeed. A partial temporary snapshot is cleaned after ordinary failures. An abrupt power loss can leave a private temporary directory; keep it private and inspect it before cleanup. Completed archives use restrictive permissions and exclusive publication with filesystem synchronization, but there is no guarantee against disk corruption, hardware loss or all power-failure scenarios.

Only the current schema-6 format is supported by this version. Unexpected schema objects, malformed archives, damaged data and newer schemas are refused. The synthetic test suite covers recovery, preservation, permissions, WAL commits, injected archive-write failures, schema/manifest/checksum rejection, symbolic-link rejection and non-overwrite behavior. Physical power-cut testing and real owner-data restore are separate manual acceptance tasks. Development tests never read the real applicant database.
