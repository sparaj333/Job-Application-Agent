"""Build a clean source-only folder and ZIP without accessing applicant storage."""
from pathlib import Path
import shutil
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

# Add files here only after reviewing them for publication. Do not recursively
# copy the working directory: it can contain local credentials or diagnostics.
SOURCE_FILES = (
    '.gitignore', '.gitattributes', '.github/workflows/checks.yml', 'README.md', 'PLAN.md', 'start.py',
    'package_source.py', 'PROJECT_STATUS.md', 'requirements-gmail.txt',
    'jobagent/__init__.py', 'jobagent/__main__.py', 'jobagent/server.py',
    'jobagent/store.py', 'jobagent/screening.py', 'jobagent/discovery.py', 'jobagent/ashby.py', 'jobagent/matching.py', 'jobagent/mail_intake.py', 'jobagent/materials.py', 'jobagent/documents.py', 'jobagent/gmail.py', 'jobagent/gmail_store.py', 'jobagent/reminders.py', 'jobagent/backup.py', 'jobagent/shortlist.py', 'jobagent/health.py',
    'jobagent/static/index.html', 'jobagent/static/app.js',
    'jobagent/static/style.css',
    'tests/test_agent.py', 'tests/test_diagnostics.py', 'tests/test_discovery.py', 'tests/test_ashby.py', 'tests/test_matching.py', 'tests/test_mail_intake.py', 'tests/test_materials.py', 'tests/test_documents.py', 'tests/test_gmail.py', 'tests/test_reminders.py', 'tests/test_authorization.py', 'tests/test_backup.py', 'tests/test_shortlist.py', 'tests/test_health.py', 'tests/test_acceptance.py', 'tests/test_alert_extraction.py',
    'tests/acceptance_server.py', 'tests/browser_acceptance.cjs', 'tests/document_acceptance.py',
    'docs/GITHUB_SETUP.md', 'docs/SETUP_GUIDE.md', 'docs/GMAIL_INTEGRATION_PLAN.md', 'docs/GMAIL_SETUP.md', 'docs/LOCAL_CHECK.md', 'docs/HANDOFF_PROMPT.md', 'docs/PERSONAL_ACCOUNT_HANDOFF.md', 'docs/DISCOVERY.md', 'docs/EMAIL_INTAKE.md', 'docs/APPLICATION_DRAFTS.md', 'docs/REMINDERS_REPORTS.md', 'docs/BACKUP_RECOVERY.md', 'docs/RELEASE_ACCEPTANCE.md', 'docs/ACCEPTANCE_RESULTS.md', 'docs/ALERT_REVIEW_GUIDE.md',
)


def build(root=None):
    root = Path(root or Path(__file__).resolve().parent).resolve()
    for relative in SOURCE_FILES:
        source = root / relative
        if not source.is_file():
            raise ValueError(f'Required source file is missing: {relative}')
        if any(part.is_symlink() for part in (source, *source.parents) if part != root and root in part.parents):
            raise ValueError(f'Symbolic links cannot be packaged: {relative}')
    output = root / 'dist'
    if output.is_symlink():
        raise ValueError('Output directory must not be a symbolic link.')
    output.mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix='github-upload-', dir=output))
    for relative in SOURCE_FILES:
        destination = folder / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, destination)
    archive = output / 'Job-Application-Agent-source.zip'
    with tempfile.NamedTemporaryFile(dir=output, suffix='.zip', delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        with ZipFile(temporary_path, 'w', ZIP_DEFLATED) as bundle:
            for relative in SOURCE_FILES:
                bundle.write(folder / relative, f'Job-Application-Agent/{relative}')
        with ZipFile(temporary_path) as bundle:
            if bundle.testzip() is not None:
                raise ValueError('Source ZIP integrity check failed.')
        temporary_path.replace(archive)
    finally:
        temporary_path.unlink(missing_ok=True)
    return folder, archive


if __name__ == '__main__':
    folder, archive = build()
    print(f'Clean upload folder: {folder}')
    print(f'Source ZIP: {archive}')
    print(f'{len(SOURCE_FILES)} selected source, test, and documentation files.')
    print('Applicant storage and logs were not read or copied. Nothing was uploaded.')
