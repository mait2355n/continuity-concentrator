"""Transactional, version-preserving local continuity register."""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterator

from .records import (
    ContinuityError, METADATA_FIELDS, canonical_json, identity, normalize_record,
    utc_now, _object, _project_id, _revision, _text, _timestamp,
)


STORE_VERSION = 1
BACKUP_VERSION = "continuity-register-backup/v1"
_PROJECT_FIELDS = {"project_id", "label", "root", "created_at"}
_MOVE_FIELDS = {"project_id", "sequence", "old_root", "new_root", "relocated_at"}


def _time(value: str) -> datetime:
    return datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)


def _json(value: str) -> dict:
    try:
        result = json.loads(value)
        if not isinstance(result, dict):
            raise ValueError("stored payload is not an object")
        return result
    except (ValueError, TypeError) as error:
        raise ContinuityError("store_corrupt", "Stored JSON cannot be decoded.") from error


def _absolute_root(value: Any, *, exists: bool) -> str:
    try:
        path = Path(value)
        if exists:
            resolved = path.expanduser().resolve(strict=True)
            if not resolved.is_dir():
                raise ValueError("not a directory")
            return str(resolved)
        if not isinstance(value, str) or not path.is_absolute() or str(path) != value:
            raise ValueError("root must be canonical absolute text")
        if ".." in path.parts or "." in path.parts or "\x00" in value:
            raise ValueError("root contains traversal")
        return value
    except (OSError, ValueError, TypeError, RuntimeError) as error:
        raise ContinuityError("project_root_invalid", "Project root must be an explicit canonical directory.",
                              {"root": str(value)}, "Choose an existing project directory.") from error


def _validate_project(value: Any) -> dict:
    _object(value, "project", _PROJECT_FIELDS, _PROJECT_FIELDS)
    return {"project_id": _project_id(value["project_id"]),
            "label": _text(value["label"], "project.label", maximum=500),
            "root": _absolute_root(value["root"], exists=False),
            "created_at": _timestamp(value["created_at"], "project.created_at")}


