"""Use the client locale for Frontline's bundled UI strings."""

import json


_RESOURCE = 'gui/maps/icons/frontline/frontline-labels.json'
_catalog = None


def select_labels(catalog, language):
    locale = (language or 'en').lower().replace('_', '-')
    if locale in ('zh', 'zh-sg', 'zh-cn-sg') or locale.startswith('zh-hans'):
        locale = 'zh-cn'
    elif locale in ('zh-hk', 'zh-mo') or locale.startswith('zh-hant'):
        locale = 'zh-tw'
    return catalog.get(locale) or catalog.get(locale.split('-', 1)[0]) or catalog['en']


def get_labels():
    import ResMgr
    from helpers import getClientLanguage

    global _catalog
    if _catalog is None:
        _catalog = json.loads(ResMgr.openSection(_RESOURCE).asBinary)
    return select_labels(_catalog, getClientLanguage())
