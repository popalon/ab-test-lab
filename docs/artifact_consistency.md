# Persisted results and artifact consistency

A successful analysis is committed before export. An export error propagates to the caller but leaves that completed result and decision intact. Re-export from the saved run; recalculation is unnecessary.

JSON and HTML are staged in sibling temporary files. Only fully rendered files are published. New destinations use atomic no-clobber links; existing registered artifact paths are immutable. Explicit overwrite is permitted only for an unregistered destination, with a backup for rollback. The registry inserts the full export batch in one DuckDB transaction. Handled rendering, publication or registration errors roll back the file batch and preserve previous files. UI and CLI share this path.

This is not a distributed transaction spanning the filesystem and DuckDB. Process termination, power loss or a failed rollback can leave unregistered files or a backup requiring inspection. No cross-process export lock or automatic crash recovery is claimed. Use a fresh path for each run, verify stored SHA-256 values, and inspect any leftover .ab-test-lab-* files before retrying. Do not delete the persisted result merely because export failed.

Regression coverage includes HTML write failure, second-file publication failure, registry failure, transaction rollback after a partial insert, preservation of existing registered files and restoration of an explicitly overwritten unregistered file.

If a registered HTML file was deleted, the UI can explicitly regenerate it from the saved result and update the same artifact record and SHA transactionally. Existing registered files are never silently overwritten. This narrow repair does not provide general crash recovery.
