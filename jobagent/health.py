"""Read saved operational state only; never probe accounts or bypass cooldowns."""
from .gmail import MISSING_DEPENDENCIES, REAUTH_REQUIRED


def gmail_guidance(state, libraries_available):
    if not libraries_available:
        return {'status': 'setup_required', 'action': 'Restart the dashboard with .venv/bin/python start.py after installing requirements-gmail.txt into that environment. Saved records are retained.'}
    if not state['connected']:
        return {'status': 'disconnected', 'action': 'Optional: connect locally with .venv/bin/python -m jobagent.gmail connect --client-file ~/.config/job-agent/google-desktop-client.json, then explicitly enable imports.'}
    error = state.get('last_error', '')
    if error == REAUTH_REQUIRED or 'Reconnect locally' in error or 'reconnect locally' in error:
        return {'status': 'attention_required', 'action': 'Pause imports and use Disconnect under Email inbox. Reconnect using the local terminal command in docs/GMAIL_SETUP.md, then review the saved label/date and explicitly enable imports. Do not delete the database or change Google app publication settings.'}
    if error and error != MISSING_DEPENDENCIES:
        return {'status': 'attention_required', 'action': 'Review the saved Gmail error and last attempt under Email inbox. Check network/API/consent settings as indicated; provider cooldowns remain in force. No credential details are needed in a support message.'}
    if not state['config']['enabled']:
        return {'status': 'paused', 'action': 'Connection saved; imports are off. Review label, date and consent before enabling.'}
    if state.get('running'):
        return {'status': 'checking', 'action': 'A bounded Gmail check is running. Refresh status after it finishes.'}
    if error == MISSING_DEPENDENCIES:
        return {'status': 'ready_to_retry', 'action': 'Libraries are now available. Check Gmail now; the old missing-library failure can retry without resetting a real provider cooldown.'}
    return {'status': 'configured', 'action': 'Saved configuration is enabled. This status does not test current account access. Respect the next-check time; zero imports may simply mean no messages matched.'}


def workspace_health(store, libraries_available):
    discovery = store.discovery_state()
    sources = []
    from .discovery import source_key
    for configured in discovery['config']['sources']:
        key = source_key(configured)
        source = discovery['sources'].get(key, {})
        sources.append({'source_key': key, 'enabled': configured['enabled'], **{
            name: source.get(name, '') for name in ('last_attempt', 'last_success', 'next_due', 'last_error')}})
    return {'gmail': gmail_guidance(store.gmail_state(), libraries_available),
            'discovery_enabled': discovery['config']['enabled'], 'sources': sources,
            'note': 'Saved local status only. This view makes no provider requests and does not enable integrations. Schedulers run only while this app and laptop are on.'}
