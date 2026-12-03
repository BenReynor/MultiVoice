import sys
from types import SimpleNamespace

import tts_engine
from vb_cable_guide import VBCableGuide


def test_detects_output_and_refreshes_devices(monkeypatch):
    devices = [dict(name='CABLE Output (VB-Audio)', max_output_channels=0),
               dict(name='Speakers', max_output_channels=2)]
    calls = []
    sd = SimpleNamespace(query_devices=lambda: devices,
                         _terminate=lambda: calls.append('terminate'),
                         _initialize=lambda: calls.append('initialize'))
    monkeypatch.setitem(sys.modules, 'sounddevice', sd)
    monkeypatch.setattr(tts_engine.sys, 'platform', 'win32')
    assert tts_engine.find_vb_cable() is None
    devices.append(dict(name='CABLE Input (VB-Audio Virtual Cable)', max_output_channels=2))
    assert tts_engine.find_vb_cable(refresh=True) == (2, devices[2]['name'])
    assert calls == ['terminate', 'initialize']


def test_check_again_updates_status(monkeypatch):
    found = [None]
    monkeypatch.setattr(tts_engine, 'find_vb_cable', lambda refresh: found[0])
    messages = []
    guide = object.__new__(VBCableGuide)
    guide.app = SimpleNamespace(set_status=messages.append)
    guide.result = SimpleNamespace(configure=lambda **kw: messages.append(kw['text']))
    guide.check_again()
    assert 'not found' in messages[-1]
    found[0] = (1, 'CABLE Input')
    guide.check_again()
    assert 'CABLE Input' in messages[-1]
    assert 'CABLE Input' in messages[-2]
