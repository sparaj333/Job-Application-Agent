"""Local follow-up tasks and daily snapshots; never messages an employer."""
from datetime import datetime
import re
import threading

from .materials import markdown

DEFAULT_DIGEST_SETTINGS = {'enabled': False, 'time': '18:00'}


def validate_digest_settings(raw):
    from .store import boolean, text
    value = text(raw.get('time', '18:00'), 5)
    if not re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', value):
        raise ValueError('Use a local report time in HH:MM, such as 18:00.')
    return {'enabled': boolean(raw.get('enabled', False)), 'time': value}


def due(config, already_saved, moment):
    return config['enabled'] and not already_saved and moment.strftime('%H:%M') >= config['time']


def render_report(report):
    output = ['# Job search daily report — ' + report['date'], '',
              'This app did not send applications or employer messages when saving this snapshot.', '',
              f"Email proposals awaiting review: {report['pending_email_reviews']}", '']
    for key, title in (('daily_shortlist', 'Daily shortlist — review priority, not eligibility clearance'), ('new_opportunities', 'New opportunities'), ('awaiting_review', 'Jobs awaiting review'),
                       ('prepared_applications', 'Approved local application packages'),
                       ('pending_decisions', 'Pending employer decisions'), ('upcoming_deadlines', 'Deadlines in seven days'),
                       ('follow_ups_due', 'Follow-up dates recorded on jobs'), ('expired', 'Expired or closed listings')):
        output.append('## ' + title)
        jobs = report[key]
        if not jobs:
            output.append('- None recorded.')
        for job in jobs:
            output.append('- ' + markdown(job['employer']) + ' — ' + markdown(job['title']) +
                          ' | ' + markdown(job['status']) +
                          (' | deadline ' + job['deadline'] if job['deadline'] else '') +
                          (' | follow-up ' + job['follow_up'] if job['follow_up'] else ''))
            if key == 'daily_shortlist':
                output.append('  - ' + markdown(job['shortlist_note']))
                output.extend('  - ' + markdown(reason) for reason in job['shortlist_reasons'])
        output.append('')
    output.append('## Local reminder tasks due')
    for task in report['reminder_tasks_due']:
        output.append('- ' + markdown(task['title']) + ' | ' + task['due_date'] +
                      ' | ' + markdown(task['employer']) + ' — ' + markdown(task['position']))
    if not report['reminder_tasks_due']:
        output.append('- None recorded.')
    output.extend(['', '## Recent public-feed searches'])
    for run in report['discovery_runs']:
        output.append('- ' + markdown(run['source_key']) + ': ' + run['status'] +
                      f" | {run['counts'].get('added', 0)} new")
    if not report['discovery_runs']:
        output.append('- No searches recorded.')
    return '\n'.join(output)


class ReportScheduler:
    def __init__(self, store):
        self.store = store
        self.stop_event = threading.Event()
        self.thread = None

    def run_once(self, moment=None):
        moment = moment or datetime.now()
        state = self.store.digest_state()
        already = any(item['report_date'] == moment.date().isoformat() for item in state['reports'])
        if due(state['config'], already, moment):
            return self.store.archive_report()
        return None

    def start(self):
        self.thread = threading.Thread(target=self._loop, daemon=True, name='daily-report-scheduler')
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=1)

    def _loop(self):
        while not self.stop_event.is_set():
            try:
                self.run_once()
            except Exception:
                print('Local daily report could not be saved; the scheduler will retry later.', flush=True)
            self.stop_event.wait(60)
