WITH text_matches AS (
  SELECT CAST(cue AS INTEGER) cue, revision
  FROM material_search WHERE material_search MATCH ?1
), metadata_matches AS (
  SELECT revision,context_id,snippet(material_metadata_search,-1,'','',' … ',18) excerpt FROM material_metadata_search
  WHERE material_metadata_search MATCH ?1
), passage_matches AS (
  SELECT t.revision,m.context_id,m.id mark_id,m.first_cue,o.data occurrence,t.data target
  FROM material_target t
  JOIN material_occurrence o ON o.revision=t.revision AND o.id=t.occurrence_id
  JOIN material_mark m ON m.revision=o.revision AND m.id=o.mark_id
  WHERE t.book=?3
    AND (?4 IS NULL OR t.first_chapter IS NULL OR ?4 BETWEEN t.first_chapter AND t.last_chapter)
    AND (?5 IS NULL OR t.first_verse IS NULL OR
      CASE WHEN ?5 GLOB '*[^0-9]*' OR t.first_verse GLOB '*[^0-9]*' OR t.last_verse GLOB '*[^0-9]*'
      THEN ((?4>t.first_chapter AND ?4<t.last_chapter)
        OR (?4=t.first_chapter AND ?5=t.first_verse) OR (?4=t.last_chapter AND ?5=t.last_verse))
      ELSE ((?4>t.first_chapter OR CAST(?5 AS INTEGER)>=CAST(t.first_verse AS INTEGER))
        AND (?4<t.last_chapter OR CAST(?5 AS INTEGER)<=CAST(t.last_verse AS INTEGER))) END)
), matching_contexts AS (
  SELECT c.*,r.material_id,r.title material_title,r.source_url,s.start_ms context_start,e.end_ms,
    COALESCE(
      (SELECT min(cue) FROM text_matches WHERE revision=c.revision AND cue BETWEEN c.first_cue AND c.last_cue),
      (SELECT min(first_cue) FROM passage_matches WHERE revision=c.revision AND context_id=c.id),c.first_cue
    ) focus_cue,
    CASE WHEN EXISTS(SELECT 1 FROM text_matches WHERE revision=c.revision AND cue BETWEEN c.first_cue AND c.last_cue)
      THEN 'text' WHEN ?3!='' THEN 'passage' WHEN ?2!='' THEN 'person' ELSE 'metadata' END reason
  FROM material_context c
  JOIN material_revision r ON r.id=c.revision AND ((?9='' AND r.active=1) OR r.id=?9)
  JOIN material_cue s ON s.revision=c.revision AND s.ordinal=c.first_cue
  JOIN material_cue e ON e.revision=c.revision AND e.ordinal=c.last_cue
  WHERE (?7='' OR EXISTS(SELECT 1 FROM text_matches WHERE revision=c.revision AND cue BETWEEN c.first_cue AND c.last_cue)
    OR EXISTS(SELECT 1 FROM metadata_matches WHERE revision=c.revision AND context_id=c.id))
    AND (?2='' OR EXISTS(SELECT 1 FROM material_person WHERE revision=c.revision AND id=?2))
    AND (?3='' OR EXISTS(SELECT 1 FROM passage_matches WHERE revision=c.revision AND context_id=c.id))
    AND (?6='' OR
      (?6='explanation' AND EXISTS(SELECT 1 FROM json_each(c.data,'$.categories') WHERE value='explanation')) OR
      (?6='testimony' AND EXISTS(SELECT 1 FROM material_mark m
        WHERE m.revision=c.revision AND m.context_id=c.id AND json_extract(m.data,'$.kind')='testimony')) OR
      (?6 IN ('brief_mention','related') AND (
        (?3!='' AND EXISTS(SELECT 1 FROM passage_matches p WHERE p.revision=c.revision AND p.context_id=c.id
          AND ((?6='brief_mention' AND json_extract(p.occurrence,'$.role')='brief')
            OR (?6='related' AND (json_extract(p.occurrence,'$.role')='support' OR json_extract(p.target,'$.certainty')='candidate')))))
        OR (?3='' AND EXISTS(SELECT 1 FROM material_occurrence o
          JOIN material_mark m ON m.revision=o.revision AND m.id=o.mark_id
          WHERE m.revision=c.revision AND m.context_id=c.id
            AND ((?6='brief_mention' AND json_extract(o.data,'$.role')='brief')
              OR (?6='related' AND (json_extract(o.data,'$.role')='support'
                OR EXISTS(SELECT 1 FROM material_target t WHERE t.revision=o.revision AND t.occurrence_id=o.id AND json_extract(t.data,'$.certainty')='candidate'))))))
      )))
)
SELECT json_object('revision',c.revision,'material_id',c.material_id,'material_title',c.material_title,
  'url',c.source_url,'context',json(c.data),'passage',json_object('book',?3,'chapter',?4,'verse',?5),
  'start_ms',q.start_ms,'end_ms',c.end_ms,'excerpt',q.text,'reason',c.reason,
  'metadata_excerpt',(SELECT excerpt FROM metadata_matches WHERE revision=c.revision AND context_id=c.id LIMIT 1))
FROM matching_contexts c JOIN material_cue q ON q.revision=c.revision AND q.ordinal=c.focus_cue
ORDER BY CASE WHEN EXISTS(SELECT 1 FROM json_each(c.data,'$.categories') WHERE value='explanation')
  THEN 0 ELSE 1 END,c.material_title,c.context_start,c.id
LIMIT 21 OFFSET ?8
