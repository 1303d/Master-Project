# O*NET attribution

This project uses information from the **O*NET 31.0 Database** (August 2026 release) by the U.S. Department of Labor,
Employment and Training Administration (USDOL/ETA). Used under the
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license. O*NET® is a trademark of USDOL/ETA.
The project changed the information: it embeds DWA titles and task statements and maps job-posting tasks to them.
USDOL/ETA has not approved, endorsed or tested these changes.

- Source: https://www.onetcenter.org/dl_files/database/db_31_0_text.zip (license: https://www.onetcenter.org/license_db.html)
- Downloaded 2026-12-03 to `data/external/onet/31.0/` (gitignored). Version, URL, date and file hashes:
  `data/external/onet/onet_31.0_manifest.json`, copied into `reports/task_taxonomy/2026-12-03-slice/metrics.json` (`inputs.onet`).
- Files used: Task Statements, Tasks to DWAs, GWAs to IWAs to DWAs, GWAs to IWAs, Work Activities, Occupation Data.
  Since 2026-12-04 (O*NET mapping v3) also 'Job Titles.txt' (31.0's name for 'Alternate Titles.txt'; same zip, hash in
  the manifest) to match posting titles to occupations.
  O*NET 31.0 has no separate "DWA Reference" / "IWA Reference" files; the two "GWAs to IWAs" files hold the same IDs
  and titles.
