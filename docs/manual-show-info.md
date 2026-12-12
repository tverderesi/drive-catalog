# Manual collection information

TV shows are grouped by the normalized show name already used by the catalog.
The optional display title, year, genre, overview, and cover belong to that
group, not to its episodes. Renaming a display title does not regroup files.
If you change an episode's **Show** metadata, that episode belongs to the new
group; it does not carry another show's custom details to the new group.
Overrides are local and can remain after all episodes are offline or removed.

Use a selected local image, not a URL. Drive Catalog scales it down, discards
embedded metadata, and stores only a small PNG. Keeping, replacing, and
removing a cover are distinct. Removing a show's manual cover falls back to
its available episode artwork or generated cover. Changing a file's artwork
does not set the TV show's cover; removing saved file artwork allows an
ordinary rescan to rediscover embedded or sidecar artwork later. Neither
operation writes media tags or modifies the source files.
