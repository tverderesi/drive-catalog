-- One SQLite statement keeps discovery, membership counts, and rows in the
-- same snapshot. Qualification does not change membership in the chosen groups.
WITH source AS (
    SELECT f.drive, f.path, replace(f.path, char(92), '/') AS relative_path,
           f.match_key, f.quality, f.size, f.resolution,
           CASE WHEN length(CAST(d.fields AS blob)) <= 16384 AND json_valid(d.fields)
                THEN d.fields END AS metadata
    FROM files f
    JOIN drives ON drives.label = f.drive
    LEFT JOIN file_details d ON d.drive = f.drive AND d.path = f.path
), eligible AS (
    SELECT * FROM source
    WHERE typeof(size) = 'integer' AND size >= 0
      AND typeof(quality) = 'integer' AND quality BETWEEN 0 AND 4320
      AND typeof(drive) = 'text' AND length(drive) BETWEEN 1 AND 255
      AND typeof(resolution) = 'text' AND length(resolution) <= 128
      AND typeof(match_key) = 'text' AND length(match_key) BETWEEN 1 AND 1200
      AND (match_key GLOB 'file:?*' OR match_key GLOB 'video:?*' OR match_key GLOB 'episode:?*')
      AND instr(match_key, char(0)) = 0
      AND length(relative_path) BETWEEN 1 AND 2048
      AND instr(relative_path, char(0)) = 0 AND instr(relative_path, ':') = 0
      AND instr('/' || relative_path || '/', '//') = 0
      AND instr('/' || relative_path || '/', '/../') = 0
      AND instr('/' || relative_path || '/', '/./') = 0
), groups AS (
    SELECT match_key, COUNT(*) AS total_copies
    FROM eligible
    GROUP BY match_key
    HAVING COUNT(*) > 1 AND MAX(CASE WHEN
        (?1 = '' OR (json_type(metadata, '$.Title') = 'text'
                      AND instr(lower(json_extract(metadata, '$.Title')), lower(?1)) > 0))
        AND (?2 = '' OR drive = ?2)
        AND (?3 = '' OR json_extract(metadata, '$.Category') = ?3)
    THEN 1 ELSE 0 END) = 1
    ORDER BY match_key
    LIMIT (?4 + 1) OFFSET ?5
), selected AS (
    SELECT match_key, total_copies FROM groups ORDER BY match_key LIMIT ?4
), ranked AS (
    SELECT e.drive, e.relative_path, e.size, e.resolution, e.quality, e.match_key, s.total_copies,
           row_number() OVER (PARTITION BY e.match_key ORDER BY e.quality DESC, e.drive, e.path) AS copy_rank
    FROM eligible e JOIN selected s USING (match_key)
)
SELECT match_key, total_copies, drive, relative_path, size, resolution, quality,
       (SELECT COUNT(*) > ?4 FROM groups) AS has_more
FROM ranked
WHERE copy_rank <= 50
ORDER BY match_key, copy_rank
