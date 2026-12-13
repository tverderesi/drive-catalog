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

## Look up a show in TVmaze

Select a TV show cover and choose **Look up show info**. Search TVmaze, pick
the correct result by title and premiere date, then **Preview show info**.
The preview shows the title, year, genres, description and any available
cover. Select **Save show info** and confirm to update only that show's
catalog record. Fields or artwork missing from TVmaze keep existing values.
If someone updates the show record after preview, preview it again to save.

This does not require an episode selection or change any episode titles,
descriptions, artwork or original files. For the separate workflow,
see [Fetch episode metadata](show-episode-metadata.md).
Metadata is from [TVmaze](https://www.tvmaze.com/api) under CC BY-SA.
