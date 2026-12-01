# Structure-aware chunking and indexing

Indexing keeps article, clause, reasoning and operative boundaries where recognized and splits long text at bounded whitespace. Original slices and normalized search text are stored separately. Replay reuses existing material for unchanged content and same root. The existing E5 profile is used only for rows with compatible stored vectors. New synthetic sources use lexical indexing because no E5 model was loaded for this phase. [Chunker](../../../knowledge/legal.py) · [Scoped adapter](../../../enterprise/scoped_data.py)
