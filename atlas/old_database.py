"""A database written by PR 1 (939fec9) through its own API, as SQL. Synthetic. Do not edit."""
SQL = r"""
BEGIN TRANSACTION;
CREATE TABLE attempts(task TEXT NOT NULL, number INTEGER NOT NULL, provider TEXT NOT NULL, model TEXT, outcome TEXT NOT NULL, evidence TEXT NOT NULL, fresh_tokens INTEGER, cached_tokens INTEGER, output_tokens INTEGER, duration_ms INTEGER, simulated INTEGER NOT NULL DEFAULT 1, commit_id TEXT, command TEXT, recorder TEXT, PRIMARY KEY(task,number));
INSERT INTO "attempts" VALUES('done',1,'codex',NULL,'failed','two rows',NULL,NULL,NULL,NULL,1,NULL,NULL,'owner');
INSERT INTO "attempts" VALUES('done',2,'claude',NULL,'passed','one row',NULL,NULL,NULL,NULL,1,NULL,'sample','owner');
INSERT INTO "attempts" VALUES('leased',1,'script',NULL,'running','Awaiting simulated adapter result',NULL,NULL,NULL,NULL,1,NULL,NULL,'old-worker');
CREATE TABLE audit(seq INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, result TEXT NOT NULL);
INSERT INTO "audit" VALUES(1,'2026-12-28T04:02:51.994959+00:00','owner','create','{"id":"done","revision":1,"status":"ready","title":"Accepted task"}');
INSERT INTO "audit" VALUES(2,'2026-12-28T04:02:52.000397+00:00','owner','attempt:done','{"id":"done","revision":2,"status":"failed","title":"Accepted task"}');
INSERT INTO "audit" VALUES(3,'2026-12-28T04:02:52.004643+00:00','owner','attempt:done','{"id":"done","revision":3,"status":"review","title":"Accepted task"}');
INSERT INTO "audit" VALUES(4,'2026-12-28T04:02:52.008871+00:00','owner','accept:done','{"id":"done","revision":4,"status":"accepted","title":"Accepted task"}');
INSERT INTO "audit" VALUES(5,'2026-12-28T04:02:52.012742+00:00','owner','create','{"id":"open","revision":1,"status":"ready","title":"Open task"}');
INSERT INTO "audit" VALUES(6,'2026-12-28T04:02:52.016905+00:00','owner','home','{"light":false,"revision":2,"simulated":true,"state":"running"}');
INSERT INTO "audit" VALUES(7,'2026-12-28T04:02:52.021003+00:00','owner','memory','{"project":"RELAY","revision":2}');
INSERT INTO "audit" VALUES(8,'2026-12-28T04:02:52.025150+00:00','owner','issue','{"name":"old-worker","scopes":["worker"]}');
INSERT INTO "audit" VALUES(9,'2026-12-28T04:02:52.029174+00:00','owner','issue','{"name":"old-phone","scopes":["read","task"]}');
INSERT INTO "audit" VALUES(10,'2026-12-28T04:02:52.033239+00:00','owner','create','{"id":"leased","revision":1,"status":"ready","title":"Leased task"}');
INSERT INTO "audit" VALUES(11,'2026-12-28T04:02:52.040121+00:00','old-worker','claim','{"actor":"old-worker","adapter":"job-followup","attempt":1,"expires_epoch":1798430602.0400033,"lease_id":"a314181c29564f0285615dccbcf73408","revision":2,"started_epoch":1798430572.0400033,"status":"active","task":"leased"}');
CREATE TABLE device_state(id INTEGER PRIMARY KEY, revision INTEGER NOT NULL, state TEXT NOT NULL, light INTEGER NOT NULL, observed REAL);
INSERT INTO "device_state" VALUES(1,2,'running',0,1.79843057201685142e+09);
CREATE TABLE events(key TEXT PRIMARY KEY, rev INTEGER, action TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE identities(name TEXT PRIMARY KEY, token TEXT UNIQUE NOT NULL, scope TEXT NOT NULL, revoked INTEGER NOT NULL DEFAULT 0);
INSERT INTO "identities" VALUES('old-worker','6fdb36498caec1b0529e75448c55a00b8cad16e07656783386c031fa54a23d36','worker',0);
INSERT INTO "identities" VALUES('old-phone','2438b9a34acfab42418d4670b534c17a85339eababc107302f9891f233e60e91','read,task',0);
CREATE TABLE job(id INTEGER PRIMARY KEY, revision INTEGER, step INTEGER);
INSERT INTO "job" VALUES(1,1,0);
CREATE TABLE project_history(project TEXT NOT NULL, revision INTEGER NOT NULL, note TEXT NOT NULL, PRIMARY KEY(project,revision));
INSERT INTO "project_history" VALUES('RELAY',2,'synthetic');
CREATE TABLE project_memory(project TEXT PRIMARY KEY, revision INTEGER NOT NULL, note TEXT NOT NULL);
INSERT INTO "project_memory" VALUES('RELAY',2,'synthetic');
CREATE TABLE reminders(request_id TEXT PRIMARY KEY);
CREATE TABLE request_log(actor TEXT NOT NULL, request_id TEXT NOT NULL, payload TEXT NOT NULL, result TEXT NOT NULL, PRIMARY KEY(actor,request_id));
INSERT INTO "request_log" VALUES('owner','1','{"action":"create","input":{"id":"done","request_id":"1","title":"Accepted task"}}','{"id":"done","revision":1,"status":"ready","title":"Accepted task"}');
INSERT INTO "request_log" VALUES('owner','2','{"action":"attempt:done","input":{"cached_tokens":null,"command":null,"commit":null,"duration_ms":null,"evidence":"two rows","fresh_tokens":null,"model":null,"outcome":"failed","output_tokens":null,"provider":"codex","request_id":"2","revision":1}}','{"id":"done","revision":2,"status":"failed","title":"Accepted task"}');
INSERT INTO "request_log" VALUES('owner','3','{"action":"attempt:done","input":{"cached_tokens":null,"command":"sample","commit":null,"duration_ms":null,"evidence":"one row","fresh_tokens":null,"model":null,"outcome":"passed","output_tokens":null,"provider":"claude","request_id":"3","revision":2}}','{"id":"done","revision":3,"status":"review","title":"Accepted task"}');
INSERT INTO "request_log" VALUES('owner','4','{"action":"accept:done","input":{"request_id":"4","revision":3}}','{"id":"done","revision":4,"status":"accepted","title":"Accepted task"}');
INSERT INTO "request_log" VALUES('owner','5','{"action":"create","input":{"id":"open","request_id":"5","title":"Open task"}}','{"id":"open","revision":1,"status":"ready","title":"Open task"}');
INSERT INTO "request_log" VALUES('owner','6','{"action":"home","input":{"action":"observe-running","request_id":"6","revision":1}}','{"light":false,"revision":2,"simulated":true,"state":"running"}');
INSERT INTO "request_log" VALUES('owner','7','{"action":"memory","input":{"note":"synthetic","project":"RELAY","request_id":"7","revision":1}}','{"project":"RELAY","revision":2}');
INSERT INTO "request_log" VALUES('owner','10','{"action":"create","input":{"id":"leased","request_id":"10","title":"Leased task"}}','{"id":"leased","revision":1,"status":"ready","title":"Leased task"}');
INSERT INTO "request_log" VALUES('old-worker','c','{"action":"claim","input":{"adapter":"job-followup","request_id":"c","revision":1,"task_id":"leased","ttl":30}}','{"actor":"old-worker","adapter":"job-followup","attempt":1,"expires_epoch":1798430602.0400033,"lease_id":"a314181c29564f0285615dccbcf73408","revision":2,"started_epoch":1798430572.0400033,"status":"active","task":"leased"}');
CREATE TABLE tasks(id TEXT PRIMARY KEY, title TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, status TEXT NOT NULL DEFAULT 'ready');
INSERT INTO "tasks" VALUES('done','Accepted task',4,'accepted');
INSERT INTO "tasks" VALUES('open','Open task',1,'ready');
INSERT INTO "tasks" VALUES('leased','Leased task',2,'running');
CREATE TABLE worker_leases(
      id TEXT PRIMARY KEY, task TEXT NOT NULL, actor TEXT NOT NULL, adapter TEXT NOT NULL,
      leased_revision INTEGER NOT NULL, expires REAL NOT NULL, status TEXT NOT NULL,
      attempt INTEGER NOT NULL, started REAL NOT NULL);
INSERT INTO "worker_leases" VALUES('a314181c29564f0285615dccbcf73408','leased','old-worker','job-followup',2,1.79843060204000329e+09,'active',1,1.79843057204000329e+09);
CREATE UNIQUE INDEX only_one_worker
        ON worker_leases(status) WHERE status='active';
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('audit',11);
COMMIT;
"""
