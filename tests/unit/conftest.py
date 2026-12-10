"""A tkinter window for the launcher tests.

One Tk is shared by the whole test run: on Windows, creating Tk again and
again in one process sometimes fails to find Tcl's init files. Each test gets
its own Toplevel window inside it, destroyed after the test.
"""

import tkinter as tk

import pytest


@pytest.fixture(scope="session")
def tk_root():
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"no display for tkinter: {error}")
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def window(tk_root):
    top = tk.Toplevel(tk_root)
    top.withdraw()
    yield top
    top.destroy()
