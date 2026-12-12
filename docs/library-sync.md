# Share the catalog between computers

Use **Library Sync** → **Choose sync folder** on each device. Pick the same
shared or cloud-synced folder using the respective local path. On the device
that has scanned your drives, click **Publish this device** and confirm the
contents you want to share. On the other computer, open **Library Sync** and
search the published copies. The viewer refreshes every eight seconds while
open. After a successful manual publish, you can turn on **Keep publishing changes while open** for that exact folder and options. It starts off, resets on option changes, and stops when the Sync window closes. A cloud client still needs to finish downloading the snapshot.

A snapshot contains drive labels, relative file names, catalog metadata, and
optionally cached covers. It does not share the actual files, mounted paths,
credentials, or the Notes field. Treat the folder as private because filenames
and artwork may themselves be personal. There is no Google/OneDrive login in
the app: a local folder is enough, and the cloud client handles any transfer.

Each publisher owns a separate snapshot. Publishing again replaces that
device's previous version atomically; two devices named Archive do not get
combined. The viewer never imports into or edits either local SQLite catalog,
and it offers no physical file operations. Edits stay with the publishing
device until it publishes again. This is read-only synchronization of catalog
views, not a two-way merge or a media backup.

The reader validates the version, device identity, relative paths, and limits
before replacing what it displays. An incomplete file keeps its last good
in-memory version. The current limits are 50,000 file entries per snapshot,
12 publishing devices, and a bounded combined read.

State: **unlinked → reading → current or waiting**. A refresh replaces a
device's displayed snapshot only after complete validation. Publishing uses
a single database read transaction and preserves the previous snapshot if its
new staged file cannot be written.
