"""Application composition root: construct storage and UI."""
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from pathlib import Path
import tkinter as tk
from tkinter import messagebox
from app.infrastructure.database import initialize, open_db
from contextlib import closing
from app.ui.window import Catalog

def self_test():
    """Verify frozen imports, Tk and catalog construction without opening real data."""
    from PIL import Image
    import send2trash
    if sys.platform in {"darwin", "win32"}:
        from app.infrastructure.connection_credentials import native_backend
        # Import the packaged backend without reading or writing real credentials.
        assert native_backend() is not None
    assert Image is not None
    assert not send2trash.send2trash.__module__.endswith('.legacy')
    with TemporaryDirectory() as temporary:
        database = Path(temporary) / 'test.sqlite3'
        initialize(database)
        window = tk.Tk()
        window.withdraw()
        catalog = Catalog(window, database)
        window.update_idletasks()
        assert catalog.summary.get().startswith('0 drives')
        assert catalog.app_icon.width() > 0
        if window.tk.call("tk", "windowingsystem") == "aqua":
            menu = catalog.native_menu
            assert menu.entrycget("View", "label") == "View"
            view_menu = window.nametowidget(menu.entrycget("View", "menu"))
            assert view_menu.entrycget("Zoom In", "accelerator") == "Command-+"
            assert view_menu.entrycget("Actual Size", "accelerator") == "Command-0"
            assert str(menu.entrycget("Window", "menu")).endswith(".window")
        with closing(open_db(database)) as db, db:
            db.execute('INSERT INTO drives VALUES(?,?,?)', ('Sample', temporary, 'test'))
            db.execute('INSERT INTO files VALUES(?,?,?,?,?,?)', ('Sample', 'Example.Show.S02E04.mkv', 5, 'episode:example', 1080, '1080P'))
            db.execute('INSERT INTO file_details VALUES(?,?,?,?)', ('Sample', 'Example.Show.S02E04.mkv', '{"Show": "Example Show", "Season": "2", "Episode": "4"}', None))
        catalog.load_drives()
        catalog.navigation.selection_set('TV shows')
        catalog.select_category()
        window.update()
        assert not catalog.catalog.get_children()  # Covers do not build a hidden inventory.
        show = next(iter(catalog.grid_view.buttons))
        assert show == ("show", "example show")
        catalog.grid_view.buttons[show].invoke()
        assert catalog.grid_view.current_show.key == "example show"
        assert show in catalog.grid_view.buttons
        catalog.show_inspector.focus_episodes()
        assert catalog.selected_entry()[1] == 'Example.Show.S02E04.mkv'
        catalog.grid_view.load_artwork([catalog.grid_view.current_show])
        deadline = monotonic() + 3
        while catalog.grid_view.images[show] is catalog.grid_view.placeholders["TV shows"] and monotonic() < deadline:
            window.update()
            sleep(.01)
        assert catalog.grid_view.images[show] is not catalog.grid_view.placeholders["TV shows"]
        from app.ui.online_lookup import open_lookup
        dialog = open_lookup(window, catalog.service, 'TV shows', 'Example.Show.S02E04.mkv', {},
                             lambda *_: None, lambda: '', lambda _: None)
        window.update_idletasks()
        assert dialog.title() == 'Look up online metadata'
        dialog.destroy()
        catalog.grid_view.back()
        assert catalog.grid_view.current_show is None and show in catalog.grid_view.buttons
        catalog.inventory_view.set("List")
        catalog.change_inventory_view()
        row = catalog.catalog.get_children()[0]
        assert catalog.catalog.set(row, 'Show') == 'Example Show'
        assert catalog.catalog.set(row, 'Season') == '2'
        catalog.catalog.selection_set(row)
        catalog.update_inspector()
        assert 'Episode: 4' in catalog.inspector_text.get()
        catalog.navigation.selection_set('All types')
        catalog.select_category()
        assert 'Show' not in catalog.catalog['columns']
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