class Register:
    def __init__(self, store: Path):
        self.store = Path(store).expanduser().resolve()
        self.path = self.store / "register.sqlite3"

    @contextmanager
    def _connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        if not self.path.is_file():
            raise ContinuityError("store_not_initialized", "No initialized register exists at the selected store.",
                                  {"store": str(self.store)}, "Initialize this explicit store first.")
        connection = None
        try:
            mode = "rw" if write else "ro"
            connection = sqlite3.connect(self.path.as_uri() + "?mode=" + mode, uri=True, timeout=30,
                                         isolation_level=None)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            self._check_version(connection)
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection
            connection.commit()
        except sqlite3.Error as error:
            if connection is not None:
                connection.rollback()
            raise ContinuityError("store_error", "Register transaction failed and was rolled back.",
                                  {"reason": str(error)}, "Check the store, then retry with current revisions.") from error
        except BaseException:
            if connection is not None:
                connection.rollback()
            raise
        finally:
            if connection is not None:
                connection.close()

    @staticmethod
    def _check_version(connection: sqlite3.Connection) -> str:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version != STORE_VERSION:
            raise ContinuityError("store_version_incompatible", "Register schema version is incompatible.",
                                  {"expected": STORE_VERSION, "actual": version})
        try:
            row = connection.execute("SELECT value FROM metadata WHERE key='store_id'").fetchone()
            if row is None or identity(row[0]) != row[0]:
                raise ValueError("missing or noncanonical store id")
        except (sqlite3.Error, ValueError) as error:
            raise ContinuityError("store_corrupt", "Register identity metadata is invalid.") from error
        return row[0]

    def initialize(self) -> dict:
        connection = None
        try:
            self.store.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.path, timeout=30, isolation_level=None)
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("BEGIN IMMEDIATE")
            tables = connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if tables or version:
                store_id = self._check_version(connection)
            else:
                connection.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                connection.execute("CREATE TABLE projects (project_id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
                connection.execute("""CREATE TABLE records (
                    entity_id TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision > 0),
                    project_id TEXT NOT NULL REFERENCES projects(project_id), payload TEXT NOT NULL,
                    PRIMARY KEY (entity_id, revision))""")
                connection.execute("CREATE INDEX records_project ON records(project_id, entity_id, revision)")
                connection.execute("""CREATE TABLE project_history (
                    project_id TEXT NOT NULL REFERENCES projects(project_id), sequence INTEGER NOT NULL,
                    payload TEXT NOT NULL, PRIMARY KEY(project_id, sequence))""")
                for table in ("records", "project_history"):
                    for operation in ("UPDATE", "DELETE"):
                        connection.execute(f"""CREATE TRIGGER {table}_immutable_{operation.lower()}
                            BEFORE {operation} ON {table} BEGIN
                            SELECT RAISE(ABORT, 'immutable continuity history'); END""")
                store_id = str(uuid.uuid4())
                connection.execute("INSERT INTO metadata VALUES ('store_id', ?)", (store_id,))
                connection.execute(f"PRAGMA user_version = {STORE_VERSION}")
            connection.commit()
            return {"schema_version": "continuity-register/v1", "store_id": store_id, "store": str(self.store)}
        except (sqlite3.Error, OSError) as error:
            if connection is not None:
                connection.rollback()
            raise ContinuityError("store_error", "Register initialization failed.", {"reason": str(error)}) from error
        except BaseException:
            if connection is not None:
                connection.rollback()
            raise
        finally:
            if connection is not None:
                connection.close()

    @staticmethod
    def _project(connection: sqlite3.Connection, project_id: str) -> dict:
        _project_id(project_id)
        row = connection.execute("SELECT payload FROM projects WHERE project_id=?", (project_id,)).fetchone()
        if row is None:
            raise ContinuityError("project_not_found", "Project binding does not exist.", {"project_id": project_id})
        return _json(row[0])

    def add_project(self, project_id: str, root: Path, label: str | None = None) -> dict:
        _project_id(project_id)
        root_text = _absolute_root(root, exists=True)
        if label is not None:
            _text(label, "project.label", maximum=500)
        with self._connection(write=True) as connection:
            row = connection.execute("SELECT payload FROM projects WHERE project_id=?", (project_id,)).fetchone()
            if row:
                existing = _json(row[0])
                if existing["root"] == root_text and (label is None or existing["label"] == label):
                    return existing
                raise ContinuityError("project_binding_conflict", "Existing project binding cannot be replaced by add.",
                                      {"project_id": project_id}, "Use explicit relocation to change the project root.")
            project = {"project_id": project_id, "label": label if label is not None else project_id,
                       "root": root_text, "created_at": utc_now()}
            connection.execute("INSERT INTO projects VALUES (?, ?)", (project_id, canonical_json(project)))
            return project

    def projects(self) -> list[dict]:
        with self._connection() as connection:
            return [_json(row[0]) for row in connection.execute("SELECT payload FROM projects ORDER BY project_id")]

    def project(self, project_id: str) -> dict:
        with self._connection() as connection:
            return self._project(connection, project_id)

    def put(self, payload: dict, *, project_id: str, expected_revision: int | None = None,
            _before_commit: Callable[[sqlite3.Connection], None] | None = None) -> dict:
        record = normalize_record(payload, project_id)
        expectations = None if expected_revision is None else {record["entity_id"]: expected_revision}
        return self.put_many([record], project_id=project_id, expected_revisions=expectations,
                             _before_commit=_before_commit)[0]

    def put_many(self, payloads: list[dict], *, project_id: str,
                 expected_revisions: dict[str, int] | None = None,
                 _before_commit: Callable[[sqlite3.Connection], None] | None = None) -> list[dict]:
        if not isinstance(payloads, list):
            raise ContinuityError("record_invalid", "Batch payload must be an array of records.")
        records = [normalize_record(payload, project_id) for payload in payloads]
        entity_ids = [record["entity_id"] for record in records]
        if len(set(entity_ids)) != len(entity_ids):
            raise ContinuityError("batch_identity_duplicate", "One batch cannot write the same entity twice.")
        expectations: dict[str, int] = {}
        if expected_revisions is not None:
            if not isinstance(expected_revisions, dict):
                raise ContinuityError("record_invalid", "expected_revisions must map UUIDs to positive integers.")
            for ref, revision in expected_revisions.items():
                normalized = identity(ref)
                if ref != normalized or normalized in expectations:
                    raise ContinuityError("record_invalid", "Expected-revision keys must be canonical UUIDs.")
                expectations[normalized] = _revision(revision, "expected_revision")
            if set(expectations) - set(entity_ids):
                raise ContinuityError("record_invalid", "Expected revision names an entity outside the batch.")
        with self._connection(write=True) as connection:
            self._project(connection, project_id)
            result = []
            for record in records:
                entity_id = record["entity_id"]
                row = connection.execute("SELECT payload FROM records WHERE entity_id=? ORDER BY revision DESC LIMIT 1",
                                         (entity_id,)).fetchone()
                previous = _json(row[0]) if row else None
                expected = expectations.get(entity_id)
                if previous is not None and previous["project_id"] != project_id:
                    raise ContinuityError("record_project_conflict", "UUID already belongs to another project.",
                                          {"entity_id": entity_id, "project_id": project_id})
                if previous is not None and expected is None:
                    raise ContinuityError("expected_revision_required", "An update requires the exact latest revision.",
                                          {"entity_id": entity_id, "current_revision": previous["revision"]})
                current = previous["revision"] if previous is not None else None
                if expected != current:
                    raise ContinuityError("revision_conflict", "Expected revision differs from committed state.",
                                          {"entity_id": entity_id, "expected_revision": expected, "current_revision": current})
                if previous is not None:
                    old_core = {key: value for key, value in previous.items() if key not in METADATA_FIELDS}
                    if canonical_json(old_core) == canonical_json(record):
                        result.append(previous)
                        continue
                now = utc_now()
                if previous is not None and _time(now) < _time(previous["updated_at"]):
                    now = previous["updated_at"]
                saved = dict(record, revision=1 if previous is None else previous["revision"] + 1,
                             created_at=now if previous is None else previous["created_at"], updated_at=now)
                self._insert_record(connection, saved)
                result.append(saved)
            latest = [_json(row[0]) for row in connection.execute(
                "SELECT r.payload FROM records r WHERE r.revision=(SELECT MAX(x.revision) FROM records x WHERE x.entity_id=r.entity_id)")]
            self._check_source_locators(latest)
            # Revalidate external observations under the write lock, including
            # no-op writes. A failed check rolls back any inserted revisions.
            if _before_commit is not None:
                _before_commit(connection)
            return result

    @staticmethod
    def _check_source_locators(latest_records: list[dict]) -> None:
        locators: dict[tuple[str, str], str] = {}
        for record in latest_records:
            origin = record.get("origin")
            if record["kind"] != "source" or origin is None or origin.get("kind") != "file":
                continue
            key = (record["project_id"], origin["path"])
            existing = locators.get(key)
            if existing is not None and existing != record["entity_id"]:
                raise ContinuityError("source_locator_conflict", "Latest source records cannot share one project file locator.",
                                      {"project_id": key[0], "path": key[1], "entity_ids": sorted([existing, record["entity_id"]])},
                                      "Reload the existing source identity and update with its current revision.")
            locators[key] = record["entity_id"]

    @staticmethod
    def _insert_record(connection: sqlite3.Connection, record: dict) -> None:
        connection.execute("INSERT INTO records VALUES (?, ?, ?, ?)",
                           (record["entity_id"], record["revision"], record["project_id"], canonical_json(record)))

    @staticmethod
    def _make_handle(store_id: str, entity_id: str) -> str:
        return "@" + hashlib.sha256(f"{store_id}\0{entity_id}".encode("utf-8")).hexdigest()[:12]

    def _resolve(self, connection: sqlite3.Connection, ref: str) -> str:
        if isinstance(ref, str) and ref.startswith("@"):
            if not re.fullmatch(r"@[0-9a-f]{12}", ref):
                raise ContinuityError("reference_invalid", "Handle must have @ and 12 lowercase hexadecimal characters.")
            store_id = self._check_version(connection)
            matches = [row[0] for row in connection.execute("SELECT DISTINCT entity_id FROM records")
                       if self._make_handle(store_id, row[0]) == ref]
            if len(matches) > 1:
                raise ContinuityError("handle_collision", "Handle matches multiple identities; use the canonical UUID.")
            if not matches:
                raise ContinuityError("record_not_found", "No record in this register matches the supplied handle.", {"ref": ref})
            return matches[0]
        return identity(ref)

    @staticmethod
    def _check_project(record: dict, project_id: str | None) -> None:
        if project_id is not None:
            _project_id(project_id)
            if record["project_id"] != project_id:
                raise ContinuityError("record_project_conflict", "Record does not belong to the requested project.",
                                      {"entity_id": record["entity_id"], "project_id": project_id})

    def get(self, ref: str, *, project_id: str | None = None, revision: int | None = None) -> dict:
        if revision is not None:
            _revision(revision)
        with self._connection() as connection:
            entity_id = self._resolve(connection, ref)
            if revision is None:
                row = connection.execute("SELECT payload FROM records WHERE entity_id=? ORDER BY revision DESC LIMIT 1",
                                         (entity_id,)).fetchone()
            else:
                row = connection.execute("SELECT payload FROM records WHERE entity_id=? AND revision=?",
                                         (entity_id, revision)).fetchone()
            if row is None:
                raise ContinuityError("record_not_found", "Requested record or revision does not exist.",
                                      {"entity_id": entity_id, "revision": revision})
            result = _json(row[0])
            self._check_project(result, project_id)
            return result

    def list_records(self, project_id: str, *, include_history: bool = False) -> list[dict]:
        if type(include_history) is not bool:
            raise ContinuityError("record_invalid", "include_history must be a boolean.")
        with self._connection() as connection:
            self._project(connection, project_id)
            condition = "" if include_history else "AND r.revision=(SELECT MAX(x.revision) FROM records x WHERE x.entity_id=r.entity_id)"
            rows = connection.execute(f"SELECT r.payload FROM records r WHERE r.project_id=? {condition} ORDER BY r.entity_id,r.revision",
                                      (project_id,))
            return [_json(row[0]) for row in rows]

    def history(self, ref: str, *, project_id: str | None = None) -> list[dict]:
        with self._connection() as connection:
            entity_id = self._resolve(connection, ref)
            result = [_json(row[0]) for row in connection.execute(
                "SELECT payload FROM records WHERE entity_id=? ORDER BY revision", (entity_id,))]
            if not result:
                raise ContinuityError("record_not_found", "No revisions exist for the supplied identity.", {"entity_id": entity_id})
            self._check_project(result[0], project_id)
            return result

    def handle(self, entity_id: str) -> str:
        entity_id = identity(entity_id)
        with self._connection() as connection:
            if not connection.execute("SELECT 1 FROM records WHERE entity_id=? LIMIT 1", (entity_id,)).fetchone():
                raise ContinuityError("record_not_found", "Cannot issue a handle for an unknown record.", {"entity_id": entity_id})
            result = self._make_handle(self._check_version(connection), entity_id)
            self._resolve(connection, result)
            return result

    def relocate_project(self, project_id: str, new_root: Path, *, expected_root: str) -> dict:
        root_text = _absolute_root(new_root, exists=True)
        _absolute_root(expected_root, exists=False)
        with self._connection(write=True) as connection:
            project = self._project(connection, project_id)
            if project["root"] != expected_root:
                raise ContinuityError("project_root_conflict", "Project root differs from expected_root.",
                                      {"project_id": project_id, "expected_root": expected_root, "current_root": project["root"]})
            if project["root"] == root_text:
                return project
            previous = connection.execute(
                "SELECT sequence,payload FROM project_history WHERE project_id=? ORDER BY sequence DESC LIMIT 1",
                (project_id,)).fetchone()
            sequence = previous["sequence"] + 1 if previous is not None else 1
            previous_time = _json(previous["payload"])["relocated_at"] if previous is not None else project["created_at"]
            now = utc_now()
            if _time(now) < _time(previous_time):
                now = previous_time
            move = {"project_id": project_id, "sequence": sequence, "old_root": project["root"],
                    "new_root": root_text, "relocated_at": now}
            connection.execute("INSERT INTO project_history VALUES (?, ?, ?)", (project_id, sequence, canonical_json(move)))
            project["root"] = root_text
            connection.execute("UPDATE projects SET payload=? WHERE project_id=?", (canonical_json(project), project_id))
            return project

    def export_data(self) -> dict:
        with self._connection() as connection:
            return self._export_snapshot(connection)

    def _export_snapshot(self, connection: sqlite3.Connection) -> dict:
        metadata = dict(connection.execute("SELECT key,value FROM metadata"))
        if set(metadata) != {"store_id"}:
            raise ContinuityError("store_corrupt", "Register metadata keys do not match the active version.")
        collections = {}
        for table, columns in (("projects", ["project_id"]),
                               ("project_history", ["project_id", "sequence"]),
                               ("records", ["entity_id", "revision", "project_id"])):
            rows = connection.execute(f"SELECT {','.join(columns)},payload FROM {table} ORDER BY {','.join(columns)}")
            records = []
            for row in rows:
                record = _json(row["payload"])
                if any(record.get(column) != row[column] for column in columns):
                    raise ContinuityError("store_corrupt", "Stored payload differs from its database identity metadata.",
                                          {"table": table, "keys": {column: row[column] for column in columns}})
                records.append(record)
            collections[table] = records
        backup = {"schema_version": BACKUP_VERSION, "store_id": self._check_version(connection), **collections}
        try:
            return self._validate_backup(backup)
        except ContinuityError as error:
            raise ContinuityError("store_corrupt", "Committed register data failed integrity validation.",
                                  {"cause": error.code, "message": error.message, "detail": error.detail}) from error

    def check_integrity(self) -> dict:
        """Validate SQLite and every saved revision in one read transaction."""
        with self._connection() as connection:
            sqlite_results = [row[0] for row in connection.execute("PRAGMA integrity_check")]
            foreign_key_errors = [list(row) for row in connection.execute("PRAGMA foreign_key_check")]
            if sqlite_results != ["ok"] or foreign_key_errors:
                raise ContinuityError("store_corrupt", "SQLite integrity validation failed.",
                                      {"sqlite_integrity": sqlite_results, "foreign_key_errors": foreign_key_errors})
            backup = self._export_snapshot(connection)
            return {"valid": True, "sqlite_integrity": "ok", "store_id": backup["store_id"],
                    "project_count": len(backup["projects"]),
                    "record_count": len({record["entity_id"] for record in backup["records"]}),
                    "revision_count": len(backup["records"]), "project_history_count": len(backup["project_history"])}

    @staticmethod
    def _validate_backup(payload: Any) -> dict:
        fields = {"schema_version", "store_id", "projects", "project_history", "records"}
        _object(payload, "backup", fields, fields)
        if payload["schema_version"] != BACKUP_VERSION:
            raise ContinuityError("backup_version_incompatible", "Backup version is unsupported.")
        if identity(payload["store_id"]) != payload["store_id"]:
            raise ContinuityError("backup_invalid", "Backup store identity must be canonical UUID.")
        for field in ("projects", "project_history", "records"):
            if not isinstance(payload[field], list):
                raise ContinuityError("backup_invalid", "Backup collections must be arrays.", {"field": field})
        projects = {}
        for item in payload["projects"]:
            project = _validate_project(item)
            if project["project_id"] in projects:
                raise ContinuityError("backup_invalid", "Backup has duplicate project identity.")
            projects[project["project_id"]] = project
        histories: dict[str, list[dict]] = {}
        for item in payload["project_history"]:
            _object(item, "project_history", _MOVE_FIELDS, _MOVE_FIELDS)
            project_id = _project_id(item["project_id"])
            if project_id not in projects:
                raise ContinuityError("backup_invalid", "Relocation history names an unknown project.")
            _revision(item["sequence"], "project_history.sequence")
            _absolute_root(item["old_root"], exists=False)
            _absolute_root(item["new_root"], exists=False)
            _timestamp(item["relocated_at"], "project_history.relocated_at")
            histories.setdefault(project_id, []).append(dict(item))
        for project_id, moves in histories.items():
            moves.sort(key=lambda item: item["sequence"])
            previous_time = _time(projects[project_id]["created_at"])
            for position, move in enumerate(moves, 1):
                if (move["sequence"] != position or move["old_root"] == move["new_root"]
                        or (position > 1 and moves[position - 2]["new_root"] != move["old_root"])
                        or _time(move["relocated_at"]) < previous_time):
                    raise ContinuityError("backup_invalid", "Project relocation history is not consecutive and coherent.")
                previous_time = _time(move["relocated_at"])
            if moves[-1]["new_root"] != projects[project_id]["root"]:
                raise ContinuityError("backup_invalid", "Latest relocation does not match the exported project binding.")
        records_by_id: dict[str, list[dict]] = {}
        for item in payload["records"]:
            if not isinstance(item, dict) or not METADATA_FIELDS.issubset(item) or "project_id" not in item or "entity_id" not in item:
                raise ContinuityError("backup_invalid", "Saved record lacks identity or immutable revision metadata.")
            project_id = item["project_id"]
            if not isinstance(project_id, str) or project_id not in projects:
                raise ContinuityError("backup_invalid", "Saved record names an unknown project.")
            normalized = normalize_record(item, project_id)
            saved = dict(normalized, **{key: item[key] for key in METADATA_FIELDS})
            if canonical_json(saved) != canonical_json(item):
                raise ContinuityError("backup_invalid", "Saved record is not in the canonical normalized shape.")
            if _time(saved["updated_at"]) < _time(saved["created_at"]):
                raise ContinuityError("backup_invalid", "Record update predates its creation.")
            records_by_id.setdefault(saved["entity_id"], []).append(saved)
        for versions in records_by_id.values():
            versions.sort(key=lambda record: record["revision"])
            first = versions[0]
            previous_time = _time(first["created_at"])
            for number, record in enumerate(versions, 1):
                if (record["revision"] != number or record["project_id"] != first["project_id"]
                        or record["created_at"] != first["created_at"] or _time(record["updated_at"]) < previous_time):
                    raise ContinuityError("backup_invalid", "Record revision history is not consecutive and coherent.")
                previous_time = _time(record["updated_at"])
        Register._check_source_locators([versions[-1] for versions in records_by_id.values()])
        return {"schema_version": BACKUP_VERSION, "store_id": payload["store_id"],
                "projects": [projects[key] for key in sorted(projects)],
                "project_history": [move for key in sorted(histories) for move in histories[key]],
                "records": [record for key in sorted(records_by_id) for record in records_by_id[key]]}

    def import_data(self, payload: dict) -> dict:
        try:
            backup = self._validate_backup(payload)
        except ContinuityError as error:
            if error.code.startswith("backup_") or error.code == "source_locator_conflict":
                raise
            raise ContinuityError("backup_invalid", "Backup validation failed before import.",
                                  {"cause": error.code, "message": error.message, "detail": error.detail}) from error
        with self._connection(write=True) as connection:
            counts = [connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                      for table in ("projects", "records", "project_history")]
            if any(counts):
                raise ContinuityError("store_not_empty", "Restore requires an initialized empty register.",
                                      hint="Use a new store; import never merges or overwrites an existing register.")
            for project in backup["projects"]:
                connection.execute("INSERT INTO projects VALUES (?, ?)", (project["project_id"], canonical_json(project)))
            for move in backup["project_history"]:
                connection.execute("INSERT INTO project_history VALUES (?, ?, ?)",
                                   (move["project_id"], move["sequence"], canonical_json(move)))
            for record in backup["records"]:
                self._insert_record(connection, record)
            connection.execute("UPDATE metadata SET value=? WHERE key='store_id'", (backup["store_id"],))
            return {"store_id": backup["store_id"], "project_count": len(backup["projects"]),
                    "record_count": len({record["entity_id"] for record in backup["records"]}),
                    "revision_count": len(backup["records"])}
