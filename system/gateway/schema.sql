-- One database file holds rights, text, jobs and links. Triggers record every change, so no program can forget to report one.
CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1), rev INTEGER NOT NULL, clock INTEGER NOT NULL, locked TEXT);
INSERT OR IGNORE INTO state VALUES(1,1,0,NULL);
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, token_hash BLOB UNIQUE, is_admin INTEGER NOT NULL DEFAULT 0, disabled INTEGER NOT NULL DEFAULT 0, token_expires INTEGER);
CREATE TABLE IF NOT EXISTS grps(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS members(grp INTEGER NOT NULL, usr INTEGER NOT NULL, expires INTEGER, PRIMARY KEY(grp,usr)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS members_who ON members(usr);
CREATE TABLE IF NOT EXISTS collections(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY AUTOINCREMENT, handle TEXT UNIQUE NOT NULL, collection INTEGER NOT NULL, title TEXT NOT NULL, doc_key TEXT NOT NULL, owner INTEGER, restricted INTEGER NOT NULL DEFAULT 0, deleted INTEGER NOT NULL DEFAULT 0, active_version INTEGER, vec_ready INTEGER, why TEXT, UNIQUE(collection,doc_key)); -- why: the reason if the system itself has restricted it
-- version ids are random 62-bit numbers: after a restore, a new version can never take the id an old citation points to
CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, doc INTEGER NOT NULL, n INTEGER NOT NULL, sha TEXT NOT NULL, rev TEXT, state TEXT NOT NULL, meta TEXT, lang TEXT, created INTEGER NOT NULL DEFAULT(CAST(unixepoch('subsec')*1000 AS INTEGER)), UNIQUE(doc,n));
CREATE INDEX IF NOT EXISTS versions_sha ON versions(sha);
DROP INDEX IF EXISTS versions_purged;
CREATE INDEX IF NOT EXISTS versions_old ON versions(state,id) WHERE state<>'active';
CREATE TABLE IF NOT EXISTS spans(version INTEGER, i INTEGER, unit INTEGER, kind TEXT, src TEXT, conf REAL, txt TEXT, loc TEXT, hidden INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(version,i)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS spans_head ON spans(version,i) WHERE kind='heading';
CREATE INDEX IF NOT EXISTS spans_cols ON spans(version,i) WHERE kind='table_header';
CREATE TABLE IF NOT EXISTS chunks(version INTEGER, i INTEGER, first_span INTEGER, last_span INTEGER, search_text TEXT, th BLOB, PRIMARY KEY(version,i)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS vecs(th BLOB, model INTEGER, v BLOB, PRIMARY KEY(th,model)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS tabs(version INTEGER, t INTEGER, name TEXT, cols TEXT, sig BLOB, PRIMARY KEY(version,t)) WITHOUT ROWID;
-- the cells, column by column, in parts of 2,000 rows: a sum then reads only the columns it needs
CREATE TABLE IF NOT EXISTS cells(version INTEGER, t INTEGER, part INTEGER, data TEXT, PRIMARY KEY(version,t,part)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS tabs_sig ON tabs(sig);
CREATE TABLE IF NOT EXISTS pics(version INTEGER, i INTEGER, data BLOB, PRIMARY KEY(version,i));
-- one checksum over everything stored for a version, so that silent damage is noticed and repaired
CREATE TABLE IF NOT EXISTS sums(version INTEGER PRIMARY KEY, h BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS links(a INTEGER, b INTEGER, va INTEGER, vb INTEGER, type TEXT, conf REAL, why TEXT, PRIMARY KEY(a,b,type)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS links_b ON links(b);
CREATE INDEX IF NOT EXISTS links_ab ON links(a,b,type); -- without the reasons: closed connections are passed over at once
CREATE TABLE IF NOT EXISTS ft(k TEXT, h BLOB, doc INTEGER, version INTEGER, v TEXT, PRIMARY KEY(k,h,version)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS ft_version ON ft(version);
CREATE TABLE IF NOT EXISTS sig(version INTEGER PRIMARY KEY, doc INTEGER, mh BLOB, vec BLOB, n INTEGER);
CREATE INDEX IF NOT EXISTS sig_doc ON sig(doc);
-- effect: 1 allow, 0 deny. subject: u(ser) or g(roup). object: c(ollection) or d(ocument). op '*' = every read operation.
CREATE TABLE IF NOT EXISTS grants(id INTEGER PRIMARY KEY AUTOINCREMENT, stype TEXT CHECK(stype IN('u','g')), sid INTEGER NOT NULL, otype TEXT CHECK(otype IN('c','d')), oid INTEGER NOT NULL, op TEXT NOT NULL CHECK(op IN('*','search','excerpt','open','download')), effect INTEGER NOT NULL CHECK(effect IN(0,1)), expires INTEGER);
CREATE INDEX IF NOT EXISTS grants_who ON grants(stype,sid);
CREATE INDEX IF NOT EXISTS grants_what ON grants(otype,oid);
-- a part of a document with rights of its own. child: the document that holds it. spec: what the owner chose. seq: the exact texts that were cut out, with one neighbour on each side.
-- Until the part is cut out (seq is null), nobody sees its document, whatever rights they have.
CREATE TABLE IF NOT EXISTS sections(doc INTEGER NOT NULL, name TEXT NOT NULL, child INTEGER NOT NULL, spec TEXT NOT NULL, seq TEXT, PRIMARY KEY(doc,name)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS sections_child ON sections(child);
CREATE TABLE IF NOT EXISTS cuts(h BLOB, child INTEGER, PRIMARY KEY(h,child)) WITHOUT ROWID;
-- content of documents that the owner has closed, as the record of rights knows it: after a restore the same file is recognised even under another name
CREATE TABLE IF NOT EXISTS known(sha TEXT, doc INTEGER, PRIMARY KEY(sha,doc)) WITHOUT ROWID;
-- files whose reading the owner has accepted although something was missing; originals that are to be erased
CREATE TABLE IF NOT EXISTS approved(doc INTEGER, sha TEXT, PRIMARY KEY(doc,sha)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS erase(sha TEXT PRIMARY KEY) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS glossary(a TEXT, b TEXT, PRIMARY KEY(a,b)) WITHOUT ROWID; -- word pairs of the owner, never taken from documents
CREATE TABLE IF NOT EXISTS changes(seq INTEGER PRIMARY KEY AUTOINCREMENT, doc INTEGER NOT NULL);
-- one line per file. step: found, waiting, reading, active, needs_review, failed, purged (erased for good: never read again). gone: 1 = the file is no longer in its folder.
CREATE TABLE IF NOT EXISTS imports(collection INTEGER NOT NULL, path TEXT NOT NULL, root TEXT NOT NULL, sha TEXT, size INTEGER, mtime INTEGER, step TEXT NOT NULL, err TEXT, attempts INTEGER NOT NULL DEFAULT 0, version INTEGER, prio INTEGER NOT NULL DEFAULT 0, gone INTEGER NOT NULL DEFAULT 0, t_read REAL, found INTEGER, done INTEGER, seen INTEGER, PRIMARY KEY(collection,path)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS imports_step ON imports(step,prio,size);
CREATE INDEX IF NOT EXISTS imports_sha ON imports(sha);
CREATE INDEX IF NOT EXISTS imports_version ON imports(version,size);
CREATE INDEX IF NOT EXISTS docs_vec ON docs(id) WHERE vec_ready IS NOT active_version;
CREATE INDEX IF NOT EXISTS chunks_th ON chunks(th);
CREATE TRIGGER IF NOT EXISTS docs_i AFTER INSERT ON docs BEGIN INSERT INTO changes(doc) VALUES(new.id); END;
CREATE TRIGGER IF NOT EXISTS docs_u AFTER UPDATE ON docs BEGIN INSERT INTO changes(doc) VALUES(new.id); END;
-- a deleted document takes its sections with it, and brings them back
CREATE TRIGGER IF NOT EXISTS docs_x AFTER UPDATE OF deleted ON docs WHEN new.deleted<>old.deleted BEGIN INSERT INTO changes(doc) SELECT child FROM sections WHERE doc=new.id; END;
CREATE TRIGGER IF NOT EXISTS docs_d AFTER DELETE ON docs BEGIN INSERT INTO changes(doc) VALUES(old.id); END;
-- as long as one section is not cut out, its document and all other sections of it are hidden
DROP TRIGGER IF EXISTS sections_i;
DROP TRIGGER IF EXISTS sections_u;
DROP TRIGGER IF EXISTS sections_d;
CREATE TRIGGER IF NOT EXISTS sections_new AFTER INSERT ON sections BEGIN INSERT INTO changes(doc) SELECT new.doc UNION SELECT child FROM sections WHERE doc=new.doc; END;
CREATE TRIGGER IF NOT EXISTS sections_set AFTER UPDATE ON sections BEGIN INSERT INTO changes(doc) SELECT new.doc UNION SELECT child FROM sections WHERE doc=new.doc; END;
CREATE TRIGGER IF NOT EXISTS sections_gone AFTER DELETE ON sections BEGIN INSERT INTO changes(doc) SELECT old.doc UNION SELECT old.child UNION SELECT child FROM sections WHERE doc=old.doc; END;
CREATE TRIGGER IF NOT EXISTS grants_i AFTER INSERT ON grants BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS grants_u AFTER UPDATE ON grants BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS grants_d AFTER DELETE ON grants BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS users_i AFTER INSERT ON users BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS users_u AFTER UPDATE ON users BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS users_d AFTER DELETE ON users BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS members_i AFTER INSERT ON members BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS members_u AFTER UPDATE ON members BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS members_d AFTER DELETE ON members BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS glossary_i AFTER INSERT ON glossary BEGIN UPDATE state SET rev=rev+1; END;
CREATE TRIGGER IF NOT EXISTS glossary_d AFTER DELETE ON glossary BEGIN UPDATE state SET rev=rev+1; END;
