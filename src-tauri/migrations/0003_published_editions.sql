-- Remove edições declaradas como rascunho e seu índice em uma única transação.
-- As preferências são preservadas: uma passagem removida será informada como indisponível.
DELETE FROM verse_search WHERE rowid IN (
  SELECT v.id FROM verse v JOIN package p ON p.snapshot = v.snapshot
  WHERE p.editorial_status = 'draft'
);
DELETE FROM note WHERE snapshot IN (SELECT snapshot FROM package WHERE editorial_status = 'draft');
DELETE FROM block WHERE snapshot IN (SELECT snapshot FROM package WHERE editorial_status = 'draft');
DELETE FROM verse WHERE snapshot IN (SELECT snapshot FROM package WHERE editorial_status = 'draft');
DELETE FROM chapter WHERE snapshot IN (SELECT snapshot FROM package WHERE editorial_status = 'draft');
DELETE FROM canon_book WHERE snapshot IN (SELECT snapshot FROM package WHERE editorial_status = 'draft');
DELETE FROM canon WHERE snapshot IN (SELECT snapshot FROM package WHERE editorial_status = 'draft');
DELETE FROM book WHERE snapshot IN (SELECT snapshot FROM package WHERE editorial_status = 'draft');
DELETE FROM package WHERE editorial_status = 'draft';
