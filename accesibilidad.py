"""Keyboard navigation and focus visibility for CustomTkinter controls."""
import tkinter as tk

import customtkinter as ctk


def instalar(app):
    def mapped(event):
        widget = event.widget
        if isinstance(widget, (ctk.CTkEntry, ctk.CTkTextbox)):
            if getattr(widget, '_keyboard_ready', False):
                return
            widget._keyboard_ready = True
            inner = widget._entry if isinstance(widget, ctk.CTkEntry) else widget._textbox
            inner.bind('<FocusIn>', lambda e: tk.Frame.configure(
                widget, highlightthickness=2, highlightcolor=app._col('--focus')), add='+')
            inner.bind('<FocusOut>', lambda e: tk.Frame.configure(
                widget, highlightthickness=0), add='+')
            return
        types = (ctk.CTkButton, ctk.CTkOptionMenu, ctk.CTkComboBox,
                 ctk.CTkCheckBox, ctk.CTkSwitch, ctk.CTkRadioButton, ctk.CTkSlider)
        if not isinstance(widget, types) or getattr(widget, '_keyboard_ready', False):
            return
        widget._keyboard_ready = True
        takefocus = widget.register(lambda _: widget.winfo_viewable()
                                    and str(widget.cget('state')) != 'disabled')
        tk.Frame.configure(widget, takefocus=takefocus, highlightthickness=0,
                           highlightcolor=app._col('--focus'))

        tk.Misc.bind(widget, "<FocusIn>", lambda e: tk.Frame.configure(
            widget, highlightthickness=2, highlightcolor=app._col("--focus")), add="+")
        tk.Misc.bind(widget, "<FocusOut>", lambda e: tk.Frame.configure(
            widget, highlightthickness=0), add="+")

        def activate(event):
            if str(widget.cget('state')) == 'disabled':
                return 'break'
            if isinstance(widget, (ctk.CTkOptionMenu, ctk.CTkComboBox)):
                widget._open_dropdown_menu()
                menu = widget._dropdown_menu
                if menu.winfo_viewable():
                    widget.tk.call('tk::MenuFirstEntry', menu)
            elif isinstance(widget, ctk.CTkButton):
                widget.invoke()
            elif isinstance(widget, (ctk.CTkCheckBox, ctk.CTkSwitch)):
                widget.toggle()
            elif isinstance(widget, ctk.CTkRadioButton):
                widget.invoke()
            return 'break'

        if not isinstance(widget, ctk.CTkSlider):
            for key in ('<Return>', '<space>'):
                tk.Misc.bind(widget, key, activate)
            if isinstance(widget, ctk.CTkOptionMenu):
                def cycle(event):
                    options = widget.cget('values')
                    if str(widget.cget('state')) != 'disabled' and options:
                        current = widget.get()
                        index = options.index(current) if current in options else 0
                        index += 1 if event.keysym == 'Down' else -1
                        widget._dropdown_callback(options[index % len(options)])
                    return 'break'

                for key in ('<Up>', '<Down>'):
                    tk.Misc.bind(widget, key, cycle)
        else:
            def step(event):
                if str(widget.cget('state')) == 'disabled':
                    return 'break'
                if event.keysym in ('Home', 'End'):
                    value = widget._from_ if event.keysym == 'Home' else widget._to
                else:
                    delta = (widget._to - widget._from_) / (widget._number_of_steps or 100)
                    value = widget.get() + (delta if event.keysym in ('Right', 'Up') else -delta)
                widget.set(value)
                if widget._command:
                    widget._command(widget.get())
                return 'break'
            for key in ('<Left>', '<Right>', '<Up>', '<Down>', '<Home>', '<End>'):
                tk.Misc.bind(widget, key, step)

    def focused(event):
        widget = event.widget
        # Scroll every containing canvas, including nested scrollable frames.
        if not isinstance(widget, tk.Misc):
            return
        parent = widget.master
        while parent is not None:
            if isinstance(parent, tk.Canvas):
                parent.update_idletasks()
                region = parent.bbox('all')
                if region:
                    top = widget.winfo_rooty() - parent.winfo_rooty()
                    bottom = top + widget.winfo_height()
                    offset = parent.canvasy(0)
                    if top < 24:
                        parent.yview_moveto(max(0, (offset + top - 24) / max(1, region[3])))
                    elif bottom > parent.winfo_height() - 24:
                        parent.yview_moveto(max(0, (offset + bottom - parent.winfo_height() + 24) / max(1, region[3])))
            parent = parent.master

    app.root.bind_all('<Map>', mapped, add='+')
    app.root.bind_all('<FocusIn>', focused, add='+')


def move_focus(widget):
    tk.Misc.focus_set(widget)
    return 'break'


def tooltip(widget, text, font):
    """Show the same accessible name on hover and keyboard focus."""
    tip = None

    def show(event):
        nonlocal tip
        if tip is not None:
            return
        tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{widget.winfo_rootx()}+{widget.winfo_rooty() + widget.winfo_height()}")
        tk.Label(tip, text=text, font=font, relief='solid', borderwidth=1, padx=5, pady=2).pack()

    def hide(event):
        nonlocal tip
        if tip is not None:
            tip.destroy()
            tip = None

    for target in (widget, widget._canvas, widget._text_label):
        if target is not None:
            target.bind('<Enter>', show, add='+')
            target.bind('<Leave>', hide, add='+')
    tk.Misc.bind(widget, '<FocusIn>', show, add='+')
    tk.Misc.bind(widget, '<FocusOut>', hide, add='+')
    tk.Misc.bind(widget, '<Destroy>', hide, add='+')
