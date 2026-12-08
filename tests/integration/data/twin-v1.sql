-- A twin at schema version 1 (the first migration only), with a few rows.
-- tests/integration/test_twin_migrations.py opens it with the current version.
-- Never edit: it stands for twins that already exist on people's disks.
BEGIN TRANSACTION;
CREATE TABLE addresses (
        address TEXT PRIMARY KEY,
        machine_id INTEGER NOT NULL REFERENCES machines(id)
    );
INSERT INTO "addresses" VALUES('198.51.100.10',1);
INSERT INTO "addresses" VALUES('192.0.2.15',2);
INSERT INTO "addresses" VALUES('198.51.100.11',3);
CREATE TABLE links (
        id INTEGER PRIMARY KEY,
        client_id INTEGER NOT NULL REFERENCES machines(id),
        service_id INTEGER NOT NULL REFERENCES services(id),
        UNIQUE (client_id, service_id)
    );
INSERT INTO "links" VALUES(1,2,1);
INSERT INTO "links" VALUES(2,2,2);
CREATE TABLE machines (
        id INTEGER PRIMARY KEY,
        key TEXT NOT NULL UNIQUE,
        label TEXT NOT NULL,
        kind TEXT
    );
INSERT INTO "machines" VALUES(1,'ip:198.51.100.10','intranet.example',NULL);
INSERT INTO "machines" VALUES(2,'ip:192.0.2.15','192.0.2.15',NULL);
INSERT INTO "machines" VALUES(3,'ip:198.51.100.11','mail.example',NULL);
CREATE TABLE names (
        name TEXT NOT NULL,
        machine_id INTEGER NOT NULL REFERENCES machines(id),
        PRIMARY KEY (name, machine_id)
    );
INSERT INTO "names" VALUES('intranet.example',1);
INSERT INTO "names" VALUES('mail.example',3);
CREATE TABLE observations (
        id INTEGER PRIMARY KEY,
        digest TEXT NOT NULL UNIQUE,
        at TEXT NOT NULL,
        source TEXT NOT NULL,
        service_id INTEGER NOT NULL REFERENCES services(id),
        link_id INTEGER REFERENCES links(id),
        state TEXT NOT NULL CHECK (state IN ('pq', 'classical', 'unknown')),
        reason TEXT NOT NULL,
        grp TEXT,
        version TEXT
    );
INSERT INTO "observations" VALUES(1,'v1-a','2026-10-02T09:00:00.000000Z','office.pcapng',1,1,'pq','ok','X25519MLKEM768','TLS 1.3');
INSERT INTO "observations" VALUES(2,'v1-b','2026-10-02T09:00:05.000000Z','office.pcapng',2,2,'classical','server','x25519','TLS 1.3');
CREATE TABLE services (
        id INTEGER PRIMARY KEY,
        machine_id INTEGER NOT NULL REFERENCES machines(id),
        port INTEGER NOT NULL CHECK (port BETWEEN 0 AND 65535),
        transport TEXT NOT NULL,
        protocol TEXT NOT NULL,
        UNIQUE (machine_id, port, transport, protocol)
    );
INSERT INTO "services" VALUES(1,1,443,'tcp','tls');
INSERT INTO "services" VALUES(2,3,993,'tcp','tls');
CREATE INDEX observations_at ON observations (at);
CREATE INDEX observations_service ON observations (service_id, at);
CREATE INDEX links_service ON links (service_id);
CREATE INDEX links_client ON links (client_id);
COMMIT;
PRAGMA user_version = 1;
