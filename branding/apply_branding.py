#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Applies the Sylphie Browser name and artwork to an unpacked Chromium source tree.

build.py runs this once, after all patches and before domain substitution. Every
edit is checked: if Chromium moves or renames something, the script stops with a
clear message instead of producing a half-branded browser hours later.

Usage: python branding/apply_branding.py <path to chromium src>
"""

import html
import os
import re
import shutil
import sys
from pathlib import Path

PRODUCT = 'Sylphie Browser'
PRODUCT_ID = 'SylphieBrowser'  # Registry key, profile folder and app id: no spaces
COMPANY = 'Sylphie Browser'

_ASSETS = Path(__file__).resolve().parent / 'assets'

_BRANDING = 'chrome/app/theme/chromium/BRANDING'
_INSTALL_MODES = 'chrome/install_static/chromium_install_modes.h'
_MINI_INSTALLER = 'chrome/installer/mini_installer/mini_installer_constants.cc'

# The original Chromium copyright stays in place, as its license requires.
_EDITS = {
    _BRANDING: [
        ('COMPANY_FULLNAME=The Chromium Authors', f'COMPANY_FULLNAME={COMPANY}', 1),
        ('COMPANY_SHORTNAME=The Chromium Authors', f'COMPANY_SHORTNAME={COMPANY}', 1),
        ('PRODUCT_FULLNAME=Chromium', f'PRODUCT_FULLNAME={PRODUCT}', 1),
        ('PRODUCT_SHORTNAME=Chromium', f'PRODUCT_SHORTNAME={PRODUCT}', 1),
        ('PRODUCT_INSTALLER_FULLNAME=Chromium', f'PRODUCT_INSTALLER_FULLNAME={PRODUCT}', 1),
        ('PRODUCT_INSTALLER_SHORTNAME=Chromium', f'PRODUCT_INSTALLER_SHORTNAME={PRODUCT}', 1),
    ],
    # Own names and ids, so it installs next to Chromium without sharing profiles.
    _INSTALL_MODES: [
        ('kProductPathName[] = L"Chromium"', f'kProductPathName[] = L"{PRODUCT_ID}"', 1),
        ('.base_app_name = L"Chromium"', f'.base_app_name = L"{PRODUCT}"', 1),
        ('.base_app_id = L"Chromium"', f'.base_app_id = L"{PRODUCT_ID}"', 1),
        ('L"ChromiumHTM"', 'L"SylphieHTM"', 1),
        ('L"ChromiumPDF"', 'L"SylphiePDF"', 1),
        ('L"Chromium HTML Document"', f'L"{PRODUCT} HTML Document"', 1),
        ('L"Chromium PDF Document"', f'L"{PRODUCT} PDF Document"', 1),
        ('.direct_launch_url_scheme = "chromium"', '.direct_launch_url_scheme = "sylphie"', 1),
        ('{7D2B3E1D-D096-4594-9D8F-A6667F12E0AC}', '{4E0B4B5C-2D0E-4C0B-9B57-6E1C2F7A93D4}', 1),
        ('.toast_activator_clsid = {0x635EFA6F,', '.toast_activator_clsid = {0x5C1A7E42,', 1),
        ('.elevator_clsid = {0xD133B120,', '.elevator_clsid = {0x8F3D61B7,', 1),
        ('.tracing_service_clsid = {0x83f69367,', '.tracing_service_clsid = {0x2b9e50c4,', 1),
    ],
    # Must match kProductPathName above.
    _MINI_INSTALLER: [
        ('L"Software\\\\Chromium"', f'L"Software\\\\{PRODUCT_ID}"', 3),
    ],
}

# (main .grd, files holding its messages, its translations)
_STRINGS = [
    (['chrome/app/chromium_strings.grd', 'chrome/app/settings_chromium_strings.grdp'],
     'chrome/app/resources', 'chromium_strings_*.xtb'),
    (['components/components_chromium_strings.grd'],
     'components/strings', 'components_chromium_strings_*.xtb'),
]

_NAME = re.compile(r'Chromium(?!\s?OS\b|\s+Authors\b)')
_MESSAGE = re.compile(r'(<message\b(?:\s+\w+\s*=\s*(?:"[^"]*"|\'[^\']*\'))*\s*>)(.*?)(</message>)', re.DOTALL)
_TRANSLATION = re.compile(r'(<translation id=")(\d+)("[^>]*>)(.*?)(</translation>)', re.DOTALL)
_TAG = re.compile(r'(<[^>]+>)')
_PLACEHOLDER = re.compile(r'<ph\b[^>]*?\bname="([^"]+)"[^>]*?(?:/>|>.*?</ph>)', re.DOTALL)
_COMMENT = re.compile(r'<!--.*?-->', re.DOTALL)
# Closes the credit link to the Chromium project, whose name has to stay
_CREDIT_END = 'END_LINK_CHROMIUM'


class BrandingError(Exception):
    """The source tree does not look the way this script expects."""


def _read(path):
    if not path.is_file():
        raise BrandingError(f'File not found: {path}')
    return path.read_bytes().decode('utf-8')


def _write(path, text):
    path.write_bytes(text.encode('utf-8'))


def _rename(text):
    """Replaces the product name in visible text, never inside tag attributes."""
    parts = _TAG.split(text)
    for index, part in enumerate(parts):
        is_credit = index + 1 < len(parts) and _CREDIT_END in parts[index + 1]
        if not part.startswith('<') and not is_credit:
            parts[index] = _NAME.sub(PRODUCT, part)
    return ''.join(parts)


def _message_id(tclib, opening_tag, body):
    """
    Computes the id that links a message to its translations, as GRIT does.

    The id is a hash of the English text, so renaming the product changes it.
    """
    body = _COMMENT.sub('', body)
    pieces = []
    end = 0
    for match in _PLACEHOLDER.finditer(body):
        pieces += [body[end:match.start()], match.group(1).upper()]
        end = match.end()
    pieces.append(body[end:])
    text = html.unescape(''.join(pieces)).strip()
    if text.startswith("'''"):
        text = text[3:]
    if text.endswith("'''"):
        text = text[:-3]
    text = text.strip()
    meaning = re.search(r'\bmeaning="([^"]*)"', opening_tag)
    meaning = html.unescape(meaning.group(1)) if meaning else ''
    return tclib.GenerateMessageId(text, meaning)


def _apply_edits(src):
    for name, edits in _EDITS.items():
        text = _read(src / name)
        for old, new, expected in edits:
            found = text.count(old)
            if found != expected:
                raise BrandingError(f'{name}: expected {expected}x {old!r}, found {found}')
            text = text.replace(old, new)
        _write(src / name, text)


def _apply_strings(src):
    sys.path.insert(0, str(src / 'tools' / 'grit'))
    from grit.extern import tclib  # pylint: disable=import-outside-toplevel,import-error
    sys.path.pop(0)

    for message_files, xtb_dir, xtb_glob in _STRINGS:
        new_ids = {}

        def rebrand_message(match):
            opening, body, closing = match.groups()
            renamed = _rename(body)
            if renamed != body:
                new_ids[_message_id(tclib, opening, body)] = \
                    _message_id(tclib, opening, renamed)  # pylint: disable=cell-var-from-loop
            return opening + renamed + closing

        for name in message_files:
            _write(src / name, _MESSAGE.sub(rebrand_message, _read(src / name)))
        if not new_ids:
            raise BrandingError(f'No product names found in {message_files}')

        translations = sorted((src / xtb_dir).glob(xtb_glob))
        if not translations:
            raise BrandingError(f'No translations found: {xtb_dir}/{xtb_glob}')
        moved = 0

        def rebrand_translation(match):
            nonlocal moved
            start, old_id, middle, body, closing = match.groups()
            if old_id not in new_ids:  # pylint: disable=cell-var-from-loop
                return match.group(0)
            moved += 1
            return start + new_ids[old_id] + middle + _rename(body) + closing  # pylint: disable=cell-var-from-loop

        for path in translations:
            _write(path, _TRANSLATION.sub(rebrand_translation, _read(path)))
        if not moved:
            raise BrandingError(f'No translation matched in {xtb_dir}: did the id format change?')
        print(f'{message_files[0]}: {len(new_ids)} messages, {moved} translations '
              f'in {len(translations)} languages')


def _apply_assets(src):
    assets = [path for path in _ASSETS.rglob('*') if path.is_file()]
    if not assets:
        raise BrandingError(f'No artwork found in {_ASSETS}')
    for asset in assets:
        target = src / asset.relative_to(_ASSETS)
        if not target.is_file():
            raise BrandingError(f'Artwork no longer used by Chromium: {target}')
        shutil.copyfile(asset, target)
    print(f'{len(assets)} artwork files replaced')


def update_assets(src):
    """
    Brings the artwork of an already branded tree up to date, so a new icon does not need a
    whole new build. Resource scripts naming a changed file are touched: ninja may not know
    that they embed it.
    """
    src = Path(src)
    changed = set()
    for asset in (path for path in _ASSETS.rglob('*') if path.is_file()):
        target = src / asset.relative_to(_ASSETS)
        if not target.is_file():
            raise BrandingError(f'Artwork no longer used by Chromium: {target}')
        if target.read_bytes() != asset.read_bytes():
            shutil.copyfile(asset, target)
            changed.add(asset.name.lower())
    icons = {name for name in changed if name.endswith('.ico')}
    scripts = []
    if icons:
        for script in (src / 'chrome').rglob('*.rc'):
            text = script.read_bytes().replace(b'\0', b'').decode('latin-1').lower()
            if any(name in text for name in icons):
                os.utime(script)
                scripts.append(script.relative_to(src).as_posix())
        if not scripts:
            raise BrandingError(f'No resource script uses {sorted(icons)}')
    print(f'Artwork updated: {sorted(changed)}; resource scripts: {sorted(scripts)}')


def apply_branding(src):
    """Brands the source tree at src"""
    src = Path(src)
    _apply_edits(src)
    _apply_strings(src)
    _apply_assets(src)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    apply_branding(sys.argv[1])
