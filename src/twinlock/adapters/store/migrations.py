"""The twin's database schema, as numbered migrations.

Migration N takes a twin from version N-1 to N (PRAGMA user_version). They
never change once released: a twin made by any earlier version must open
with this one without losing data (tests/integration/test_twin_migrations.py
opens a twin saved at version 1). Only metadata is stored.
"""

MIGRATIONS: list[str] = [
    # 1: machines, services, links and what was seen of them.
    """
    CREATE TABLE machines (
        id INTEGER PRIMARY KEY,
        key TEXT NOT NULL UNIQUE,
        label TEXT NOT NULL,
        kind TEXT
    );
    CREATE TABLE addresses (
        address TEXT PRIMARY KEY,
        machine_id INTEGER NOT NULL REFERENCES machines(id)
    );
    CREATE TABLE names (
        name TEXT NOT NULL,
        machine_id INTEGER NOT NULL REFERENCES machines(id),
        PRIMARY KEY (name, machine_id)
    );
    CREATE TABLE services (
        id INTEGER PRIMARY KEY,
        machine_id INTEGER NOT NULL REFERENCES machines(id),
        port INTEGER NOT NULL CHECK (port BETWEEN 0 AND 65535),
        transport TEXT NOT NULL,
        protocol TEXT NOT NULL,
        UNIQUE (machine_id, port, transport, protocol)
    );
    CREATE TABLE links (
        id INTEGER PRIMARY KEY,
        client_id INTEGER NOT NULL REFERENCES machines(id),
        service_id INTEGER NOT NULL REFERENCES services(id),
        UNIQUE (client_id, service_id)
    );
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
    CREATE INDEX observations_at ON observations (at);
    CREATE INDEX observations_service ON observations (service_id, at);
    CREATE INDEX links_service ON links (service_id);
    CREATE INDEX links_client ON links (client_id);
    """,
    # 2: link profiles (what kind of link a client uses) and certificates.
    """
    CREATE TABLE link_profiles (
        name TEXT PRIMARY KEY,
        medium TEXT NOT NULL,
        description TEXT NOT NULL
    );
    INSERT INTO link_profiles (name, medium, description) VALUES
        ('lan', 'wired', 'local network inside a building'),
        ('fibre', 'wired', 'fibre between sites'),
        ('internet', 'mixed', 'public internet'),
        ('4g', 'radio', 'mobile network, 4G'),
        ('5g', 'radio', 'mobile network, 5G'),
        ('satellite', 'radio', 'satellite link'),
        ('unknown', 'unknown', 'not said in the alias file');
    ALTER TABLE links ADD COLUMN profile TEXT NOT NULL DEFAULT 'unknown';
    CREATE TABLE certificates (
        id INTEGER PRIMARY KEY,
        digest TEXT NOT NULL UNIQUE,
        at TEXT NOT NULL,
        source TEXT NOT NULL,
        service_id INTEGER NOT NULL REFERENCES services(id),
        subject TEXT NOT NULL,
        signature_algorithm TEXT NOT NULL,
        key_algorithm TEXT NOT NULL,
        key_size INTEGER,
        not_after TEXT NOT NULL,
        state TEXT NOT NULL CHECK (state IN ('pq', 'classical', 'unknown'))
    );
    CREATE INDEX certificates_service ON certificates (service_id, at);
    """,
    # 3: which names a probe confirmed (any client can send any SNI), and an
    # index that answers "what was seen in this window" without reading rows.
    # Names in older twins start unconfirmed: the safe side, since unconfirmed
    # names never merge machines. Importing the probe files again confirms them.
    """
    ALTER TABLE names ADD COLUMN probed INTEGER NOT NULL DEFAULT 0;
    CREATE INDEX observations_window
        ON observations (at, service_id, link_id, state, reason, grp, version);
    CREATE INDEX observations_link ON observations (link_id, at);
    """,
    # 4: more kinds of link, for the simulator (version 0.6).
    """
    INSERT INTO link_profiles (name, medium, description) VALUES
        ('wifi', 'radio', 'Wi-Fi hop'),
        ('adsl', 'wired', 'ADSL copper line'),
        ('leo', 'radio', 'low-earth-orbit satellite'),
        ('geo', 'radio', 'geostationary satellite'),
        ('iot_satellite', 'radio', 'narrowband satellite for machines');
    """,
]
