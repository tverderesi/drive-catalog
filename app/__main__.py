"""Application composition root: construct storage and UI."""
import sqlite3
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
import tkinter as tk
from tkinter import messagebox
from app.infrastructure.database import initialize
from app.ui.window import Catalog

def self_test():
    """Verify frozen imports, Tk and catalog construction without opening real data."""
    from PIL import Image
    assert Image is not None
    with TemporaryDirectory() as temporary:
        database = Path(temporary) / 'test.sqlite3'
        initialize(database)
        window = tk.Tk()
        window.withdraw()
        catalog = Catalog(window, database)
        window.update_idletasks()
        assert catalog.summary.get().startswith('0 drives')
        assert catalog.app_icon.width() > 0
        window.destroy()


def main():
    if '--self-test' in sys.argv:
        self_test()
        return
    data = Path.home() / ".drive-catalog" / "catalog.sqlite3"
    window = tk.Tk()
    try:
        initialize(data)
        Catalog(window, data)
    except (OSError, sqlite3.Error) as error:
        messagebox.showerror("Could not open Drive Catalog", str(error), parent=window)
        window.destroy()
    else:
        window.mainloop()


if __name__ == "__main__":
    main()
