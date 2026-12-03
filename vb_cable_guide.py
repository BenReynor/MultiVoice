"""Windows VB-CABLE installation and detection guide."""
import webbrowser

import customtkinter as ctk

import tts_engine
from idioma import t

DOWNLOAD_URL = 'https://vb-audio.com/Cable/'


class VBCableGuide:
    def __init__(self, app):
        self.app = app
        self.win = ctk.CTkToplevel(app.root)
        self.win.title(t('Set up VB-CABLE'))
        self.win.geometry('620x460')
        self.win.configure(fg_color=app._col('--bg'))
        body = ctk.CTkFrame(self.win, fg_color='transparent')
        body.pack(fill='both', expand=True, padx=24, pady=20)
        for text in (
            t('VB-CABLE is a virtual audio cable: MultiVoice plays into CABLE Input and your calling app receives CABLE Output as a microphone.'),  # noqa: E501
            t('1. Open the official VB-Audio download page and download VB-CABLE for Windows.'),
            t('2. Extract the download, then run the installer as administrator.'),
            t('3. Restart Windows to finish installing the driver. Then open MultiVoice and select CABLE Output in your calling app.'),  # noqa: E501
        ):
            ctk.CTkLabel(body, text=text, text_color=app._col('--text'),
                         wraplength=550, justify='left', anchor='w').pack(fill='x', pady=8)
        download = ctk.CTkButton(body, text=t('Open official download page'),
                                 command=lambda: webbrowser.open(DOWNLOAD_URL))
        app._paint_button(download, True)
        download.pack(anchor='w', pady=8)
        check = ctk.CTkButton(body, text=t('Check again'), command=self.check_again)
        app._paint_button(check, True)
        check.pack(anchor='w', pady=8)
        self.result = ctk.CTkLabel(body, text='', text_color=app._col('--text'),
                                   wraplength=550, justify='left')
        self.result.pack(anchor='w', pady=8)

    def check_again(self):
        found = tts_engine.find_vb_cable(refresh=True)
        if found:
            message = t('🎤 Virtual cable: {name}', name=found[1])
            self.app.set_status(message)
        else:
            message = t('VB-CABLE was not found. Complete the steps above, then check again.')
        self.result.configure(text=message)
